from urllib.parse import urlencode

from django.http import Http404, HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
def refus_mot_de_passe(request, *args, **kwargs):
    """Meet and Roll n'a pas de mot de passe : ces points d'entree d'allauth n'existent pas."""
    raise Http404


def connexion_admin(request):
    """L'admin Django n'a pas de formulaire de mot de passe : connexion par code dans la SPA."""
    suivant = request.GET.get("next") or "/admin/"
    if not url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()}):
        suivant = "/admin/"
    if request.user.is_authenticated and request.user.is_staff:
        return HttpResponseRedirect(suivant)
    return HttpResponseRedirect(f"/connexion?{urlencode({'next': suivant})}")
