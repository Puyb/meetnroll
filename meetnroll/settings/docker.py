"""Reglages lus dans l'environnement (fichier .env du compose). Voir .env.example."""
import sys

from .default import *  # noqa: F401,F403
from .default import INSTALLED_APPS, MIDDLEWARE, TEMPLATES
from .environnement import env, env_bool, env_list, reglages_domaine

SECRET_KEY = env("SECRET_KEY")
DEBUG = env_bool("DEBUG", False)
TEMPLATES[0]["OPTIONS"]["debug"] = DEBUG

globals().update(reglages_domaine())
HEADLESS_FRONTEND_URLS = {
    "account_confirm_email": f"{SITE_URL}/compte/verification/{{key}}",  # noqa: F405
    "account_signup": f"{SITE_URL}/inscription",  # noqa: F405
}

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME", "meetnroll"),
        "USER": env("DB_USER", "meetnroll"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST", "db"),
        "PORT": env("DB_PORT", "5432"),
    }
}

REDIS_HOST = env("REDIS_HOST", "redis")
REDIS_PORT = int(env("REDIS_PORT", "6379"))
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [(REDIS_HOST, REDIS_PORT)],
            # Par defaut : 100 messages et 60 s, si bien qu'un gros envoi (digests) ou un
            # redemarrage du worker perdait des e-mails. Un message perdu quand meme est renvoye
            # par renvoie_mails (MailLog.contenu), apres un delai superieur a cette duree de vie.
            "capacity": 100_000,
            "expiry": 15 * 60,
        },
    }
}
# Cache partage par tous les processus (uwsgi, worker, cron) : les limites de debit d'allauth et
# de l'API d'integration y comptent leurs appels. Le cache en memoire par defaut compterait
# processus par processus. Base Redis 1 (0 pour Channels), prefixe = nom de la base de donnees.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": f"redis://{REDIS_HOST}:{REDIS_PORT}/1",
        "KEY_PREFIX": DATABASES["default"]["NAME"],
    }
}

EMAIL_HOST = env("EMAIL_HOST")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
if DEBUG and not EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
SERVER_EMAIL = env("SERVER_EMAIL", DEFAULT_FROM_EMAIL)  # noqa: F405 (defini par reglages_domaine)
# Admin du site : erreurs 500 (ADMINS) et notifications metier (nouvelle course a activer...)
ADMIN_EMAILS = env_list("ADMIN_EMAILS")
ADMINS = [("", adresse) for adresse in ADMIN_EMAILS]

# Boite de reception des reponses par e-mail et des bounces (fiches 3.4 et 3.5)
MAIL_IN_HOST = env("MAIL_IN_HOST")
MAIL_IN_PORT = int(env("MAIL_IN_PORT", "993"))
MAIL_IN_USER = env("MAIL_IN_USER")
MAIL_IN_PASSWORD = env("MAIL_IN_PASSWORD")
MAIL_IN_DOSSIER = env("MAIL_IN_DOSSIER", "INBOX")
MAIL_IN_DOSSIER_TRAITES = env("MAIL_IN_DOSSIER_TRAITES", "traites")
MAIL_IN_DOSSIER_REJETES = env("MAIL_IN_DOSSIER_REJETES", "rejetes")
MAIL_IN_INTERVALLE = int(env("MAIL_IN_INTERVALLE", "60"))

TURNSTILE_SITEKEY = env("TURNSTILE_SITEKEY")
TURNSTILE_SECRET = env("TURNSTILE_SECRET")

BANNISSEMENT_CLE = env("BANNISSEMENT_CLE")

ENDUROLLER_URL = env("ENDUROLLER_URL")
INTEGRATION_SECRET = env("INTEGRATION_SECRET")
INTEGRATION_SECRET_ANCIENS = env_list("INTEGRATION_SECRET_ANCIENS")
INTEGRATION_API_KEY = env("INTEGRATION_API_KEY")

MEDIA_ROOT = env("MEDIA_ROOT", "/app/media")

# Serveur Vite (rechargement a chaud) seulement en developpement, si VITE_DEV=True
DJANGO_VITE["default"]["dev_mode"] = DEBUG and env_bool("VITE_DEV", False)  # noqa: F405
DJANGO_VITE["default"]["dev_server_host"] = env("VITE_HOTE", "localhost")  # noqa: F405

# Nombre de reverse proxies devant Django. L'IP du client est l'entree de X-Forwarded-For ajoutee
# par le dernier d'entre eux (nginx : $proxy_add_x_forwarded_for) ; les entrees precedentes viennent
# du client et ne sont pas fiables. Sert aux limites de debit d'allauth et a Turnstile.
# Par defaut 1 avec HTTPS (nginx en facade, deploy/README.md), 0 sans (acces direct en dev).
ALLAUTH_TRUSTED_PROXY_COUNT = int(env("PROXIES_DE_CONFIANCE", "1" if HTTPS else "0"))  # noqa: F405

if env_bool("HTTPS", True):
    # Derriere le reverse proxy (fiche 0.6)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    if not DEBUG:
        # HSTS sur le seul nom de Meet and Roll : jamais includeSubDomains decide ici
        # (pose sur le domaine parent, il engagerait tout enduroller.fr).
        SECURE_HSTS_SECONDS = int(env("HSTS_SECONDES", "86400"))
        SECURE_HSTS_INCLUDE_SUBDOMAINS = False
        SECURE_HSTS_PRELOAD = False

if DEBUG and sys.argv[1:2] != ["test"]:
    # La barre de debug refuse de fonctionner pendant les tests.
    try:
        import debug_toolbar  # noqa: F401
    except ImportError:
        pass
    else:
        INSTALLED_APPS = [*INSTALLED_APPS, "debug_toolbar", "django_extensions"]
        MIDDLEWARE = ["debug_toolbar.middleware.DebugToolbarMiddleware", *MIDDLEWARE]
        INTERNAL_IPS = ["127.0.0.1"]
