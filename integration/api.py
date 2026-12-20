"""API serveur a serveur appelee par enduroller (fiche 7.1). Tous les appels vont d'enduroller
vers Meet and Roll ; authentification par cle (Bearer), sans session ni CSRF. Integration non
configuree : 404 partout."""
import hmac

from django.conf import settings
from django.core.cache import cache
from django.http import Http404
from django.utils import timezone
from ninja import Router
from ninja.security import HttpBearer

from meetnroll.api_outils import session

from .actif import integration_active
from .schemas import (
    CourseEndurollerIn,
    CourseEndurollerOut,
    DonneesTransfertOut,
    EquipeEndurollerIn,
    EquipeEndurollerOut,
    EtatTransfertOut,
    JetonIn,
    PrefillEquipeOut,
    TransfertIn,
)


class ErreurIntegration(Exception):
    """Erreur normalisee {"erreur": code, "detail": ...} (400, 401, 404, 409, 429)."""

    def __init__(self, code, detail="", statut=400):
        super().__init__(detail or code)
        self.code, self.detail, self.statut = code, detail, statut


class CleIntegration(HttpBearer):
    def __call__(self, request):
        if not integration_active():
            raise Http404
        entete = request.headers.get(self.header, "")
        if not entete.lower().startswith("bearer "):
            raise ErreurIntegration("cle_absente", "Authorization: Bearer <cle> attendu.", 401)
        return self.authenticate(request, entete[7:].strip())

    def authenticate(self, request, token):
        if not hmac.compare_digest(token.encode(), settings.INTEGRATION_API_KEY.encode()):
            raise ErreurIntegration("cle_invalide", "Cle d'API invalide.", 401)
        _limiter()
        return "enduroller"


def _limiter():
    """Limite simple, par minute, sur l'ensemble des appels (un seul client : enduroller)."""
    cle = f"integration:appels:{timezone.now():%Y%m%d%H%M}"
    cache.add(cle, 0, timeout=120)
    if cache.incr(cle) > settings.INTEGRATION_LIMITE_PAR_MINUTE:
        raise ErreurIntegration("limite_atteinte", "Trop d'appels, reessayez dans une minute.",
                                429)


def noter_identifiant(request, identifiant):
    """Identifiant metier repris dans le journal des appels (jamais de donnee personnelle)."""
    request.integration_identifiant = str(identifiant)[:100]


router = Router(tags=["integration"], auth=CleIntegration())


@router.get("/integration/ping")
def ping(request):
    """Verification de la configuration depuis enduroller."""
    return {"ok": True}


@router.put("/integration/courses/{path:enduroller_key}",
            response={200: CourseEndurollerOut, 201: CourseEndurollerOut})
def synchroniser_course(request, enduroller_key: str, donnees: CourseEndurollerIn):
    """Creation ou mise a jour idempotente d'une course d'enduroller (fiche 7.2)."""
    from django.core.exceptions import ValidationError

    from .courses import synchroniser

    noter_identifiant(request, enduroller_key)
    try:
        _course, creee, corps = synchroniser(enduroller_key, donnees.dict())
    except ValidationError as erreur:
        raise ErreurIntegration("validation", erreur.message_dict, 400) from erreur
    return (201 if creee else 200), corps


@router.post("/integration/prefill/equipe", response=PrefillEquipeOut, auth=None)
def prefill_equipe(request, donnees: JetonIn):
    """Appele par le navigateur (lien d'enduroller apres inscription, fiche 7.3), sans cle."""
    from courses.models import Course

    from .prefill import lire
    from .signature import JetonInvalide

    if not integration_active():
        raise Http404
    try:
        return lire(donnees.jeton, request.user)
    except JetonInvalide as erreur:
        raise ErreurIntegration(erreur.code, "", 400) from erreur
    except Course.DoesNotExist as erreur:
        raise ErreurIntegration("course_introuvable", "", 404) from erreur


# --- Transfert d'un equipier (fiche 7.5) ---

@router.get("/integration/transferts/{reference}", response={200: DonneesTransfertOut})
def lire_transfert(request, reference: str):
    """Lecture par enduroller, a usage unique : 404 inconnu, 410 expire, revoque ou consomme."""
    from .transferts import consommer

    noter_identifiant(request, reference[:8])
    statut, donnees = consommer(reference)
    if statut == 404:
        raise ErreurIntegration("transfert_inconnu", "", 404)
    if statut == 410:
        raise ErreurIntegration("transfert_indisponible", "Expire, revoque ou deja lu.", 410)
    return donnees


def _ma_conversation(request, id):
    from messagerie.models import Conversation

    if not integration_active():
        raise Http404
    conversation = (Conversation.objects.select_related(
        "course", "profil_equipe", "profil_equipier", "annonce_equipe")
        .filter(pk=id, participants__user=request.user).first())
    if conversation is None:
        raise Http404
    return conversation


def _etat(request, conversation):
    from .transferts import transfert_en_cours, transfert_possible

    role = conversation.participants.get(user=request.user).role
    transfert = transfert_en_cours(conversation) or conversation.transferts.order_by(
        "-pk").first()
    return {
        "possible": transfert_possible(conversation, role),
        "equipe": conversation.profil_equipe.nom if conversation.profil_equipe else "",
        "course": conversation.course.nom,
        "transfert": transfert if role == "equipier" else None,
    }




@router.get("/integration/conversations/{id}/transfert", response=EtatTransfertOut,
            auth=session)
def etat_transfert(request, id: int):
    return _etat(request, _ma_conversation(request, id))


@router.post("/integration/conversations/{id}/transfert", response=EtatTransfertOut,
             auth=session)
def transmettre(request, id: int, donnees: TransfertIn):
    from .transferts import creer

    conversation = _ma_conversation(request, id)
    creer(request.user, conversation, donnees.nom, donnees.prenom, donnees.consentement)
    return _etat(request, conversation)


@router.post("/integration/conversations/{id}/transfert/revoquer", response=EtatTransfertOut,
             auth=session)
def revoquer_transfert(request, id: int):
    from .transferts import revoquer

    conversation = _ma_conversation(request, id)
    revoquer(request.user, conversation)
    return _etat(request, conversation)


# --- Places mises a jour depuis enduroller (fiche 7.6) ---

@router.post("/integration/equipes/{path:enduroller_key}/{numero}",
             response={200: EquipeEndurollerOut})
def equipe_modifiee(request, enduroller_key: str, numero: str, donnees: EquipeEndurollerIn):
    """Annonce liee introuvable : 404 silencieux, sans effet."""
    from .equipes import mettre_a_jour

    noter_identifiant(request, f"{enduroller_key}#{numero}")
    if min(donnees.nombre, donnees.composition_h, donnees.composition_f) < 0:
        raise ErreurIntegration("validation", "Valeurs positives attendues.", 400)
    annonce = mettre_a_jour(enduroller_key, numero, donnees.nombre, donnees.composition_h,
                            donnees.composition_f)
    if annonce is None:
        raise ErreurIntegration("annonce_introuvable", "", 404)
    return {"places": annonce.places if annonce.statut != "pourvue" else 0,
            "statut": annonce.statut}
