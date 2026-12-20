from django.apps import AppConfig


class MessagerieConfig(AppConfig):
    name = "messagerie"

    def ready(self):
        from . import recepteurs  # noqa: F401
