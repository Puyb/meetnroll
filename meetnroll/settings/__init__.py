"""Chargement des settings : default.py, puis le module designe par LOCAL_SETTINGS
(par exemple ``.docker``), ou a defaut ``.local`` s'il existe (meme schema qu'enduroller)."""
import os
import sys
from importlib import import_module

from .default import *  # noqa: F401,F403

_module_local = os.environ.get("LOCAL_SETTINGS", "")
try:
    _module = import_module(_module_local or ".local", "meetnroll.settings")
except ImportError:
    if _module_local:
        raise
else:
    for _nom in dir(_module):
        if _nom.isupper():
            globals()[_nom] = getattr(_module, _nom)

if len(sys.argv) > 1 and sys.argv[1] == "test":
    # Les e-mails sont expedies directement (sans le worker), vers le backend locmem des tests.
    MAILS_SYNCHRONES = True
    # Les tests ne dependent pas d'un build du frontend (pas de manifeste Vite requis).
    DJANGO_VITE["default"]["dev_mode"] = True  # noqa: F405
    # `manage.py test` ne lance jamais le consommateur du canal `mail` : avec Redis, la file
    # jamais videe finirait par saturer (ChannelFull). Couche en memoire, comme dans enduroller.
    CHANNEL_LAYERS = {  # noqa: F405
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
            "CONFIG": {"capacity": 10000},
        }
    }
    # Cache propre a chaque lancement : rien ne fuit entre les tests et le Redis de developpement.
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
else:
    # Prefixe Redis = nom de la base : une instance Redis peut etre partagee sans collision.
    CHANNEL_LAYERS["default"].setdefault("CONFIG", {})["prefix"] = DATABASES["default"]["NAME"]  # noqa: F405
