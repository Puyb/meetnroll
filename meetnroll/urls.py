from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from comptes.views import connexion_admin, point_d_entree_desactive

from .api import api
from .views import alias_ou_spa, spa

# Aucun mot de passe (fiche 0.2) et adresse e-mail non modifiable (revue de code du 22/12/2026,
# point 11) : ces points d'entree d'allauth repondent 404. Ils sont declares AVANT l'include
# d'allauth ; le test des 404 sert de garde-fou a chaque montee de version d'allauth (les
# chemins peuvent changer).
CHEMINS_DESACTIVES = [
    "auth/login",
    "auth/reauthenticate",
    "auth/password/request",
    "auth/password/reset",
    "account/password/change",
    "account/email",  # ajout, changement, suppression d'adresse
]
refus = [
    path(f"_allauth/{client}/v1/{chemin}", point_d_entree_desactive)
    for client in ("browser", "app")
    for chemin in CHEMINS_DESACTIVES
]

urlpatterns = [
    *refus,
    path("_allauth/", include("allauth.headless.urls")),
    path("admin/login/", connexion_admin, name="connexion_admin"),
    path("admin/", admin.site.urls),
    path("api/v1/", api.urls),
]

if settings.DEBUG:
    # En developpement (runserver) ; en production, uwsgi sert /media (docker-start.sh).
    from django.conf.urls.static import static

    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if "debug_toolbar" in settings.INSTALLED_APPS:
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]

# En dernier : toute autre URL sert la SPA (les prefixes reserves doivent rester alignes
# avec les uid de course interdits, fiche 1.1).
PREFIXES_RESERVES = ("api", "_allauth", "admin", "static", "media", "__debug__")
urlpatterns += [
    # Adresse courte d'une lignee de courses (fiche 8.3), avant la route generique
    re_path(r"^(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)/?$", alias_ou_spa, name="alias"),
    re_path(r"^(?!(?:%s)(?:/|$)).*$" % "|".join(PREFIXES_RESERVES), spa, name="spa"),
]
