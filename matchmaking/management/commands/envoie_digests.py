"""Digests des suggestions (fiche 5.5), chaque jour a 8 h."""
from django.core.management.base import BaseCommand

from comptes.models import User
from matchmaking.digests import candidats, envoyer_digest


class Command(BaseCommand):
    help = "Envoie les digests des nouvelles suggestions aux membres concernes."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--user", help="e-mail d'un seul membre")

    def handle(self, *args, dry_run=False, user=None, **options):
        membres = candidats()
        if user:
            membres = [m for m in membres if m.email == User.objects.normalize_email(user)]
        destinataires = annoncees = 0
        cache = {}  # groupes compatibles par course, calcules une fois
        for membre in membres:
            n = envoyer_digest(membre, dry_run=dry_run, cache=cache)
            if n:
                destinataires += 1
                annoncees += n
        self.stdout.write(f"{destinataires} destinataire(s), {annoncees} suggestion(s) ou "
                          f"invitation(s) annoncee(s){' (dry-run)' if dry_run else ''}")
