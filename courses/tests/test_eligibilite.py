import datetime

from django.test import TestCase

from annonces.factories import ProfilEquipierFactory
from comptes.factories import UserFactory
from courses.eligibilite import (
    Raison,
    categories_avec_eligibilite,
    categories_possibles,
    date_reference,
    eligibilite,
)
from courses.factories import CategorieFactory, CourseFactory
from courses.models import Categorie, Course

REF = datetime.date(2027, 6, 12)


def categorie(**regles):
    valeurs = {"min_equipiers": 1, "max_equipiers": 10, "sexe": "", "patins": "indifferent",
               "min_age": None, "max_age": None}
    valeurs.update(regles)
    return Categorie(**valeurs)


def ne_il_y_a(ans, jours=0):
    return REF.replace(year=REF.year - ans) - datetime.timedelta(days=jours)


def calcul(cat, *, naissance=None, sexe="F", patins="en_ligne"):
    return eligibilite(cat, date_naissance=naissance or ne_il_y_a(30), sexe=sexe, patins=patins,
                       date_reference=REF)


class EligibiliteTests(TestCase):
    def test_aucune_requete_sql(self):
        with self.assertNumQueries(0):
            calcul(categorie(min_age=40, sexe="H", patins="quad"))

    def test_sans_contrainte(self):
        self.assertEqual(calcul(categorie()).raisons, ())
        self.assertTrue(calcul(categorie()).eligible)

    def test_age_minimum_borne_incluse(self):
        cat = categorie(min_age=40)
        self.assertTrue(calcul(cat, naissance=ne_il_y_a(40)).eligible)  # anniversaire ce jour
        resultat = calcul(cat, naissance=ne_il_y_a(40, jours=-1))  # 40 ans demain
        self.assertEqual(resultat.raisons, (Raison("age_min", 40),))

    def test_age_maximum_borne_incluse(self):
        cat = categorie(max_age=17)
        self.assertTrue(calcul(cat, naissance=ne_il_y_a(18, jours=-1)).eligible)  # 17 ans
        self.assertEqual(calcul(cat, naissance=ne_il_y_a(18)).raisons, (Raison("age_max", 17),))

    def test_sexe(self):
        self.assertEqual(calcul(categorie(sexe="H"), sexe="F").raisons, (Raison("sexe", "H"),))
        self.assertTrue(calcul(categorie(sexe="F"), sexe="F").eligible)
        for regle in ("HX", "FX", "X", ""):
            for sexe in ("H", "F"):
                self.assertTrue(calcul(categorie(sexe=regle), sexe=sexe).eligible, (regle, sexe))

    def test_patins(self):
        self.assertEqual(calcul(categorie(patins="quad"), patins="en_ligne").raisons,
                         (Raison("patins", "quad"),))
        self.assertTrue(calcul(categorie(patins="quad"), patins="les_deux").eligible)
        self.assertTrue(calcul(categorie(patins="en_ligne"), patins="les_deux").eligible)
        self.assertFalse(calcul(categorie(patins="en_ligne"), patins="quad").eligible)
        for patins in ("quad", "en_ligne", "les_deux"):
            self.assertTrue(calcul(categorie(patins="indifferent"), patins=patins).eligible)

    def test_raisons_cumulees(self):
        resultat = calcul(categorie(min_age=40, sexe="H", patins="quad"), sexe="F",
                          patins="en_ligne")
        self.assertEqual([r.code for r in resultat.raisons], ["age_min", "sexe", "patins"])

    def test_date_reference(self):
        course = CourseFactory.build(date_course=REF)
        self.assertEqual(date_reference(course), REF)
        course.date_age = datetime.date(2027, 1, 1)
        self.assertEqual(date_reference(course), datetime.date(2027, 1, 1))


class ListesTests(TestCase):
    def test_course_sans_categorie(self):
        self.assertEqual(categories_avec_eligibilite(
            CourseFactory(), date_naissance=ne_il_y_a(30), sexe="F", patins="quad"), [])

    def test_categories_possibles_a_la_date_age(self):
        course = CourseFactory(date_course=REF + datetime.timedelta(days=30),
                               date_fermeture_inscriptions=REF, date_age=REF)
        veteran = CategorieFactory(course=course, min_age=40, ordre=0)
        CategorieFactory(course=course, sexe="H", ordre=1)
        ouverte = CategorieFactory(course=course, ordre=2)
        profil = ProfilEquipierFactory(date_naissance=ne_il_y_a(40), sexe="F")
        self.assertEqual(categories_possibles(profil, course), [veteran, ouverte])
        course.date_age = REF - datetime.timedelta(days=1)  # 39 ans a cette date
        self.assertEqual(categories_possibles(profil, course), [ouverte])


class ApiTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        CategorieFactory(course=self.course, code="VEX", min_age=40, ordre=0, epreuve="6h")
        CategorieFactory(course=self.course, code="QDX", patins="quad", ordre=1)

    def test_anonyme(self):
        naissance = (self.course.date_course.replace(year=self.course.date_course.year - 30))
        reponse = self.client.post("/api/v1/courses/roller/eligibilite", {
            "date_naissance": str(naissance), "sexe": "F", "patins": "quad",
        }, content_type="application/json")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual([c["code"] for c in donnees], ["VEX", "QDX"])
        self.assertEqual(donnees[0]["raisons"], [{"code": "age_min", "valeur": 40}])
        self.assertTrue(donnees[1]["eligible"])
        self.assertEqual(set(donnees[0]), {"categorie_id", "code", "nom", "epreuve", "eligible",
                                           "raisons"})

    def test_course_non_visible(self):
        Course.objects.filter(pk=self.course.pk).update(publiee=False)
        reponse = self.client.post("/api/v1/courses/roller/eligibilite", {
            "date_naissance": "1990-01-01", "sexe": "F", "patins": "quad",
        }, content_type="application/json")
        self.assertEqual(reponse.status_code, 404)

    def test_moi(self):
        self.client.force_login(UserFactory())
        reponse = self.client.get("/api/v1/courses/roller/eligibilite/moi")
        self.assertEqual(reponse.status_code, 409)
        self.assertEqual(reponse.json()["code"], "profil_requis")
        profil = ProfilEquipierFactory(patins="en_ligne")
        self.client.force_login(profil.user)
        donnees = self.client.get("/api/v1/courses/roller/eligibilite/moi").json()
        self.assertEqual([c["eligible"] for c in donnees], [False, False])
        self.assertEqual(donnees[1]["raisons"], [{"code": "patins", "valeur": "quad"}])

    def test_moi_anonyme(self):
        self.assertEqual(self.client.get("/api/v1/courses/roller/eligibilite/moi").status_code,
                         401)
