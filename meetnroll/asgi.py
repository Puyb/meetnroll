"""Point d'entree ASGI : configure Django puis sert l'application ASGI_APPLICATION."""
import os

import django
from channels.routing import get_default_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "meetnroll.settings")
django.setup()
application = get_default_application()
