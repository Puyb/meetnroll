"""Lecture des variables d'environnement et reglages qui en derivent.

Toute la configuration qui depend du serveur passe par l'environnement (spec §8.1 bis) :
le projet doit pouvoir changer de serveur ou de domaine sans changer de code.
"""
import os
from collections.abc import Mapping


def env(nom, defaut="", environ: Mapping | None = None):
    environ = os.environ if environ is None else environ
    valeur = environ.get(nom, "")
    return valeur if valeur != "" else defaut


def env_bool(nom, defaut=False, environ: Mapping | None = None):
    valeur = env(nom, None, environ)
    if valeur is None:
        return defaut
    return valeur.strip().lower() in ("1", "true", "yes", "oui", "on")


def env_list(nom, defaut=None, environ: Mapping | None = None):
    valeur = env(nom, None, environ)
    if valeur is None:
        return list(defaut or [])
    return [element.strip() for element in valeur.split(",") if element.strip()]


def reglages_domaine(environ: Mapping | None = None) -> dict:
    """Reglages lies au domaine public et aux cookies.

    Tout derive de SITE_DOMAIN (``meet.enduroller.fr`` par defaut), sauf surcharge explicite.

    Cookies : Meet and Roll partage le domaine parent ``enduroller.fr`` avec enduroller,
    mais aucun cookie ne doit etre partage entre les deux sites.
    - host-only : jamais d'attribut Domain, donc jamais envoyes a un autre nom d'hote ;
    - noms propres : si enduroller posait un jour un cookie avec ``Domain=.enduroller.fr``,
      le navigateur l'enverrait aussi ici ; un nom identique entrerait en collision.
      Le prefixe ``__Host-`` impose en plus Secure, Path=/ et l'absence de Domain ;
      il exige HTTPS, d'ou les noms ``mnr_*`` en developpement HTTP.
    """
    site_domain = env("SITE_DOMAIN", "meet.enduroller.fr", environ)
    https = env_bool("HTTPS", True, environ)
    schema = "https" if https else "http"
    site_url = env("SITE_URL", f"{schema}://{site_domain}", environ).rstrip("/")
    return {
        "SITE_DOMAIN": site_domain,
        "HTTPS": https,
        "SITE_URL": site_url,
        "ALLOWED_HOSTS": env_list("ALLOWED_HOSTS", [site_domain], environ),
        "REPLY_DOMAIN": env("REPLY_DOMAIN", f"reply.{site_domain}", environ),
        "DEFAULT_FROM_EMAIL": env("DEFAULT_FROM_EMAIL", f"notifications@{site_domain}", environ),
        "CSRF_TRUSTED_ORIGINS": env_list("CSRF_TRUSTED_ORIGINS", [site_url], environ),
        "SESSION_COOKIE_DOMAIN": None,
        "CSRF_COOKIE_DOMAIN": None,
        "LANGUAGE_COOKIE_DOMAIN": None,
        "SESSION_COOKIE_NAME": "__Host-mnr_session" if https else "mnr_session",
        "CSRF_COOKIE_NAME": "__Host-mnr_csrf" if https else "mnr_csrf",
        "LANGUAGE_COOKIE_NAME": "mnr_langue",
        "SESSION_COOKIE_SECURE": https,
        "CSRF_COOKIE_SECURE": https,
        "LANGUAGE_COOKIE_SECURE": https,
    }
