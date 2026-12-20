from django.test import TestCase

from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
from comptes.factories import UserFactory
from courses.factories import CourseFactory


class StatistiquesAdminTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(nom="Roller 24h", publiee=True)
        AnnonceEquipierFactory(course=self.course)
        AnnonceEquipeFactory(course=self.course, places=3)
        CourseFactory(active=False)

    def test_superutilisateur(self):
        self.client.force_login(UserFactory(is_superuser=True, is_staff=True, verifie=True))
        reponse = self.client.get("/admin/statistiques/")
        self.assertEqual(reponse.status_code, 200)
        stats = reponse.context["stats"]
        self.assertEqual(stats["courses"]["en_attente"], 1)
        self.assertEqual(stats["courses"]["ouverte"], 1)
        self.assertEqual((stats["equipiers_publics"], stats["places"]), (1, 3))
        self.assertEqual(reponse.context["courses"][0]["places"], 3)
        self.assertContains(reponse, "Roller 24h")
        self.assertContains(self.client.get("/admin/"), "/admin/statistiques/")

    def test_staff_non_superutilisateur_refuse(self):
        self.client.force_login(UserFactory(is_staff=True, verifie=True))
        self.assertEqual(self.client.get("/admin/statistiques/").status_code, 403)
