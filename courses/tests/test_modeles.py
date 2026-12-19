import datetime

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from courses.models import Categorie, Course, valide_uid_course
from meetnroll.tests_outils import date_figee

FERMETURE = datetime.date(2027, 5, 1)
COURSE = datetime.date(2027, 6, 12)
J = datetime.timedelta(days=1)


class UidTests(TestCase):
    def test_uid_valides(self):
        for uid in ("24h-du-mans-2027", "demo", "a1-b2"):
            valide_uid_course(uid)

    def test_uid_mal_formes(self):
        for uid in ("Majuscule", "avec espace", "-tiret", "fin-", "a--b", "é", "a_b", ""):
            with self.assertRaises(ValidationError, msg=uid):
                valide_uid_course(uid)

    def test_uid_reserves(self):
        for uid in ("api", "admin", "mes-courses", "nouvelle", "connexion"):
            with self.assertRaises(ValidationError) as contexte:
                valide_uid_course(uid)
            self.assertEqual(contexte.exception.code, "reserve")

    def test_full_clean_refuse_uid_reserve(self):
        course = CourseFactory.build(uid="admin", proprietaire=UserFactory())
        with self.assertRaises(ValidationError) as contexte:
            course.full_clean()
        self.assertIn("uid", contexte.exception.message_dict)


