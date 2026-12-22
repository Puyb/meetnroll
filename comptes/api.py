from django.http import HttpResponseRedirect
from ninja import Router

from mails.models import AdresseSuspendue
from meetnroll.api_outils import session

from . import reactivation
from .schemas import (
    CodeIn,
    ConfirmationIn,
    MoiIn,
    MoiOut,
    OkOut,
    PreferencesIn,
    PreferencesOut,
    SanteOut,
)
from .verification import email_verifie

router = Router(tags=["comptes"])


@router.get("/sante", response=SanteOut, auth=None)
def sante(request):
    return {"ok": True}


def _moi(user):
    return {
        "id": user.pk,
        "email": user.email,
        "email_verifie": email_verifie(user),
        "langue": user.langue,
        "est_admin": user.is_superuser,
        "email_suspendu": AdresseSuspendue.est_suspendue(user.email),
        "cgu_a_accepter": user.cgu_a_accepter,
    }


@router.get("/moi", response=MoiOut, auth=session)
def moi(request):
    return _moi(request.user)


@router.patch("/moi", response=MoiOut, auth=session)
def modifier_moi(request, donnees: MoiIn):
    """Langue des e-mails du compte (selecteur de langue, page « Mon compte »)."""
    request.user.langue = donnees.langue
    request.user.save(update_fields=["langue"])
    return _moi(request.user)


@router.post("/moi/email/reactiver", response=OkOut, auth=session)
def reactiver_adresse(request):
    """Adresse suspendue apres des bounces (fiche 3.5) : envoie un code de verification."""
    reactivation.envoyer_code(request)
    return {"ok": True}


@router.post("/moi/email/reactiver/confirmer", response={200: OkOut, 400: OkOut}, auth=session)
def confirmer_reactivation(request, donnees: CodeIn):
    ok = reactivation.confirmer(request, donnees.code)
    return (200 if ok else 400), {"ok": ok}


@router.post("/moi/cgu", response=MoiOut, auth=session)
def accepter_cgu(request):
    """Nouvelle version des CGU (fiche 4.4) : acceptee depuis le bandeau."""
    request.user.accepter_cgu()
    return _moi(request.user)


@router.get("/moi/export", auth=session)
def exporter_mes_donnees(request):
    """Export JSON de toutes mes donnees (fiche 4.5), en piece jointe."""
    import json

    from django.http import HttpResponse
    from django.utils import timezone

    from .donnees import exporter

    reponse = HttpResponse(json.dumps(exporter(request.user), ensure_ascii=False, indent=2),
                           content_type="application/json; charset=utf-8")
    nom = f"meetnroll-export-{timezone.localdate().isoformat()}.json"
    reponse["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse


@router.post("/moi/supprimer", response={204: None, 401: OkOut}, auth=session)
def supprimer_mon_compte(request, donnees: ConfirmationIn):
    """Exige une reauthentification recente par code (aucun mot de passe) et « SUPPRIMER »."""
    from allauth.account.internal.flows.reauthentication import did_recently_reauthenticate
    from django.contrib.auth import logout

    from meetnroll.api_outils import erreur_champ

    from .donnees import supprimer_compte

    if donnees.confirmation.strip().upper() != "SUPPRIMER":
        raise erreur_champ("confirmation", "Saisissez SUPPRIMER pour confirmer.")
    if not did_recently_reauthenticate(request):
        return 401, {"ok": False}
    # Deconnexion seulement si la suppression a eu lieu : un refus (409, course non terminee)
    # laisse le membre connecte (revue de code du 22/12/2026, point 18).
    supprimer_compte(request.user, motif="demande")
    logout(request)
    return 204, None


# --- Preferences et desinscription en un clic (fiche 5.5, RFC 8058) ---

@router.get("/comptes/preferences", response=PreferencesOut, auth=session)
def preferences(request):
    return request.user


@router.patch("/comptes/preferences", response=PreferencesOut, auth=session)
def modifier_preferences(request, donnees: PreferencesIn):
    champs = donnees.dict(exclude_none=True)
    for champ, valeur in champs.items():
        setattr(request.user, champ, valeur)
    if champs:
        request.user.save(update_fields=list(champs))
    return request.user


@router.post("/comptes/desinscription/{jeton}", response={200: OkOut, 400: OkOut}, auth=None)
def desinscription(request, jeton: str):
    """Sans authentification ni CSRF : appele par la messagerie du destinataire."""
    from .desinscription import desinscrire

    return (200, {"ok": True}) if desinscrire(jeton) else (400, {"ok": False})


@router.get("/comptes/desinscription/{jeton}", auth=None, include_in_schema=False)
def page_desinscription(request, jeton: str):
    """Un GET ne desinscrit jamais (antivirus, apercus) : page de confirmation."""
    return HttpResponseRedirect(f"/desinscription/{jeton}")
