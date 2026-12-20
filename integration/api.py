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

from .actif import integration_active
from .schemas import CourseEndurollerIn, CourseEndurollerOut, JetonIn, PrefillEquipeOut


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
