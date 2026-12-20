from django.core.management.base import BaseCommand

from messagerie.notifications import envoyer_notifications


class Command(BaseCommand):
    help = "Notifications groupees des nouveaux messages (chaque minute, fiche 3.3)."

    def handle(self, *args, **options):
        nombre = envoyer_notifications()
        if nombre:
            self.stdout.write(f"Notifications envoyees : {nombre}")
