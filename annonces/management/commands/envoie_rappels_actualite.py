from django.core.management.base import BaseCommand

from annonces.actualite import envoyer_rappels


class Command(BaseCommand):
    help = "Rappels « votre annonce est-elle toujours d'actualite ? » (quotidien, fiche 2.8)."

    def handle(self, *args, **options):
        bilan = envoyer_rappels()
        self.stdout.write(f"Rappels envoyes : {bilan['rappels']} ; "
                          f"annonces desactivees : {bilan['desactivees']}")
