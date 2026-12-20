import json

from django.test import TestCase

from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from matchmaking.models import Suggestion
from matchmaking.services import recalculer_course


class ApiSuggestionsTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.categorie = CategorieFactory(course=self.course, sexe="", min_age=None,
                                          max_age=None, patins="")
        self.equipe = AnnonceEquipeFactory(course=self.course)
        self.equipier = AnnonceEquipierFactory(course=self.course)
        recalculer_course(self.course)
        self.capitaine = self.equipe.profil.responsable
        self.user = self.equipier.profil.user

    def test_groupes_et_cible_publique(self):
        self.client.force_login(self.capitaine)
        groupes = self.client.get("/api/v1/suggestions").json()
        self.assertEqual(len(groupes), 1)
        self.assertEqual(groupes[0]["annonce"]["libelle"], self.equipe.profil.nom)
        element = groupes[0]["suggestions"][0]
        self.assertEqual(element["cible"]["type"], "equipier")
        self.assertTrue(element["nouvelle"])
        self.assertEqual(element["explication"]["categories_communes"][0]["id"],
                         self.categorie.pk)
        texte = json.dumps(groupes)
        for interdit in ("date_naissance", "age", self.user.email):
            self.assertNotIn(f'"{interdit}"', texte)
        self.assertNotIn(self.user.email, texte)

    def test_filtre_par_annonce(self):
        self.client.force_login(self.user)
        r = self.client.get(f"/api/v1/suggestions?annonce=equipier:{self.equipier.pk}")
        self.assertEqual(r.json()[0]["suggestions"][0]["cible"]["type"], "equipe")
        r = self.client.get(f"/api/v1/suggestions?annonce=equipe:{self.equipe.pk}")
        self.assertEqual(r.status_code, 404)

    def test_vues_et_badge(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/api/v1/suggestions/nouvelles").json()["total"], 1)
        ident = Suggestion.objects.get().pk
        self.client.post("/api/v1/suggestions/vues", {"ids": [ident]},
                         content_type="application/json")
        self.assertEqual(self.client.get("/api/v1/suggestions/nouvelles").json()["total"], 0)
        # Toujours nouvelle pour l'autre camp
        self.client.force_login(self.capitaine)
        self.assertEqual(self.client.get("/api/v1/suggestions/nouvelles").json()["total"], 1)

    def test_ecarter_et_annuler(self):
        ident = Suggestion.objects.get().pk
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(f"/api/v1/suggestions/{ident}/ecarter").status_code,
                         204)
        suggestion = Suggestion.objects.get()
        self.assertTrue(suggestion.ecartee_par_equipier)
        self.assertFalse(suggestion.ecartee_par_equipe)
        self.assertEqual(self.client.get("/api/v1/suggestions").json()[0]["suggestions"], [])
        self.client.delete(f"/api/v1/suggestions/{ident}/ecarter")
        self.assertFalse(Suggestion.objects.get().ecartee_par_equipier)

    def test_autre_membre_404(self):
        ident = Suggestion.objects.get().pk
        self.client.force_login(UserFactory(verifie=True))
        self.assertEqual(self.client.post(f"/api/v1/suggestions/{ident}/ecarter").status_code,
                         404)

    def test_anonyme_401(self):
        self.assertEqual(self.client.get("/api/v1/suggestions").status_code, 401)
