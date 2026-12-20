import datetime

from django.test import TestCase

from annonces.factories import AnnonceEquipierFactory, ProfilEquipierFactory
from courses.factories import CategorieFactory, CourseFactory
from matchmaking.groupes import groupes_compatibles, groupes_par_categorie


def equipier(course, langues, sexe="F", publique=True, visees=()):
    annonce = AnnonceEquipierFactory(course=course, publique=publique,
                                     profil=ProfilEquipierFactory(langues=langues, sexe=sexe))
    annonce.categories.set(visees)
    return annonce


class GroupesTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.mixte = CategorieFactory(course=self.course, nom="Prestige mixte", sexe="X",
                                      min_equipiers=2, max_equipiers=10)
        self.femmes = CategorieFactory(course=self.course, nom="Prestige femmes", sexe="F",
                                       min_equipiers=2, max_equipiers=10)

    def compteur(self, categorie):
        return next(c for c in groupes_par_categorie(self.course)
                    if c.categorie_id == categorie.pk)

    def test_g1_g2_publiques_seulement(self):
        for langues in (["fr"], ["fr"], ["en"]):
            equipier(self.course, langues, visees=[self.mixte])
        equipier(self.course, ["fr"], publique=False, visees=[self.mixte])
        c = self.compteur(self.mixte)
        self.assertEqual((c.nb_equipiers, c.langue_principale, c.nb_langue_principale),
                         (3, "fr", 2))

    def test_g3_g4_eligibilite(self):
        equipier(self.course, ["fr"])  # sans preference, femme : deux categories
        self.assertEqual(self.compteur(self.mixte).nb_equipiers, 1)
        self.assertEqual(self.compteur(self.femmes).nb_equipiers, 1)
        equipier(self.course, ["fr"], sexe="H", visees=[self.femmes])  # pas eligible
        self.assertEqual(self.compteur(self.femmes).nb_equipiers, 1)

    def test_g5_groupes_compatibles(self):
        self.mixte.min_equipiers = 4
        self.mixte.save()
        for langues in (["fr", "en"], ["fr", "en"], ["fr", "en"], ["de", "en"]):
            equipier(self.course, langues, visees=[self.mixte])
        groupes = [(g.categorie_id, g.langue, len(g.annonces_equipier_ids))
                   for g in groupes_compatibles(self.course)]
        self.assertIn((self.mixte.pk, "en", 4), groupes)
        self.assertNotIn((self.mixte.pk, "fr", 3), groupes)

    def test_g6_course_fermee(self):
        equipier(self.course, ["fr"])
        self.course.date_fermeture_inscriptions = datetime.date(2000, 1, 1)
        self.course.save()
        self.assertEqual(groupes_par_categorie(self.course), [])

    def test_egalite_ordre_de_la_liste(self):
        equipier(self.course, ["de"], visees=[self.mixte])
        equipier(self.course, ["en"], visees=[self.mixte])
        self.assertEqual(self.compteur(self.mixte).langue_principale, "en")

    def test_api_agregats_et_seuil(self):
        a = equipier(self.course, ["fr"], visees=[self.mixte])
        equipier(self.course, ["fr"], visees=[self.mixte])
        reponse = self.client.get("/api/v1/courses/roller/groupes").json()
        self.assertEqual(reponse, [{
            "categorie": {"id": self.mixte.pk, "code": self.mixte.code,
                          "nom": "Prestige mixte", "epreuve": self.mixte.epreuve},
            "nb_equipiers": 2, "langue_principale": "fr", "nb_langue_principale": 2}])
        self.assertNotIn(a.profil.pseudo, str(reponse))
        self.assertEqual(self.client.get("/api/v1/courses/inconnue/groupes").status_code, 404)
