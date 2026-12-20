from django.conf import settings
from django.shortcuts import render
from django.utils import translation
from django.utils.translation import get_language
from django.views.decorators.csrf import ensure_csrf_cookie

from .meta import resoudre_meta


@ensure_csrf_cookie
def spa(request, *args, **kwargs):
    """Sert le gabarit de la SPA pour toute route hors API, allauth, admin, static et media.

    Le routage est fait cote client (Vue Router) ; une route inconnue y affiche la page 404.
    """
    langue = (get_language() or settings.LANGUAGE_CODE)[:2]
    demandee = request.GET.get("lang", "")
    codes = [code for code, _nom in settings.LANGUAGES]
    if demandee in codes:  # lien hreflang (fiche 8.2)
        langue = demandee
        translation.activate(langue)
    meta = resoudre_meta(request)
    image = meta.image
    if image and image.startswith("/"):
        image = f"{settings.SITE_URL}{image}"
    contexte = {
        "langue": langue,
        "meta": meta,
        "meta_image": image,
        "meta_url": f"{settings.SITE_URL}{request.path}",
        # Versions de la page dans chaque langue, pour les pages indexables (fiche 8.2)
        "alternates": [] if meta.robots else [
            (code, f"{settings.SITE_URL}{request.path}?lang={code}") for code in codes],
        "og_locale": {"fr": "fr_FR", "en": "en_GB", "de": "de_DE", "it": "it_IT"}.get(langue),
        "config_spa": {"csrfCookieName": settings.CSRF_COOKIE_NAME, "langue": langue,
                       "turnstileSitekey": getattr(settings, "TURNSTILE_SITEKEY", "")},
    }
    reponse = render(request, "spa.html", contexte)
    if meta.robots:
        reponse["X-Robots-Tag"] = meta.robots  # les robots ne lisent pas toujours la balise
    return reponse


def alias_ou_spa(request, slug):
    """/<slug> (fiche 8.3) : adresse courte d'une lignee de courses, sinon la SPA. Redirection
    302, la cible change chaque annee ; sans edition visible, page « a venir »."""
    from django.shortcuts import redirect

    from courses.lignees import resoudre
    from courses.models import AliasCourse

    alias = AliasCourse.objects.select_related("course").filter(slug=slug).first()
    if alias is None:
        return spa(request)
    prochaine, _derniere = resoudre(alias)
    if prochaine is not None:
        return redirect(f"/courses/{prochaine.uid}")
    return redirect(f"/edition-a-venir/{slug}")
