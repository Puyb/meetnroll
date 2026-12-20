from django.core.management.base import BaseCommand

from annonces.actualite import expirer_annonces


class Command(BaseCommand):
    help = "Expire les annonces des courses aux inscriptions closes (quotidien, fiche 2.8)."

    def handle(self, *args, **options):
        self.stdout.write(f"Annonces expirees : {expirer_annonces()}")
