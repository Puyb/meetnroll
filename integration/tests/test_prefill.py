import json
from unittest import mock

from django.core import signing
from django.test import TestCase, override_settings

from annonces.factories import ProfilEquipeFactory
from annonces.models import AnnonceEquipe
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from integration.signature import signer
from integration.tests.test_socle import ACTIVE

URL = "/api/v1/integration/prefill/equipe"


def jeton(**extra):
    return signer("prefill-equipe", {
        "course": "6hdeparis/2027", "equipe": 17, "nom": "Les Rapides", "categorie": "MIX",
        "nombre": 3, "composition_h": 2, "composition_f": 1, "places": 3,
        "email": "gerant@example.com", "pays": "FR", **extra})


@override_settings(**ACTIVE)
class PrefillTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="6h-paris", enduroller_key="6hdeparis/2027")
        self.mixte = CategorieFactory(course=self.course, code="MIX", max_equipiers=6)

    def post(self, valeur):
        return self.client.post(URL, json.dumps({"jeton": valeur}),
                                content_type="application/json")

    def test_valeurs(self):
        reponse = self.post(jeton())
        self.assertEqual(reponse.status_code, 200, reponse.content)
        donnees = reponse.json()
        self.assertEqual(donnees["course"]["uid"], "6h-paris")
        self.assertEqual((donnees["nom"], donnees["categorie"], donnees["places"]),
                         ("Les Rapides", self.mixte.pk, 3))
        self.assertEqual((donnees["composition_h"], donnees["composition_f"]), (2, 1))
        self.assertEqual(donnees["email"], "gerant@example.com")
        self.assertEqual(donnees["profils_existants"], [])

    def test_profil_existant_de_meme_nom(self):
        user = UserFactory(verifie=True)
        profil = ProfilEquipeFactory(responsable=user, nom="les rapides")
        self.client.force_login(user)
        self.assertEqual(self.post(jeton()).json()["profils_existants"], [profil.pk])

    def test_erreurs(self):
        self.assertEqual(self.post("faux").json()["erreur"], "jeton_invalide")
        valeur = jeton()
        with mock.patch("django.core.signing.time.time",
                        return_value=signing.time.time() + 31 * 86400):
            self.assertEqual(self.post(valeur).json()["erreur"], "jeton_expire")
        reponse = self.post(jeton(course="inconnue/2027"))
        self.assertEqual((reponse.status_code, reponse.json()["erreur"]),
                         (404, "course_introuvable"))
        with self.settings(INTEGRATION_SECRET=""):
            self.assertEqual(self.post(jeton()).status_code, 404)

    def test_annonce_garde_le_numero_d_equipe(self):
        user = UserFactory(verifie=True)
        profil = ProfilEquipeFactory(responsable=user)
        self.client.force_login(user)
        corps = {"objectif": "fun", "places": 3, "profil_equipe_id": profil.pk,
                 "categories": [self.mixte.pk], "composition_h": 2, "composition_f": 1,
                 "jeton_enduroller": jeton()}
        reponse = self.client.post("/api/v1/courses/6h-paris/annonces-equipes", corps,
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        annonce = AnnonceEquipe.objects.get()
        self.assertEqual((annonce.enduroller_equipe, annonce.enduroller_nombre_au_lien,
                          annonce.enduroller_places_au_lien), ("17", 3, 3))

    def test_jeton_d_une_autre_course_ignore(self):
        autre = CourseFactory(uid="autre", enduroller_key="autre/2027")
        categorie = CategorieFactory(course=autre)
        user = UserFactory(verifie=True)
        profil = ProfilEquipeFactory(responsable=user)
        self.client.force_login(user)
        corps = {"objectif": "fun", "places": 1, "profil_equipe_id": profil.pk,
                 "categories": [categorie.pk], "jeton_enduroller": jeton()}
        self.client.post("/api/v1/courses/autre/annonces-equipes", corps,
                         content_type="application/json")
        self.assertEqual(AnnonceEquipe.objects.get().enduroller_equipe, "")