class ContraintesCourseTests(TestCase):
    def test_fermeture_apres_course_refusee_en_base(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            CourseFactory(date_course=COURSE, date_fermeture_inscriptions=COURSE + J)

    def test_fermeture_apres_course_refusee_par_clean(self):
        course = CourseFactory.build(proprietaire=UserFactory(), date_course=COURSE,
                                     date_fermeture_inscriptions=COURSE + J)
        with self.assertRaises(ValidationError) as contexte:
            course.full_clean()
        self.assertIn("date_fermeture_inscriptions", contexte.exception.message_dict)

    def test_fermeture_le_jour_de_la_course_acceptee(self):
        CourseFactory(date_course=COURSE, date_fermeture_inscriptions=COURSE).full_clean()

    def test_proprietaire_obligatoire_a_la_creation(self):
        course = CourseFactory.build(proprietaire=None)
        with self.assertRaises(ValidationError) as contexte:
            course.full_clean()
        self.assertIn("proprietaire", contexte.exception.message_dict)

    def test_suppression_du_proprietaire_garde_la_course(self):
        course = CourseFactory()
        course.proprietaire.delete()
        course.refresh_from_db()
        self.assertIsNone(course.proprietaire)
        course.full_clean()  # une course existante sans proprietaire reste valide

    def test_enduroller_key_unique_si_renseignee(self):
        CourseFactory(enduroller_key="")
        CourseFactory(enduroller_key="")
        CourseFactory(enduroller_key="24h/2027")
        with self.assertRaises(IntegrityError), transaction.atomic():
            CourseFactory(enduroller_key="24h/2027")


class PeriodeTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(date_course=COURSE, date_fermeture_inscriptions=FERMETURE)

    def verifier(self, jour, periode, visible, ouvertes):
        with date_figee(jour):
            self.assertEqual(self.course.periode, periode, jour)
            self.assertEqual(self.course.visible, visible, jour)
            self.assertEqual(self.course.inscriptions_ouvertes, ouvertes, jour)

    def test_veille_de_la_fermeture(self):
        self.verifier(FERMETURE - J, "ouverte", True, True)

    def test_jour_de_la_fermeture(self):
        self.verifier(FERMETURE, "close", True, False)

    def test_jour_de_la_course(self):
        self.verifier(COURSE, "close", True, False)

    def test_lendemain_de_la_course(self):
        self.verifier(COURSE + J, "terminee", False, False)
        with date_figee(COURSE + J):
            self.assertTrue(self.course.terminee)

    def test_visible_exige_active_et_publiee(self):
        with date_figee(FERMETURE - J):
            self.course.active = False
            self.assertFalse(self.course.visible)
            self.course.active, self.course.publiee = True, False
            self.assertFalse(self.course.visible)

    def test_date_calcul_age(self):
        self.assertEqual(self.course.date_calcul_age, COURSE)
        self.course.date_age = datetime.date(2027, 1, 1)
        self.assertEqual(self.course.date_calcul_age, datetime.date(2027, 1, 1))


class QuerySetTests(TestCase):
    def test_visibles_filtre_et_trie(self):
        tardive = CourseFactory(uid="tardive", date_course=COURSE + 30 * J,
                                date_fermeture_inscriptions=FERMETURE)
        visible = CourseFactory(uid="visible", date_course=COURSE,
                                date_fermeture_inscriptions=FERMETURE)
        close = CourseFactory(uid="close", date_course=COURSE - 20 * J,
                              date_fermeture_inscriptions=FERMETURE - 40 * J)
        CourseFactory(uid="inactive", active=False, date_course=COURSE)
        CourseFactory(uid="brouillon", publiee=False, date_course=COURSE)
        CourseFactory(uid="terminee", date_course=FERMETURE - 2 * J,
                      date_fermeture_inscriptions=FERMETURE - 10 * J)
        with date_figee(FERMETURE - J):
            self.assertEqual(list(Course.objects.visibles()), [close, visible, tardive])
            self.assertEqual(list(Course.objects.ouvertes()), [visible, tardive])
            self.assertEqual(Course.objects.non_terminees().count(), 5)

    def test_visible_le_jour_de_la_course(self):
        course = CourseFactory(date_course=COURSE, date_fermeture_inscriptions=FERMETURE)
        with date_figee(COURSE):
            self.assertIn(course, Course.objects.visibles())
        with date_figee(COURSE + J):
            self.assertNotIn(course, Course.objects.visibles())

    def test_de(self):
        alice, bob = UserFactory(), UserFactory()
        course = CourseFactory(proprietaire=alice)
        CourseFactory(proprietaire=bob)
        self.assertEqual(list(Course.objects.de(alice)), [course])

    def test_traits_de_la_factory(self):
        self.assertEqual(CourseFactory(close=True).periode, "close")
        self.assertEqual(CourseFactory(terminee=True).periode, "terminee")
        self.assertFalse(CourseFactory(inactive=True).visible)
        self.assertFalse(CourseFactory(brouillon=True).visible)


class CategorieTests(TestCase):
    def test_code_unique_par_course(self):
        categorie = CategorieFactory(code="SNX")
        CategorieFactory(code="SNX")  # autre course
        with self.assertRaises(IntegrityError), transaction.atomic():
            CategorieFactory(code="SNX", course=categorie.course)

    def test_bornes_equipiers_en_base(self):
        for mini, maxi in ((0, 2), (5, 3)):
            with self.assertRaises(IntegrityError), transaction.atomic():
                CategorieFactory(min_equipiers=mini, max_equipiers=maxi)

    def test_bornes_age_en_base(self):
        CategorieFactory(min_age=18, max_age=None)
        CategorieFactory(min_age=None, max_age=17)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CategorieFactory(min_age=40, max_age=30)

    def test_bornes_par_clean(self):
        course = CourseFactory()
        cas = [({"min_equipiers": 0}, "min_equipiers"),
               ({"min_equipiers": 5, "max_equipiers": 3}, "max_equipiers"),
               ({"min_age": 40, "max_age": 30}, "max_age")]
        for valeurs, champ in cas:
            categorie = Categorie(course=course, nom="X", code="X", min_equipiers=2,
                                  max_equipiers=10)
            for cle, valeur in valeurs.items():
                setattr(categorie, cle, valeur)
            with self.assertRaises(ValidationError) as contexte:
                categorie.full_clean()
            self.assertIn(champ, contexte.exception.message_dict)

    def test_aucun_membre_eligible(self):
        self.assertTrue(CategorieFactory.build(max_age=17).aucun_membre_eligible)
        self.assertFalse(CategorieFactory.build(max_age=18).aucun_membre_eligible)
        self.assertFalse(CategorieFactory.build(max_age=None).aucun_membre_eligible)
