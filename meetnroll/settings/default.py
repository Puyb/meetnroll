"""Reglages communs, independants de l'environnement.

Ce qui depend du serveur est dans docker.py."""
import datetime
from pathlib import Path

from .environnement import reglages_domaine

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = "a-remplacer-par-la-variable-SECRET_KEY"
DEBUG = False

INSTALLED_APPS = [
    "django.contrib.admin",
    # Avant django.contrib.auth : a nom egal, Django prend la commande de la premiere app
    # listee, et le createsuperuser de comptes (sans mot de passe, adresse verifiee) doit
    # masquer celui de Django.
    "comptes",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "channels",
    "ninja",
    "django_vite",
    "django_countries",
    "allauth",
    "allauth.account",
    "allauth.headless",
    "courses",
    "annonces",
    "messagerie",
    "matchmaking",
    "moderation",
    "mails",
    "integration",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "integration.middleware.JournalIntegration",  # fiche 7.1
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "meetnroll.urls"
WSGI_APPLICATION = "meetnroll.wsgi.application"
ASGI_APPLICATION = "meetnroll.routing.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "meetnroll" / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "meetnroll",
        "USER": "meetnroll",
        "PASSWORD": "",
        "HOST": "localhost",
        "PORT": "5432",
    }
}

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [("localhost", 6379)]},
    }
}

AUTH_USER_MODEL = "comptes.User"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "fr"
# FR et EN au MVP, DE et IT ensuite (fiche 8.2) ; chaines manquantes : retombee sur l'anglais
LANGUAGES = [("fr", "Français"), ("en", "English"), ("de", "Deutsch"), ("it", "Italiano")]
# Langues proposees dans les profils et annonces (ISO 639-1), les plus courantes en tete.
# Libelles : Intl.DisplayNames cote frontend.
LANGUES_PROPOSEES = [
    "fr", "en", "de", "it", "nl", "es", "pt",
    "ar", "ca", "cs", "da", "el", "eu", "fi", "hr", "hu", "ja", "ko", "lb", "no", "pl",
    "ro", "ru", "sk", "sl", "sr", "sv", "tr", "uk", "zh",
]
# Version des CGU et de la politique de confidentialite (fiche 4.4, frontend/src/legal) : la
# changer fait accepter la nouvelle version a la connexion suivante.
CGU_VERSION = "2026-12-20"

# Messagerie (fiches 3.1 et 3.3)
MESSAGE_LONGUEUR_MAX = 10_000
NOTIFICATION_DELAI_REGROUPEMENT = datetime.timedelta(minutes=10)
NOTIFICATION_HISTORIQUE = 5
MAIL_IN_TAILLE_MAX = 5 * 1024 * 1024  # fiche 3.4
MAIL_IN_HOST = ""  # lu dans .env par docker.py (MAIL_IN_*)

# Limites de debit par compte (fiche 4.1, §9.1)
MEETNROLL_LIMITES = {
    "annonce": {"par_jour": 3},
    "nouvelle_conversation": {"par_jour": 10, "par_jour_compte_recent": 3,
                              "compte_recent_heures": 48},
}
TURNSTILE_SITEKEY = ""
TURNSTILE_SECRET = ""
# allauth limite deja par IP et par adresse les demandes de code, inscriptions et verifications
# (ACCOUNT_RATE_LIMITS par defaut, verifie pour la fiche 4.1) : pas de surcharge. Ces limites
# exigent un cache partage (CACHES, Redis) et l'IP reelle du client (ALLAUTH_TRUSTED_PROXY_COUNT),
# regles dans docker.py.

# Matchmaking (fiche 5.1) : points par ecart entre valeurs ordinales ; score ramene sur 100
MATCHMAKING_BAREME = {
    "objectif": [50, 25, 0],
    "niveau": [35, 15, 0, 0],
    "experience": [15, 7, 0],
}

# Moderation (fiche 4.2) : auteurs distincts de signalements avant suspension automatique
MODERATION_SEUIL_SUSPENSION_AUTO = 3

# Durees de conservation (fiche 4.5, §9.3), en jours
MEETNROLL_RETENTION = {
    "annonces_conversations_apres_course": 365,
    "compte_inactif": 3 * 365,
    "delai_apres_avertissement": 30,
    "journaux_mails": 365,
    "mails_entrants": 30,
    # Fiche 7.5 : nom et prenom transmis a enduroller, effaces apres l'expiration du lien
    "transferts_apres_expiration": 30,
    "journal_integration": 365,
}

