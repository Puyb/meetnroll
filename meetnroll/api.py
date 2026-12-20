"""Instance unique de l'API, montee sur /api/v1/ (fiche 0.3). Chaque app ajoute son routeur."""
from django.utils.translation import gettext as _
from ninja import NinjaAPI
from ninja.errors import ValidationError

from annonces.models import TransitionInterdite
from integration.api import ErreurIntegration
from messagerie.services import ContactRefuse
from moderation.limites import LimiteAtteinte
from moderation.turnstile import CaptchaInvalide

from .api_outils import Conflit, ErreurMetier, docs_seulement_en_debug, public

api = NinjaAPI(
    title="Meet and Roll",
    version="1",
    urls_namespace="api",
    auth=public,
    docs_decorator=docs_seulement_en_debug,
)

api.add_router("/", "comptes.api.router")
api.add_router("/", "courses.api.router")
api.add_router("/", "annonces.api.router")
api.add_router("/", "messagerie.api.router")
api.add_router("/", "moderation.api.router")
api.add_router("/", "matchmaking.api.router")
api.add_router("/", "integration.api.router")


@api.exception_handler(Conflit)
def _conflit(request, erreur):
    return api.create_response(
        request, {"detail": erreur.message, "code": erreur.code, **erreur.extra},
        status=erreur.statut,
    )


@api.exception_handler(ContactRefuse)
def _contact_refuse(request, erreur):
    """Refus de la messagerie : code stable traduit par le frontend (429 pour une limite)."""
    statut = 429 if erreur.code == "limite_atteinte" else 409
    return api.create_response(request, {"detail": erreur.code, "code": erreur.code},
                               status=statut)


@api.exception_handler(LimiteAtteinte)
def _limite(request, erreur):
    """429 (fiche 4.1) : l'action et l'heure a partir de laquelle reessayer."""
    return api.create_response(request, {
        "detail": "limite_atteinte", "code": "limite_atteinte", "action": erreur.action,
        "limite": erreur.limite,
        "reessayer_apres": erreur.reessayer_apres.isoformat() if erreur.reessayer_apres else None,
    }, status=429)


@api.exception_handler(CaptchaInvalide)
def _captcha(request, erreur):
    return api.create_response(request, {"detail": "captcha_invalide",
                                         "code": "captcha_invalide"}, status=400)


@api.exception_handler(TransitionInterdite)
def _transition_interdite(request, erreur):
    return api.create_response(request, {"detail": str(erreur), "code": erreur.code}, status=409)


# Erreurs de type detectees par Pydantic (avant la vue) : message generique traduit a la place du
# texte anglais technique. Les erreurs metier (ErreurMetier : erreur_champ, full_clean) gardent
# le leur.
TYPES_PYDANTIC = {
    "missing": lambda: _("Ce champ est obligatoire."),
    "literal_error": lambda: _("Choisissez une valeur dans la liste."),
    "enum": lambda: _("Choisissez une valeur dans la liste."),
}


@api.exception_handler(ValidationError)
def _validation(request, erreur):
    if isinstance(erreur, ErreurMetier):
        return api.create_response(request, {"detail": erreur.errors}, status=422)
    details = []
    for detail in erreur.errors:
        detail = dict(detail)
        detail["msg"] = TYPES_PYDANTIC.get(detail.get("type"), lambda: _("Valeur invalide."))()
        details.append(detail)
    return api.create_response(request, {"detail": details}, status=422)


@api.exception_handler(ErreurIntegration)
def _integration(request, erreur):
    """API d'integration (fiche 7.1) : {"erreur": code, "detail": ...}."""
    return api.create_response(request, {"erreur": erreur.code, "detail": erreur.detail},
                               status=erreur.statut)
