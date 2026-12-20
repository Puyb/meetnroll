
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from annonces.models import AnnonceEquipe, AnnonceEquipier
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from mails.models import MailLog


def ans(n):
    jour = timezone.localdate()
    return jour.replace(year=jour.year - n)


class Base(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller", nom="Roller 6h")
        self.ouverte = CategorieFactory(course=self.course, code="OPN", max_equipiers=4)
        self.veteran = CategorieFactory(course=self.course, code="VEX", min_age=40)
        self.femmes = CategorieFactory(course=self.course, code="DUF", sexe="F", max_equipiers=2)
        self.profil = ProfilEquipierFactory(date_naissance=ans(30), sexe="F", patins="en_ligne")
        self.user = self.profil.user
        self.client.force_login(self.user)

    def post(self, chemin, donnees):
        return self.client.post(f"/api/v1{chemin}", donnees, content_type="application/json")

    def put(self, chemin, donnees):
        return self.client.put(f"/api/v1{chemin}", donnees, content_type="application/json")

    def erreurs(self, reponse):
        self.assertEqual(reponse.status_code, 422, reponse.content)
        return {e["loc"][-1]: e for e in reponse.json()["detail"]}


@override_settings(MAILS_SYNCHRONES=True)
class AnnonceEquipierTests(Base):
    def creer(self, **donnees):
        with self.captureOnCommitCallbacks(execute=True):
            return self.post("/courses/roller/annonces-equipiers",
                             {"objectif": "performance", **donnees})

    def test_creation_publique_par_defaut(self):
        reponse = self.creer(categories=[self.ouverte.pk, self.femmes.pk],
                             meilleur_temps="12 tours", participations_course="1_2")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        donnees = reponse.json()
        self.assertTrue(donnees["publique"])
        self.assertEqual([c["code"] for c in donnees["categories"]], ["OPN", "DUF"])
        self.assertEqual(donnees["statut"], "active")
        annonce = AnnonceEquipier.objects.get()
        self.assertIsNotNone(annonce.publiee_le)
        self.assertEqual(MailLog.objects.get().type, "annonce_creee")
        message = mail.outbox[0]
        self.assertIn("Roller 6h", message.subject)
        self.assertIn("publique", message.body)
        self.assertIn(f"/courses/roller/equipiers/{annonce.pk}", message.body)

    def test_annonce_privee_et_email(self):
        reponse = self.creer(publique=False)
        self.assertFalse(reponse.json()["publique"])
        self.assertIn("privée", mail.outbox[0].body)
        self.assertIsNone(AnnonceEquipier.objects.get().publiee_le)

    def test_categorie_non_eligible(self):
        erreurs = self.erreurs(self.creer(categories=[self.veteran.pk]))
        self.assertIn("âge minimum 40 ans", erreurs["categories"]["msg"])
        self.assertFalse(AnnonceEquipier.objects.exists())

    def test_categorie_d_une_autre_course(self):
        self.assertIn("categories", self.erreurs(self.creer(categories=[CategorieFactory().pk])))

    def test_deuxieme_annonce_409_avec_id(self):
        premiere = self.creer().json()
        reponse = self.creer()
        self.assertEqual(reponse.status_code, 409)
        self.assertEqual(reponse.json()["code"], "annonce_existante")
        self.assertEqual(reponse.json()["id"], premiere["id"])

    def test_profil_requis(self):
        self.client.force_login(UserFactory(verifie=True))
        reponse = self.creer()
        self.assertEqual((reponse.status_code, reponse.json()["code"]), (409, "profil_requis"))

    def test_inscriptions_closes(self):
        CourseFactory(uid="close", close=True)
        reponse = self.post("/courses/close/annonces-equipiers", {"objectif": "fun"})
        erreurs = self.erreurs(reponse)
        self.assertEqual(erreurs["__all__"]["type"], "inscriptions_closes")

    def test_course_non_visible(self):
        CourseFactory(uid="brouillon", publiee=False)
        self.assertEqual(self.post("/courses/brouillon/annonces-equipiers",
                                   {"objectif": "fun"}).status_code, 404)

    def test_objectif_invalide(self):
        self.assertIn("objectif", self.erreurs(self.creer(objectif="gagner")))

    def test_modification(self):
        annonce = AnnonceEquipierFactory(profil=self.profil, course=self.course)
        reponse = self.put(f"/annonces-equipiers/{annonce.pk}", {
            "objectif": "classement", "categories": [self.femmes.pk], "publique": False})
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertEqual(reponse.json()["objectif"], "classement")
        self.assertFalse(reponse.json()["publique"])
        self.assertIn("categories", self.erreurs(self.put(
            f"/annonces-equipiers/{annonce.pk}", {"objectif": "fun",
                                                 "categories": [self.veteran.pk]})))
        lecture = self.client.get(f"/api/v1/moi/annonces-equipiers/{annonce.pk}")
        self.assertEqual(lecture.json()["categories"][0]["code"], "DUF")

    def test_modification_refusee(self):
        for statut in ("pourvue", "expiree", "suspendue"):
            annonce = AnnonceEquipierFactory(profil=self.profil, statut=statut)
            reponse = self.put(f"/annonces-equipiers/{annonce.pk}", {"objectif": "fun"})
            self.assertEqual(reponse.status_code, 409, statut)
        autre = AnnonceEquipierFactory()
        self.assertEqual(self.put(f"/annonces-equipiers/{autre.pk}",
                                  {"objectif": "fun"}).status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/moi/annonces-equipiers/{autre.pk}")
                         .status_code, 404)


@override_settings(MAILS_SYNCHRONES=True)
class AnnonceEquipeTests(Base):
    def setUp(self):
        super().setUp()
        self.equipe = ProfilEquipeFactory(responsable=self.user, nom="Les Rapides")

    def creer(self, **donnees):
        with self.captureOnCommitCallbacks(execute=True):
            return self.post("/courses/roller/annonces-equipes", {
                "objectif": "fun", "places": 2, "profil_equipe_id": self.equipe.pk, **donnees})

    def test_creation_toutes_categories_selectionnables(self):
        reponse = self.creer(categories=[self.veteran.pk, self.femmes.pk],
                             sexe_recherche="F")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertEqual(reponse.json()["profil"]["nom"], "Les Rapides")
        self.assertEqual(reponse.json()["sexe_recherche"], "F")
        self.assertIn("Les Rapides", mail.outbox[0].body)

    def test_profil_d_un_autre_membre(self):
        reponse = self.creer(profil_equipe_id=ProfilEquipeFactory().pk)
        self.assertEqual(reponse.status_code, 404)
        self.assertFalse(AnnonceEquipe.objects.exists())

    def test_places(self):
        self.assertIn("places", self.erreurs(self.creer(categories=[self.femmes.pk], places=3)))
        self.assertIn("places", self.erreurs(self.creer(places=0)))
        self.assertIn("places", self.erreurs(self.creer(places=None)))
        self.assertEqual(self.creer(categories=[self.femmes.pk], places=2).status_code, 201)

    def test_modification_des_places(self):
        annonce = AnnonceEquipeFactory(profil=self.equipe, course=self.course, places=1)
        reponse = self.put(f"/annonces-equipes/{annonce.pk}",
                           {"objectif": "fun", "places": 3, "categories": [self.ouverte.pk]})
        self.assertEqual(reponse.json()["places"], 3)
        reponse = self.put(f"/annonces-equipes/{annonce.pk}",
                           {"objectif": "fun", "places": 5, "categories": [self.ouverte.pk]})
        self.assertIn("places", self.erreurs(reponse))

    def test_deuxieme_annonce_meme_equipe(self):
        self.creer()
        self.assertEqual(self.creer().status_code, 409)


class PreremplissageTests(Base):
    def setUp(self):
        super().setUp()
        self.ancienne = CourseFactory(uid="roller-2026", terminee=True)
        anc_ouverte = CategorieFactory(course=self.ancienne, code="OPN")
        anc_disparue = CategorieFactory(course=self.ancienne, code="XXX")
        anc_femmes = CategorieFactory(course=self.ancienne, code="DUF")
        self.course.dupliquee_de = self.ancienne
        self.course.save()
        self.origine = AnnonceEquipierFactory(
            profil=self.profil, course=self.ancienne, statut="expiree", objectif="classement",
            meilleur_temps="10 tours", message="Motivée")
        self.origine.categories.set([anc_ouverte, anc_disparue, anc_femmes])

    def get(self):
        return self.client.get("/api/v1/courses/roller/annonces-equipiers/preremplissage").json()

    def test_reprise_depuis_la_course_d_origine(self):
        donnees = self.get()
        self.assertEqual(donnees["objectif"], "classement")
        self.assertEqual(donnees["meilleur_temps"], "10 tours")
        self.assertEqual(donnees["categories"], [self.ouverte.pk, self.femmes.pk])

    def test_categorie_devenue_non_eligible(self):
        self.profil.sexe = "H"
        self.profil.save()
        self.assertEqual(self.get()["categories"], [self.ouverte.pk])

    def test_sans_annonce_d_origine_objectif_de_la_derniere(self):
        self.origine.delete()
        AnnonceEquipierFactory(profil=self.profil, objectif="fun")
        self.assertEqual(self.get(), {"categories": [], "objectif": "fun",
                                      "composition_h": None, "composition_f": None,
                                      "participations_course": None, "meilleur_temps": None,
                                      "message": None, "places": None,
                                      "sexe_recherche": None})

    def test_rien(self):
        self.origine.delete()
        self.assertEqual(self.get()["objectif"], None)

    def test_equipe(self):
        equipe = ProfilEquipeFactory(responsable=self.user)
        origine = AnnonceEquipeFactory(profil=equipe, course=self.ancienne, places=3,
                                       sexe_recherche="H", statut="expiree")
        origine.categories.set(self.ancienne.categories.filter(code="XXX"))
        donnees = self.client.get("/api/v1/courses/roller/annonces-equipes/preremplissage",
                                  {"profil": equipe.pk}).json()
        self.assertEqual((donnees["places"], donnees["sexe_recherche"]), (3, "H"))
        self.assertEqual(donnees["categories"], [])
        autre = ProfilEquipeFactory()
        self.assertEqual(self.client.get(
            "/api/v1/courses/roller/annonces-equipes/preremplissage",
            {"profil": autre.pk}).status_code, 404)

    def test_sans_profil(self):
        self.client.force_login(UserFactory(verifie=True))
        self.assertEqual(self.get()["categories"], [])
