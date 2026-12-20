from django.test import TestCase

from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory, ProfilEquipeFactory
from annonces.models import AnnonceEquipe, AnnonceEquipier
from courses.factories import CourseFactory

STATUTS = ["active", "desactivee", "pourvue", "expiree", "suspendue"]

# action -> (statuts autorises, statut final) ; « matrice » de l'ecran (fiche 2.7)
MATRICE = {
    "publier": (["active"], "active"),
    "rendre-privee": (["active"], "active"),
    "desactiver": (["active"], "desactivee"),
    "reactiver": (["desactivee"], "active"),
    "pourvue": (["active", "desactivee"], "pourvue"),
    "rouvrir": (["pourvue"], "active"),
}


class MatriceTests(TestCase):
    def test_statut_par_action(self):
        for prefixe, fabrique in (("annonces-equipiers", AnnonceEquipierFactory),
                                  ("annonces-equipes", AnnonceEquipeFactory)):
            for action, (autorises, final) in MATRICE.items():
                for statut in STATUTS:
                    annonce = fabrique(statut=statut)
                    self.client.force_login(annonce.auteur)
                    corps = {"places": 2} if action == "rouvrir" and "equipes" in prefixe else {}
                    reponse = self.client.post(f"/api/v1/{prefixe}/{annonce.pk}/{action}",
                                               corps, content_type="application/json")
                    with self.subTest(prefixe=prefixe, action=action, statut=statut):
                        if statut in autorises:
                            self.assertEqual(reponse.status_code, 200, reponse.content)
                            self.assertEqual(reponse.json()["statut"], final)
                        else:
                            self.assertEqual(reponse.status_code, 409, reponse.content)
                    annonce.delete()

    def test_publier_et_rendre_privee(self):
        annonce = AnnonceEquipierFactory(publique=False)
        self.client.force_login(annonce.auteur)
        reponse = self.client.post(f"/api/v1/annonces-equipiers/{annonce.pk}/publier")
        self.assertTrue(reponse.json()["publique"])
        reponse = self.client.post(f"/api/v1/annonces-equipiers/{annonce.pk}/rendre-privee")
        self.assertFalse(reponse.json()["publique"])


class RegleTests(TestCase):
    def test_reactiver_refusee_apres_fermeture(self):
        annonce = AnnonceEquipierFactory(statut="desactivee", course=CourseFactory(close=True))
        self.client.force_login(annonce.auteur)
        reponse = self.client.post(f"/api/v1/annonces-equipiers/{annonce.pk}/reactiver")
        self.assertEqual(reponse.status_code, 422)
        self.assertEqual(reponse.json()["detail"][0]["type"], "inscriptions_closes")

    def test_rouvrir_equipe_avec_places(self):
        annonce = AnnonceEquipeFactory(statut="pourvue", places=0)
        self.client.force_login(annonce.auteur)
        reponse = self.client.post(f"/api/v1/annonces-equipes/{annonce.pk}/rouvrir",
                                   {"places": 0}, content_type="application/json")
        self.assertEqual(reponse.status_code, 422)
        reponse = self.client.post(f"/api/v1/annonces-equipes/{annonce.pk}/rouvrir",
                                   {"places": 3}, content_type="application/json")
        self.assertEqual((reponse.json()["statut"], reponse.json()["places"]), ("active", 3))

    def test_rouvrir_avec_annonce_existante(self):
        annonce = AnnonceEquipierFactory(statut="pourvue")
        AnnonceEquipierFactory(profil=annonce.profil, course=annonce.course)
        self.client.force_login(annonce.auteur)
        reponse = self.client.post(f"/api/v1/annonces-equipiers/{annonce.pk}/rouvrir")
        self.assertEqual((reponse.status_code, reponse.json()["code"]),
                         (409, "annonce_existante"))

    def test_droits(self):
        annonce = AnnonceEquipierFactory()
        autre = AnnonceEquipierFactory()
        self.client.force_login(annonce.auteur)
        self.assertEqual(self.client.post(f"/api/v1/annonces-equipiers/{autre.pk}/desactiver")
                         .status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/annonces-equipiers/{autre.pk}")
                         .status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/annonces-equipiers/{annonce.pk}")
                         .status_code, 204)
        self.assertFalse(AnnonceEquipier.objects.filter(pk=annonce.pk).exists())

    def test_suppression_equipe(self):
        annonce = AnnonceEquipeFactory(statut="suspendue")
        self.client.force_login(annonce.auteur)
        self.assertEqual(self.client.delete(f"/api/v1/annonces-equipes/{annonce.pk}")
                         .status_code, 204)
        self.assertFalse(AnnonceEquipe.objects.exists())


class ListeTests(TestCase):
    def test_groupees_par_course(self):
        proche = CourseFactory(uid="proche", date_course=CourseFactory().date_course)
        lointaine = CourseFactory(uid="lointaine", date_course=proche.date_course.replace(
            year=proche.date_course.year + 1))
        passee = CourseFactory(uid="passee", terminee=True)
        a = AnnonceEquipierFactory(course=lointaine)
        user = a.auteur
        AnnonceEquipierFactory(course=proche, profil=a.profil)
        AnnonceEquipierFactory(course=passee, profil=a.profil, statut="expiree")
        equipe = ProfilEquipeFactory(responsable=user)
        AnnonceEquipeFactory(course=proche, profil=equipe)
        AnnonceEquipierFactory()  # d'un autre membre
        self.client.force_login(user)
        donnees = self.client.get("/api/v1/moi/annonces").json()
        self.assertEqual([g["course"]["uid"] for g in donnees], ["proche", "lointaine", "passee"])
        self.assertEqual((len(donnees[0]["equipiers"]), len(donnees[0]["equipes"])), (1, 1))
        self.assertEqual(donnees[2]["equipiers"][0]["statut"], "expiree")
        self.assertFalse(donnees[2]["course"]["visible"])
