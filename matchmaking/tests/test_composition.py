from dataclasses import replace

from django.test import SimpleTestCase, TestCase

from annonces.factories import ProfilEquipeFactory
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from matchmaking.composition import composition_compatible
from matchmaking.moteur import raison_incompatibilite, score
from matchmaking.tests.test_moteur import CTX, EQUIPE, EQUIPIER


class CompositionTests(SimpleTestCase):
    def test_table(self):
        cas = [
            # regle, max, h, f, places, candidat -> attendu
            ("", None, None, None, 1, "H", True),
            ("H", 5, 3, 0, 1, "F", False),
            ("H", 5, 3, 0, 1, "H", True),
            ("F", 5, 0, 2, 2, "F", True),
            ("X", 4, 3, 0, 1, "H", False),   # dernier place : il faut une femme
            ("X", 4, 3, 0, 1, "F", True),
            ("X", 5, 3, 0, 2, "H", True),    # une place reste pour une femme
            ("HX", 5, 0, 3, 1, "F", False),  # que des femmes
            ("FX", 5, 3, 0, 1, "H", False),  # que des hommes
            ("FX", 5, 3, 0, 2, "H", True),
            ("", 5, 3, 2, 1, "H", False),    # depasse le maximum
            ("X", 4, None, 1, 1, "H", True),  # un seul None remplace par 0
        ]
        for regle, maximum, h, f, places, candidat, attendu in cas:
            self.assertEqual(composition_compatible(regle, maximum, h, f, places, candidat),
                             attendu, (regle, maximum, h, f, places, candidat))


class MoteurTests(SimpleTestCase):
    def test_branchement(self):
        ctx = replace(CTX, regles_categories={2: {"sexe": "H", "max_equipiers": 5}})
        e = replace(EQUIPE, composition_h=3, composition_f=0, places=1)
        self.assertEqual(raison_incompatibilite(e, EQUIPIER, ctx), "composition")  # F
        ctx = replace(CTX, regles_categories={1: {"sexe": "H"}, 2: {"sexe": "X"}})
        e = replace(EQUIPE, composition_h=2, composition_f=0, places=1)
        self.assertIsNone(raison_incompatibilite(e, EQUIPIER, ctx))
        self.assertEqual(score(e, EQUIPIER, ctx).details["categories_communes"], [2])


class FormulaireTests(TestCase):
    def test_validation_places_avec_composition(self):
        course = CourseFactory(uid="roller")
        categorie = CategorieFactory(course=course, max_equipiers=5)
        user = UserFactory(verifie=True)
        equipe = ProfilEquipeFactory(responsable=user)
        self.client.force_login(user)
        corps = {"objectif": "fun", "places": 3, "profil_equipe_id": equipe.pk,
                 "categories": [categorie.pk], "composition_h": 2, "composition_f": 1}
        reponse = self.client.post("/api/v1/courses/roller/annonces-equipes", corps,
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 422)
        self.assertIn("au plus 2 places", reponse.json()["detail"][0]["msg"])
        corps["places"] = 2
        reponse = self.client.post("/api/v1/courses/roller/annonces-equipes", corps,
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertEqual(reponse.json()["composition_h"], 2)
