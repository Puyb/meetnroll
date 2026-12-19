import datetime

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipierFactory,
)
from annonces.models import ProfilEquipier
from comptes.factories import UserFactory
from courses.eligibilite import age_a
from courses.factories import CategorieFactory
from meetnroll.tests_outils import date_figee


class AgeTests(TestCase):
    def test_age_a(self):
        naissance = datetime.date(2000, 6, 15)
        self.assertEqual(age_a(naissance, datetime.date(2018, 6, 14)), 17)
        self.assertEqual(age_a(naissance, datetime.date(2018, 6, 15)), 18)

    def test_ne_un_29_fevrier(self):
        naissance = datetime.date(2008, 2, 29)
        self.assertEqual(age_a(naissance, datetime.date(2026, 2, 27)), 17)
        self.assertEqual(age_a(naissance, datetime.date(2026, 2, 28)), 18)
        self.assertEqual(age_a(naissance, datetime.date(2028, 2, 28)), 19)
        self.assertEqual(age_a(naissance, datetime.date(2028, 2, 29)), 20)


class ProfilEquipierTests(TestCase):
    def profil(self, **kwargs):
        return ProfilEquipierFactory.build(user=UserFactory(), **kwargs)

    def test_majorite_a_la_date_de_saisie(self):
        with date_figee(datetime.date(2026, 6, 15)):
            self.profil(date_naissance=datetime.date(2008, 6, 15)).full_clean()
            with self.assertRaises(ValidationError) as contexte:
                self.profil(date_naissance=datetime.date(2008, 6, 16)).full_clean()
        self.assertIn("date_naissance", contexte.exception.message_dict)

    def test_majorite_29_fevrier(self):
        with date_figee(datetime.date(2026, 2, 28)):
            self.profil(date_naissance=datetime.date(2008, 2, 29)).full_clean()
        with date_figee(datetime.date(2026, 2, 27)), self.assertRaises(ValidationError):
            self.profil(date_naissance=datetime.date(2008, 2, 29)).full_clean()

    def test_aucun_champ_de_localisation(self):
        noms = {champ.name for champ in ProfilEquipier._meta.get_fields()}
        self.assertFalse(noms & {"pays", "ville", "code_postal", "region"})
        self.assertFalse(hasattr(ProfilEquipier, "age"))

    def test_validations_des_listes_et_du_pseudo(self):
        cas = [({"langues": []}, "langues"), ({"langues": ["xx"]}, "langues"),
               ({"langues": ["fr", "fr"]}, "langues"), ({"pratiques": []}, "pratiques"),
               ({"pratiques": ["nage"]}, "pratiques"), ({"pseudo": " a "}, "pseudo")]
        for valeurs, champ in cas:
            with self.assertRaises(ValidationError, msg=valeurs) as contexte:
                self.profil(**valeurs).full_clean()
            self.assertIn(champ, contexte.exception.message_dict)

    def test_pseudo_nettoye(self):
        profil = self.profil(pseudo="  Alice  ")
        profil.full_clean()
        self.assertEqual(profil.pseudo, "Alice")

    def test_nom_de_photo_aleatoire(self):
        from annonces.models import chemin_photo

        profil = self.profil(pseudo="Alice")
        chemin = chemin_photo(profil, "Alice Dupont.JPG")
        self.assertTrue(chemin.startswith("profils/photos/"))
        self.assertTrue(chemin.endswith(".jpg"))
        self.assertNotIn("Alice", chemin)


class ContraintesAnnoncesTests(TestCase):
    def test_une_seule_annonce_equipier_non_close(self):
        annonce = AnnonceEquipierFactory()
        with self.assertRaises(IntegrityError), transaction.atomic():
            AnnonceEquipierFactory(profil=annonce.profil, course=annonce.course,
                                   statut="desactivee")
        for statut in ("pourvue", "expiree"):
            type(annonce).objects.filter(pk=annonce.pk).update(statut=statut)
            AnnonceEquipierFactory(profil=annonce.profil, course=annonce.course).delete()

    def test_une_seule_annonce_equipe_non_close(self):
        annonce = AnnonceEquipeFactory()
        with self.assertRaises(IntegrityError), transaction.atomic():
            AnnonceEquipeFactory(profil=annonce.profil, course=annonce.course)
        annonce.statut = "expiree"
        annonce.save()
        AnnonceEquipeFactory(profil=annonce.profil, course=annonce.course)

    def test_places_obligatoires_si_active(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            AnnonceEquipeFactory(places=0)
        AnnonceEquipeFactory(places=0, statut="pourvue")

    def test_categorie_d_une_autre_course(self):
        annonce = AnnonceEquipierFactory()
        bonne = CategorieFactory(course=annonce.course)
        autre = CategorieFactory()
        annonce.categories.add(bonne)
        # add() n'ouvre pas de point de sauvegarde : l'erreur annule la transaction englobante.
        with self.assertRaises(ValidationError), transaction.atomic():
            annonce.categories.add(autre)
        self.assertEqual(list(annonce.categories.all()), [bonne])
        equipe = AnnonceEquipeFactory(course=annonce.course)
        with self.assertRaises(ValidationError), transaction.atomic():
            equipe.categories.set([autre])

    def test_publiee_le_au_premier_passage(self):
        annonce = AnnonceEquipierFactory(publique=False)
        self.assertIsNone(annonce.publiee_le)
        annonce.publier()
        premiere = annonce.publiee_le
        self.assertIsNotNone(premiere)
        annonce.rendre_privee()
        annonce.publier()
        annonce.refresh_from_db()
        self.assertEqual(annonce.publiee_le, premiere)
