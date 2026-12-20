from django.test import TestCase, override_settings
from django.utils import timezone

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory


def ans(n):
    jour = timezone.localdate()
    return jour.replace(year=jour.year - n)


class FichesApiTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.veteran = CategorieFactory(course=self.course, min_age=40, code="VEX")
        self.ouverte = CategorieFactory(course=self.course, code="OPN")
        self.annonce = AnnonceEquipierFactory(
            course=self.course, profil=ProfilEquipierFactory(date_naissance=ans(30), club="RC"))

    def get(self, chemin):
        return self.client.get(f"/api/v1{chemin}")

    def test_fiche_equipier_anonyme(self):
        reponse = self.get(f"/annonces-equipiers/{self.annonce.pk}")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual([c["code"] for c in donnees["categories_possibles"]], ["OPN"])
        self.assertEqual(donnees["profil"]["sexe"], "F")
        self.assertEqual(donnees["profil"]["club"], "RC")
        self.assertFalse(donnees["est_auteur"])
        self.assertNotIn("date_naissance", donnees["profil"])

    def test_fiche_equipe(self):
        equipe = AnnonceEquipeFactory(course=self.course, profil=ProfilEquipeFactory(
            nom="Les Rapides", ville="Tours"))
        donnees = self.get(f"/annonces-equipes/{equipe.pk}").json()
        self.assertEqual(donnees["profil"]["ville"], "Tours")
        self.assertNotIn("responsable", donnees["profil"])

    def test_annonce_privee(self):
        privee = AnnonceEquipierFactory(course=self.course, publique=False)
        self.assertEqual(self.get(f"/annonces-equipiers/{privee.pk}").status_code, 404)
        self.client.force_login(UserFactory(verifie=True))
        self.assertEqual(self.get(f"/annonces-equipiers/{privee.pk}").status_code, 404)
        self.client.force_login(privee.profil.user)
        donnees = self.get(f"/annonces-equipiers/{privee.pk}").json()
        self.assertTrue(donnees["est_auteur"])
        self.assertFalse(donnees["listee"])
        from messagerie.factories import ConversationFactory
        conversation = ConversationFactory(course=self.course, profil_equipier=privee.profil,
                                           annonce_equipier=privee)
        self.client.force_login(conversation.profil_equipe.responsable)
        self.assertEqual(self.get(f"/annonces-equipiers/{privee.pk}").status_code, 200)

    def test_inconnue(self):
        self.assertEqual(self.get("/annonces-equipiers/999999").status_code, 404)
        self.assertEqual(self.get("/annonces-equipes/999999").status_code, 404)


@override_settings(SITE_URL="https://meet.example")
class FichesMetaTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller", nom="Roller 6h")

    def test_fiche_equipe_indexable(self):
        annonce = AnnonceEquipeFactory(course=self.course, places=3, message="Venez rouler !",
                                       profil=ProfilEquipeFactory(nom="Les Rapides"))
        reponse = self.client.get(f"/courses/roller/equipes/{annonce.pk}")
        contenu = reponse.content.decode()
        self.assertIn('<meta property="og:title" content="Les Rapides cherche 3 équipiers · '
                      'Roller 6h">', contenu)
        self.assertIn('content="Venez rouler !"', contenu)
        self.assertNotIn("noindex", contenu)
        self.assertNotIn("X-Robots-Tag", reponse.headers)

    def test_fiche_equipier_noindex(self):
        annonce = AnnonceEquipierFactory(course=self.course, objectif="fun")
        annonce.categories.set([CategorieFactory(course=self.course, nom="Duo femme")])
        reponse = self.client.get(f"/courses/roller/equipiers/{annonce.pk}")
        contenu = reponse.content.decode()
        self.assertIn("Un équipier cherche une équipe · Roller 6h", contenu)
        self.assertIn("Duo femme · Le fun sans recherche de résultat", contenu)
        self.assertIn('<meta name="robots" content="noindex">', contenu)
        self.assertEqual(reponse.headers["X-Robots-Tag"], "noindex")
        self.assertNotIn(annonce.profil.pseudo, contenu)

    def test_annonce_non_visible_balises_de_la_course(self):
        privee = AnnonceEquipeFactory(course=self.course, publique=False,
                                      profil=ProfilEquipeFactory(nom="Secrète"))
        contenu = self.client.get(f"/courses/roller/equipes/{privee.pk}").content.decode()
        self.assertNotIn("Secrète", contenu)
        self.assertIn("Roller 6h — Meet and Roll", contenu)
        reponse = self.client.get("/courses/roller/equipiers/999999")
        self.assertEqual(reponse.headers["X-Robots-Tag"], "noindex")
