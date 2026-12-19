from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from .api import api
from .views import spa

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", api.urls),
]

if "debug_toolbar" in settings.INSTALLED_APPS:
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]

# En dernier : toute autre URL sert la SPA (les prefixes reserves doivent rester alignes
# avec les uid de course interdits, fiche 1.1).
PREFIXES_RESERVES = ("api", "_allauth", "admin", "static", "media", "__debug__")
urlpatterns += [
    re_path(r"^(?!(?:%s)(?:/|$)).*$" % "|".join(PREFIXES_RESERVES), spa, name="spa"),
]
