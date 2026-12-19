"""Donnees de demonstration : un proprietaire, une course et ses categories (fiche 1.1).

Les categories reprennent le modele « Challenge Grand Nord » d'enduroller (cle ``paris`` de
``inscriptions/static/course_models.json``), en attendant celles des 24h du Mans. Les regles
de la fonction ``validation`` JavaScript ne sont pas evaluees : elles sont resumees dans la
description. Idempotente : une deuxieme execution met a jour sans creer de doublon.
"""
import datetime

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from courses.models import Categorie, Course

CATEGORIES_DEMO = [
    # code, nom, epreuve, min, max, min_age, max_age, sexe, patins, description
    ("DUX", "Duo homme ou mixte", "6h", 2, 2, 18, None, "HX", "indifferent", ""),
    ("DUF", "Duo femme", "6h", 2, 2, 18, None, "F", "indifferent", ""),
    ("SNX", "Sénior homme ou mixte", "6h", 3, 5, 14, None, "HX", "indifferent",
     "Au moins un équipier majeur et au moins un équipier de moins de 35 ans"),
    ("SNF", "Sénior femme", "6h", 3, 5, 14, None, "F", "indifferent",
     "Au moins une équipière majeure et au moins une équipière de moins de 35 ans"),
    ("VEX", "Vétéran", "6h", 3, 5, 35, None, "", "indifferent", ""),
    ("QDX", "Quad", "6h", 3, 5, 14, None, "", "quad", ""),
    ("JNX", "Junior", "6h", 3, 5, 12, 17, "", "indifferent", "Aucun équipier majeur"),
]


class Command(BaseCommand):
    help = "Cree ou met a jour la course de demonstration et ses categories."

    def add_arguments(self, parser):
        parser.add_argument("--proprietaire", default="demo@example.com",
                            help="E-mail du compte proprietaire (cree au besoin)")
        parser.add_argument("--fermeture", type=int, default=60,
                            help="Fermeture des inscriptions dans N jours (60 par defaut)")
        parser.add_argument("--course", type=int, default=90,
                            help="Date de la course dans N jours (90 par defaut)")

    @transaction.atomic
    def handle(self, *args, proprietaire, fermeture, course, **options):
        aujourd_hui = timezone.localdate()
        date_course = aujourd_hui + datetime.timedelta(days=course)
        date_fermeture = aujourd_hui + datetime.timedelta(days=min(fermeture, course))

        User = get_user_model()
        user = User.objects.filter(email__iexact=proprietaire).first()
        if user is None:
            user = User.objects.create_user(email=proprietaire, password=None)
        EmailAddress.objects.update_or_create(
            user=user, email=user.email, defaults={"verified": True, "primary": True}
        )

        objet, creee = Course.objects.update_or_create(
            uid=f"demo-{date_course.year}",
            defaults={
                "proprietaire": user,
                "nom": "Course de démonstration (6 h)",
                "organisateur": "Meet and Roll",
                "ville": "Le Mans",
                "pays": "FR",
                "url": "https://meet.enduroller.fr/",
                "description": "Course fictive pour essayer Meet and Roll.",
                "lien_organisation": "autre",
                "date_course": date_course,
                "date_fermeture_inscriptions": date_fermeture,
                "active": True,
                "publiee": True,
            },
        )
        for ordre, (code, nom, epreuve, mini, maxi, min_age, max_age, sexe, patins,
                    description) in enumerate(CATEGORIES_DEMO):
            Categorie.objects.update_or_create(
                course=objet, code=code,
                defaults={
                    "nom": nom, "epreuve": epreuve, "ordre": ordre,
                    "min_equipiers": mini, "max_equipiers": maxi,
                    "min_age": min_age, "max_age": max_age, "sexe": sexe,
                    "patins": patins, "description": description,
                },
            )
        self.stdout.write(self.style.SUCCESS(
            f"Course {objet.uid} {'creee' if creee else 'mise a jour'} "
            f"({len(CATEGORIES_DEMO)} categories), proprietaire {user.email}"
        ))
