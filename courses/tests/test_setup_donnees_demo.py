from django.core.management import call_command
from django.test import TestCase

from courses.models import Categorie, Course


class SetupDonneesDemoTests(TestCase):
    def lancer(self, *args):
        call_command("setup_donnees_demo", *args, stdout=open("/dev/null", "w"))

    def test_idempotente(self):
        self.lancer()
        self.lancer()
        self.assertEqual(Course.objects.count(), 1)
        self.assertEqual(Categorie.objects.count(), 7)

    def test_contenu(self):
        self.lancer("--proprietaire", "orga@example.com")
        course = Course.objects.get()
        self.assertTrue(course.uid.startswith("demo-"))
        self.assertEqual(course.proprietaire.email, "orga@example.com")
        self.assertTrue(course.visible)
        self.assertEqual(course.periode, "ouverte")
        categories = {c.code: c for c in course.categories.all()}
        self.assertEqual(set(categories),
                         {"DUX", "DUF", "SNX", "SNF", "VEX", "QDX", "JNX"})
        self.assertTrue(categories["JNX"].aucun_membre_eligible)
        self.assertEqual(categories["QDX"].patins, "quad")
        self.assertEqual(categories["VEX"].min_age, 35)
        self.assertEqual(categories["DUF"].sexe, "F")
        self.assertEqual((categories["SNX"].min_equipiers, categories["SNX"].max_equipiers),
                         (3, 5))
        for categorie in categories.values():
            categorie.full_clean()
