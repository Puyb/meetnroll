from django.test import TestCase

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from annonces.models import AnnonceEquipe, AnnonceEquipier
from comptes.factories import UserFactory
from courses.factories import CourseFactory


class ListablesTests(TestCase):
    def test_exclusions_equipier(self):
        visible = AnnonceEquipierFactory()
        AnnonceEquipierFactory(publique=False)
        for statut in ("desactivee", "pourvue", "expiree", "suspendue"):
            AnnonceEquipierFactory(statut=statut)
        for traits in ({"inactive": True}, {"brouillon": True}, {"terminee": True}):
            AnnonceEquipierFactory(course=CourseFactory(**traits))
        AnnonceEquipierFactory(profil=ProfilEquipierFactory(user=UserFactory()))  # non verifie
        self.assertEqual(list(AnnonceEquipier.objects.listables()), [visible])

    def test_exclusions_equipe(self):
        visible = AnnonceEquipeFactory()
        AnnonceEquipeFactory(publique=False)
        AnnonceEquipeFactory(profil=ProfilEquipeFactory(responsable=UserFactory()))
        self.assertEqual(list(AnnonceEquipe.objects.listables()), [visible])

    def test_course_close_reste_listable(self):
        annonce = AnnonceEquipierFactory(course=CourseFactory(close=True))
        self.assertIn(annonce, AnnonceEquipier.objects.listables())

    def test_non_closes_et_de_l_utilisateur(self):
        annonce = AnnonceEquipierFactory()
        AnnonceEquipierFactory(statut="pourvue", profil=annonce.profil)
        self.assertEqual(list(AnnonceEquipier.objects.non_closes()), [annonce])
        self.assertEqual(AnnonceEquipier.objects.de_l_utilisateur(annonce.profil.user).count(), 2)
        self.assertEqual(AnnonceEquipe.objects.de_l_utilisateur(annonce.profil.user).count(), 0)


class CompteursCoursesTests(TestCase):
    def test_compteurs_de_l_accueil(self):
        course = CourseFactory()
        AnnonceEquipierFactory.create_batch(3, course=course)
        AnnonceEquipierFactory(course=course, publique=False)
        AnnonceEquipeFactory(course=course)
        carte = self.client.get("/api/v1/courses").json()[0]
        self.assertEqual((carte["nb_equipiers"], carte["nb_equipes"]), (3, 1))
