"""Instance unique de l'API, montee sur /api/v1/ (fiche 0.3). Chaque app ajoute son routeur."""
from django.utils.translation import gettext as _
from ninja import NinjaAPI
from ninja.errors import ValidationError

from annonces.models import TransitionInterdite

from .api_outils import Conflit, docs_seulement_en_debug, public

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


@api.exception_handler(Conflit)
def _conflit(request, erreur):
    return api.create_response(
        request, {"detail": erreur.message, "code": erreur.code, **erreur.extra}, status=409
    )


@api.exception_handler(TransitionInterdite)
def _transition_interdite(request, erreur):
    return api.create_response(request, {"detail": str(erreur), "code": erreur.code}, status=409)


# Erreurs de type detectees par Pydantic (avant la vue) : message generique traduit a la place
# du texte anglais technique. Les erreurs metier (erreur_champ, full_clean) gardent le leur.
TYPES_PYDANTIC = {
    "missing": lambda: _("Ce champ est obligatoire."),
    "literal_error": lambda: _("Choisissez une valeur dans la liste."),
    "enum": lambda: _("Choisissez une valeur dans la liste."),
}
TYPES_METIER = {"value_error"}


@api.exception_handler(ValidationError)
def _validation(request, erreur):
    details = []
    for detail in erreur.errors:
        detail = dict(detail)
        type_ = detail.get("type", "")
        if type_ not in TYPES_METIER:
            detail["msg"] = TYPES_PYDANTIC.get(type_, lambda: _("Valeur invalide."))()
        details.append(detail)
    return api.create_response(request, {"detail": details}, status=422)
