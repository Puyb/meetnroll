from django.conf import settings
from django.shortcuts import render
from django.utils.translation import get_language
from django.views.decorators.csrf import ensure_csrf_cookie

from .meta import resoudre_meta


@ensure_csrf_cookie
def spa(request, *args, **kwargs):
    """Sert le gabarit de la SPA pour toute route hors API, allauth, admin, static et media.

    Le routage est fait cote client (Vue Router) ; une route inconnue y affiche la page 404.
    """
    langue = (get_language() or settings.LANGUAGE_CODE)[:2]
    meta = resoudre_meta(request)
    image = meta.image
    if image and image.startswith("/"):
        image = f"{settings.SITE_URL}{image}"
    contexte = {
        "langue": langue,
        "meta": meta,
        "meta_image": image,
        "meta_url": f"{settings.SITE_URL}{request.path}",
        "config_spa": {"csrfCookieName": settings.CSRF_COOKIE_NAME, "langue": langue,
                       "turnstileSitekey": getattr(settings, "TURNSTILE_SITEKEY", "")},
    }
    reponse = render(request, "spa.html", contexte)
    if meta.robots:
        reponse["X-Robots-Tag"] = meta.robots  # les robots ne lisent pas toujours la balise
    return reponse
