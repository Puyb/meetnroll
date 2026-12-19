"""Instance unique de l'API, montee sur /api/v1/ (fiche 0.3). Chaque app ajoute son routeur."""
from ninja import NinjaAPI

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


@api.exception_handler(Conflit)
def _conflit(request, erreur):
    return api.create_response(
        request, {"detail": erreur.message, "code": erreur.code, **erreur.extra}, status=409
    )


@api.exception_handler(TransitionInterdite)
def _transition_interdite(request, erreur):
    return api.create_response(request, {"detail": str(erreur), "code": erreur.code}, status=409)
