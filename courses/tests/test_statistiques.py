import json

from django.test import TestCase

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipierFactory,
)
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from messagerie import services
from messagerie.models import Sens


class StatistiquesTests(TestCase):
    def setUp(self):
        self.proprio = UserFactory(verifie=True)
        self.course = CourseFactory(uid="roller", proprietaire=self.proprio)
        self.mixte = CategorieFactory(course=self.course, nom="Mixte", sexe="X", epreuve="24h")
        self.femmes = CategorieFactory(course=self.course, nom="Femmes", sexe="F",
                                       epreuve="24h")
        # Equipiere sans preference : compte dans les deux categories
        self.zoe = AnnonceEquipierFactory(course=self.course,
                                          profil=ProfilEquipierFactory(sexe="F"))
        prive = AnnonceEquipierFactory(course=self.course, publique=False,
                                       profil=ProfilEquipierFactory(sexe="H"))
        prive.categories.set([self.mixte])
        self.equipe = AnnonceEquipeFactory(course=self.course, places=3, en_formation=True)
        self.equipe.categories.set([self.mixte])
        conversation = services.ouvrir_conversation(
            self.zoe.profil.user, course=self.course, profil_equipe=self.equipe.profil,
            profil_equipier=self.zoe.profil, sens=Sens.EQUIPIER_VERS_EQUIPE, corps="Bonjour")
        services.envoyer_message(self.equipe.profil.responsable, conversation, "Salut")

    def test_agregats(self):
        self.client.force_login(self.proprio)
        donnees = self.client.get("/api/v1/courses/roller/statistiques").json()
        self.assertEqual(donnees["annonces_equipiers"], {"publiques": 1, "privees": 1})
        self.assertEqual((donnees["annonces_equipes"], donnees["places_offertes"],
                          donnees["equipes_en_formation"]), (1, 3, 1))
        self.assertEqual((donnees["conversations_ouvertes"],
                          donnees["conversations_avec_reponse"]), (1, 1))
        par_nom = {c["nom"]: c for c in donnees["categories"]}
        self.assertEqual(par_nom["Mixte"]["equipiers"], 2)
        self.assertEqual(par_nom["Femmes"]["equipiers"], 1)
        self.assertEqual((par_nom["Mixte"]["equipes"], par_nom["Mixte"]["places"]), (1, 3))
        self.assertEqual(donnees["statuts_equipiers"]["active"], 2)
        self.assertEqual(sum(s["annonces_equipiers"] for s in donnees["evolution"]), 2)

    def test_aucun_identifiant(self):
        self.client.force_login(self.proprio)
        texte = json.dumps(self.client.get("/api/v1/courses/roller/statistiques").json())
        for interdit in ('"id"', "profil", "user", self.zoe.profil.pseudo):
            self.assertNotIn(interdit, texte)

    def test_csv(self):
        self.client.force_login(self.proprio)
        reponse = self.client.get("/api/v1/courses/roller/statistiques.csv")
        self.assertEqual(reponse["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("places_offertes;3", reponse.content.decode())
        self.assertIn("24h;Mixte;2;1;3", reponse.content.decode())

    def test_acces(self):
        self.client.force_login(UserFactory(verifie=True))
        self.assertEqual(self.client.get("/api/v1/courses/roller/statistiques").status_code,
                         403)
        self.client.force_login(UserFactory(is_superuser=True, verifie=True))
        self.assertEqual(self.client.get("/api/v1/courses/roller/statistiques").status_code,
                         200)
        self.client.logout()
        self.assertEqual(self.client.get("/api/v1/courses/roller/statistiques").status_code,
                         401)
