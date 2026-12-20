"""E-mail de test fictif pour la delivrabilite (fiche 3.6) : memes en-tetes qu'une
notification, sans aucune donnee de membre ni jeton reel."""
import uuid

from django.conf import settings
from django.core.management.base import BaseCommand

from mails.envoi import envoyer


class Command(BaseCommand):
    help = "Envoie un e-mail de test fictif (mail-tester, Gmail, Outlook...)."

    def add_arguments(self, parser):
        parser.add_argument("adresse")

    def handle(self, *args, adresse, **options):
        fictif = uuid.uuid4().hex
        maillog = envoyer(
            destinataire=adresse,
            sujet="Les Rouleurs · Course de test · Meet and Roll",
            gabarit="test_delivrabilite",
            contexte={},
            type="test_delivrabilite",
            nom_expediteur="Les Rouleurs via Meet and Roll",
            reply_to=[f"r+{fictif}@{settings.REPLY_DOMAIN}"],
            entetes={"X-Meetnroll-Type": "test"},
        )
        self.stdout.write(f"E-mail de test confie au worker (MailLog {maillog.pk}).")
