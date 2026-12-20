"""Donnees des tests de bout en bout (fiche 4.6), idempotentes, dates relatives a aujourd'hui."""
import datetime

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from annonces.models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier
from courses.management.commands.setup_donnees_demo import CATEGORIES_DEMO
from courses.models import Categorie, Course

J = datetime.timedelta(days=1)


def compte(email, **extra):
    User = get_user_model()
    user = User.objects.filter(email=email).first()
    if user is None:
        user = User.objects.create_user(email=email, password=None, **extra)
    user.majeur_certifie_le = user.majeur_certifie_le or timezone.now()
    user.accepter_cgu(save=False)
    user.save()
    EmailAddress.objects.update_or_create(user=user, email=email,
                                          defaults={"verified": True, "primary": True})
    return user


class Command(BaseCommand):
    help = "Cree les comptes, profils et courses des tests de bout en bout."

    @transaction.atomic
    def handle(self, *args, **options):
        aujourd_hui = timezone.localdate()
        compte("e2e-admin@e2e.test", is_staff=True, is_superuser=True)
        proprio = compte("e2e-proprio@e2e.test")
        capitaine = compte("e2e-capitaine@e2e.test")
        equipier2 = compte("e2e-equipier2@e2e.test")
        ProfilEquipe.objects.update_or_create(responsable=capitaine, nom="Les Rouleurs", defaults={
            "pays": "FR", "langues_acceptees": ["fr"], "pratiques": ["endurance"],
            "niveau": "intermediaire", "presentation": "Équipe sympa du Mans."})
        ProfilEquipier.objects.update_or_create(user=equipier2, defaults={
            "pseudo": "Equipier2",
            "date_naissance": aujourd_hui.replace(year=aujourd_hui.year - 30),
            "sexe": "H", "langues": ["fr"], "pratiques": ["endurance"], "niveau": "confirme",
            "patins": "en_ligne"})

        def course(uid, nom, fermeture, date, active=True, publiee=True):
            objet, _ = Course.objects.update_or_create(uid=uid, defaults={
                "proprietaire": proprio, "nom": nom, "organisateur": "E2E",
                "ville": "Le Mans", "pays": "FR", "url": "https://e2e.test/",
                "date_fermeture_inscriptions": fermeture, "date_course": date,
                "active": active, "publiee": publiee})
            return objet

        gabarit = course("e2e-gabarit-2026", "Course E2E 2026", aujourd_hui + 20 * J,
                         aujourd_hui + 40 * J, active=False, publiee=False)
        for ordre, (code, nom, epreuve, mini, maxi, min_age, max_age, sexe, patins,
                    description) in enumerate(CATEGORIES_DEMO):
            Categorie.objects.update_or_create(course=gabarit, code=code, defaults={
                "nom": nom, "epreuve": epreuve, "ordre": ordre, "min_equipiers": mini,
                "max_equipiers": maxi, "min_age": min_age, "max_age": max_age, "sexe": sexe,
                "patins": patins, "description": description})
        course("e2e-fermee", "Course E2E fermée", aujourd_hui - 2 * J, aujourd_hui + 10 * J)
        # Course ouverte des tests complementaires (independants du scenario principal)
        ouverte = course("e2e-ouverte", "Course E2E ouverte", aujourd_hui + 20 * J,
                         aujourd_hui + 40 * J)
        for ordre, (code, nom, epreuve, mini, maxi, min_age, max_age, sexe, patins,
                    description) in enumerate(CATEGORIES_DEMO):
            Categorie.objects.update_or_create(course=ouverte, code=code, defaults={
                "nom": nom, "epreuve": epreuve, "ordre": ordre, "min_equipiers": mini,
                "max_equipiers": maxi, "min_age": min_age, "max_age": max_age, "sexe": sexe,
                "patins": patins, "description": description})
        public = compte("e2e-public@e2e.test")
        profil_public, _ = ProfilEquipier.objects.update_or_create(user=public, defaults={
            "pseudo": "Publique", "date_naissance": aujourd_hui.replace(
                year=aujourd_hui.year - 33), "sexe": "F", "langues": ["fr", "en"],
            "pratiques": ["endurance"], "niveau": "confirme", "patins": "quad",
            "club": "RC E2E", "presentation": "Je cherche une équipe."})
        AnnonceEquipier.objects.update_or_create(profil=profil_public, course=ouverte, defaults={
            "objectif": "performance", "publique": True, "message": "Motivée !"})
        rouleurs = ProfilEquipe.objects.get(responsable=capitaine, nom="Les Rouleurs")
        AnnonceEquipe.objects.update_or_create(profil=rouleurs, course=ouverte, defaults={
            "objectif": "fun", "publique": True, "places": 3})
        course("e2e-terminee", "Course E2E terminée", aujourd_hui - 30 * J,
               aujourd_hui - 1 * J)
        self.stdout.write("Donnees e2e pretes.")
