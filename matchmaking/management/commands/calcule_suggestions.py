"""Calcul complet des suggestions (fiche 5.3), toutes les heures. Idempotent."""
import time

from django.core.management.base import BaseCommand
from django.db import transaction

from matchmaking.services import Bilan, courses_a_calculer, recalculer_course


class Command(BaseCommand):
    help = "Recalcule les suggestions des courses aux inscriptions ouvertes."

    def add_arguments(self, parser):
        parser.add_argument("--course", help="uid d'une seule course")
        parser.add_argument("--dry-run", action="store_true", help="Calcule sans enregistrer")

    def handle(self, *args, course=None, dry_run=False, **options):
        debut = time.monotonic()
        courses = courses_a_calculer()
        if course:
            courses = courses.filter(uid=course)
        total = Bilan()
        for objet in courses:
            with transaction.atomic():
                total.ajouter(recalculer_course(objet))
                if dry_run:
                    transaction.set_rollback(True)
        self.stdout.write(
            f"{courses.count()} course(s), {total.paires} paire(s) evaluee(s), "
            f"{total.creees} creee(s), {total.mises_a_jour} mise(s) a jour, "
            f"{total.devenues_incompatibles} devenue(s) incompatible(s) "
            f"en {time.monotonic() - debut:.1f} s{' (dry-run)' if dry_run else ''}")