# Taches planifiees des annonces (fiche 2.8)
RAPPEL_ACTUALITE_JOURS = 21
RAPPELS_AVANT_DESACTIVATION = 2
PURGE_COMPTES_NON_VERIFIES_JOURS = 7
LIEN_ACTUALITE_VALIDITE_JOURS = 30

LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Europe/Paris"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "_static"
# Fichiers construits par Vite (npm run build), collectes sous /static/ (fiche 0.4)
STATICFILES_DIRS = [d for d in [BASE_DIR / "frontend_dist"] if d.is_dir()]
# Destinataires des notifications de l'admin du site (fiche 1.2) ; lu dans .env par docker.py
ADMIN_EMAILS: list[str] = []

MEDIA_URL = "/media/"
# Taille maximale d'une image envoyee (logo de course, photo de profil). nginx : 10 Mo.
TAILLE_MAX_IMAGE = 5 * 1024 * 1024
# Et en pixels, avant decompression (40 Mpx, environ 160 Mo en memoire).
PIXELS_MAX_IMAGE = 40_000_000
MEDIA_ROOT = BASE_DIR / "media"

# Domaine et cookies : valeurs par defaut (meet.enduroller.fr, HTTPS), recalculees
# depuis l'environnement dans docker.py.
globals().update(reglages_domaine({}))
HEADLESS_FRONTEND_URLS = {
    "account_confirm_email": f"{SITE_URL}/compte/verification/{{key}}",  # noqa: F821
    "account_signup": f"{SITE_URL}/inscription",  # noqa: F821
}
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # la SPA lit le jeton CSRF (0.2, 0.4)
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
LANGUAGE_COOKIE_SAMESITE = "Lax"
# Le prefixe __Host- impose Path=/ : ne jamais modifier SESSION_COOKIE_PATH ni CSRF_COOKIE_PATH.

# SPA Vue servie par django-vite (fiche 0.4). En dev_mode, les scripts viennent du serveur Vite.
DJANGO_VITE = {
    "default": {
        "dev_mode": False,
        "dev_server_protocol": "http",
        "dev_server_host": "localhost",
        "dev_server_port": 5173,
        "manifest_path": BASE_DIR / "frontend_dist" / "manifest.json",
    }
}

# Comptes (fiche 0.2) : allauth headless, connexion uniquement par code e-mail, sans mot de passe.
AUTHENTICATION_BACKENDS = ["allauth.account.auth_backends.AuthenticationBackend"]
HEADLESS_ONLY = True
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]  # aucun champ de mot de passe
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True
# L'adresse d'un compte ne se change pas (revue de code du 22/12/2026, point 11) : sans mot de
# passe, la changer revenait a prendre le compte. Les points d'entree account/email repondent 404
# (meetnroll/urls.py) ; une seule adresse par compte.
ACCOUNT_CHANGE_EMAIL = False
ACCOUNT_MAX_EMAIL_ADDRESSES = 1
ACCOUNT_SIGNUP_FORM_CLASS = "comptes.forms.InscriptionForm"
ACCOUNT_ADAPTER = "comptes.adapter.AccountAdapter"
ACCOUNT_EMAIL_SUBJECT_PREFIX = ""
# Les limites d'envoi et d'essais de codes d'allauth restent actives (valeurs par defaut) :
# sans mot de passe, la securite du compte repose sur la boite mail.

# API django-ninja (fiche 0.3)
NINJA_PAGINATION_CLASS = "ninja.pagination.PageNumberPagination"
NINJA_PAGINATION_PER_PAGE = 20
NINJA_PAGINATION_MAX_PER_PAGE_SIZE = 100

# E-mails (fiche 0.5) : True = envoi direct sans passer par le worker Channels (tests).
MAILS_SYNCHRONES = False

# Integration enduroller (lot 7), vide par defaut
ENDUROLLER_URL = ""
INTEGRATION_SECRET = ""
INTEGRATION_SECRET_ANCIENS = []
INTEGRATION_API_KEY = ""
INTEGRATION_LIMITE_PAR_MINUTE = 120
