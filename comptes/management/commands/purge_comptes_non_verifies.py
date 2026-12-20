"""Supprime les comptes jamais verifies (fiche 2.8). Les adresses ne sont pas journalisees."""
import datetime

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Exists, OuterRef
from django.utils import timezone


def comptes_a_purger():
    from allauth.account.models import EmailAddress

    limite = timezone.now() - datetime.timedelta(days=settings.PURGE_COMPTES_NON_VERIFIES_JOURS)
    verifiee = EmailAddress.objects.filter(user=OuterRef("pk"), verified=True)
    return (get_user_model().objects
            .filter(date_joined__lt=limite, is_staff=False, is_superuser=False)
            .exclude(Exists(verifiee)))


class Command(BaseCommand):
    help = "Supprime les comptes sans adresse verifiee, crees il y a plus de N jours."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="Compte sans supprimer")

    def handle(self, *args, dry_run=False, **options):
        comptes = comptes_a_purger()
        nombre = comptes.count()
        # Candidatures pour une adresse deja inscrite, jamais confirmees par le code (2.9).
        from messagerie.models import MessageEnAttente

        attentes = MessageEnAttente.objects.filter(
            donnees__isnull=False, cree_le__lt=timezone.now() - datetime.timedelta(days=1))
        nombre_attentes = attentes.count()
        if not dry_run:
            for compte in comptes:
                compte.delete()  # cascade : profil, annonces, messages en attente
            attentes.delete()
        verbe = "a supprimer" if dry_run else "supprimes"
        self.stdout.write(f"Comptes non verifies {verbe} : {nombre}")
        self.stdout.write(f"Candidatures non confirmees {verbe} : {nombre_attentes}")
