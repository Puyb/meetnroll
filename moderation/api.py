"""API de moderation : signalements (fiche 4.2), actions du proprietaire de course (4.3)."""
from collections import Counter

from django.contrib.contenttypes.models import ContentType
from django.http import Http404
from django.shortcuts import get_object_or_404
from ninja import Router

from annonces.models import AnnonceEquipe, AnnonceEquipier
from annonces.schemas import AnnonceEquipePublic, AnnonceEquipierPublic
from courses.models import Course
from meetnroll.api_outils import erreur_champ, membre_verifie, session

from . import signalements, suspensions
from .models import Signalement, Suspension
from .schemas import ModerationCourseOut, MotifIn, NoteIn, SignalementIn, SignalementOut

router = Router(tags=["moderation"])


@router.post("/moderation/signalements", response={200: SignalementOut, 201: SignalementOut},
             auth=session)
@membre_verifie
def signaler(request, donnees: SignalementIn):
    """Membre verifie ; doublon : 200 sans nouveau signalement ; cible invisible : 404."""
    signalement, cree = signalements.signaler(request.user, donnees.type_cible,
                                              donnees.id_cible, donnees.motif,
                                              donnees.commentaire)
    return (201 if cree else 200), {"id": signalement.pk, "cree": cree}


# --- Moderation par le proprietaire de la course (fiche 4.3) ---





MODELES = {"equipier": AnnonceEquipier, "equipe": AnnonceEquipe}


def _ma_course(request, uid):
    return get_object_or_404(Course, uid=uid, proprietaire=request.user)


def _annonce_de(course, type_, id_):
    modele = MODELES.get(type_)
    if modele is None:
        raise Http404
    return get_object_or_404(modele.objects.select_related("course", "profil"), pk=id_,
                             course=course)


def _resume(suspension, user):
    return {
        "origine": suspension.origine,
        "motif": suspension.motif if suspension.origine != Suspension.Origine.AUTO else "",
        "par_moi": suspension.auteur_id == user.pk,
        "cree_le": suspension.cree_le.isoformat(),
        "levee_le": suspension.levee_le.isoformat() if suspension.levee_le else None,
        "maintenue_le": suspension.maintenue_le.isoformat() if suspension.maintenue_le else None,
        "a_examiner": suspension.a_examiner,
        "peut_reviser": suspensions.peut_reviser(user, suspension),
    }


def _element(annonce, user):
    type_ = "equipier" if isinstance(annonce, AnnonceEquipier) else "equipe"
    contenu = ContentType.objects.get_for_model(annonce)
    actifs = Signalement.objects.filter(cible_type=contenu, cible_id=annonce.pk,
                                        statut__in=Signalement.ACTIFS)
    historique = list(Suspension.objects.de(annonce))
    active = next((s for s in historique if s.levee_le is None), None)
    schema = AnnonceEquipierPublic if type_ == "equipier" else AnnonceEquipePublic
    return {
        "type": type_, f"annonce_{type_}": schema.from_orm(annonce).model_dump(mode="json"),
        "statut": annonce.statut, "signalements_actifs": actifs.count(),
        "motifs": dict(Counter(actifs.values_list("motif", flat=True))),
        "suspension": _resume(active, user) if active else None,
        "historique": [_resume(s, user) for s in historique],
    }


def moderation_de(course, user):
    signalees, a_examiner, suspendues = [], [], []
    for type_, modele in MODELES.items():
        contenu = ContentType.objects.get_for_model(modele)
        ids_signales = set(Signalement.objects.filter(
            cible_type=contenu, course=course, statut__in=Signalement.ACTIFS)
            .values_list("cible_id", flat=True))
        ids_suspendus = set(Suspension.objects.filter(annonce_type=contenu, course=course)
                            .values_list("annonce_id", flat=True))
        annonces = (modele.objects.filter(pk__in=ids_signales | ids_suspendus)
                    .select_related("course", "profil")
                    .prefetch_related("categories", "course__categories"))
        for annonce in annonces:
            element = _element(annonce, user)
            suspension = element["suspension"]
            if suspension and suspension["a_examiner"]:
                a_examiner.append(element)
            elif annonce.statut == "suspendue" or element["historique"]:
                suspendues.append(element)
            if annonce.statut != "suspendue" and annonce.pk in ids_signales:
                signalees.append(element)
    return {"a_traiter": len(signalees) + len(a_examiner), "signalees": signalees,
            "a_examiner": a_examiner, "suspendues": suspendues}


@router.get("/courses/{uid}/moderation", response=ModerationCourseOut, auth=session)
@membre_verifie
def moderation_course(request, uid: str):
    return moderation_de(_ma_course(request, uid), request.user)


@router.post("/courses/{uid}/annonces/{type}/{id}/suspendre", response={204: None},
             auth=session)
@membre_verifie
def suspendre(request, uid: str, type: str, id: int, donnees: MotifIn):
    """A tout moment, avec ou sans signalement ; l'admin et l'auteur sont prevenus."""
    annonce = _annonce_de(_ma_course(request, uid), type, id)
    motif = donnees.motif.strip()
    if not motif or len(motif) > 500:
        raise erreur_champ("motif", "Motif obligatoire (500 caractères au maximum).")
    if annonce.statut not in ("active", "desactivee"):
        from annonces.models import TransitionInterdite

        raise TransitionInterdite(message="deja suspendue ou close")
    suspensions.suspendre_annonce(annonce, Suspension.Origine.PROPRIETAIRE,
                                  auteur=request.user, motif=motif)
    return 204, None


def _reviser(request, uid, type_, id_):
    annonce = _annonce_de(_ma_course(request, uid), type_, id_)
    suspension = suspensions.suspension_active(annonce)
    if suspension is None or not suspensions.peut_reviser(request.user, suspension):
        raise Http404
    return annonce


@router.post("/courses/{uid}/annonces/{type}/{id}/lever", response={204: None}, auth=session)
@membre_verifie
def lever(request, uid: str, type: str, id: int, donnees: NoteIn):
    suspensions.lever_suspension(_reviser(request, uid, type, id), request.user, donnees.note)
    return 204, None


@router.post("/courses/{uid}/annonces/{type}/{id}/maintenir", response={204: None},
             auth=session)
@membre_verifie
def maintenir(request, uid: str, type: str, id: int, donnees: NoteIn):
    suspensions.maintenir_suspension(_reviser(request, uid, type, id), request.user,
                                     donnees.note)
    return 204, None
