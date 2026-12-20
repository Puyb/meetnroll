from django.apps import AppConfig


class MailsConfig(AppConfig):
    name = "mails"

    def ready(self):
        from . import recepteurs  # noqa: F401
