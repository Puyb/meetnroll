"""L'integration enduroller n'est active que si elle est entierement configuree (fiche 7.1) :
sinon ses routes repondent 404 et aucun lien n'est affiche."""
from django.conf import settings


def integration_active() -> bool:
    return bool(settings.ENDUROLLER_URL and settings.INTEGRATION_SECRET
                and settings.INTEGRATION_API_KEY)
