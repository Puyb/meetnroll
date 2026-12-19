"""Instance unique de l'API, montee sur /api/v1/ (fiche 0.3). Chaque app ajoute son routeur."""
from ninja import NinjaAPI

from .api_outils import docs_seulement_en_debug, public

api = NinjaAPI(
    title="Meet and Roll",
    version="1",
    urls_namespace="api",
    auth=public,
    docs_decorator=docs_seulement_en_debug,
)

api.add_router("/", "comptes.api.router")
api.add_router("/", "courses.api.router")
