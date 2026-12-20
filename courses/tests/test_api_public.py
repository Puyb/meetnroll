import datetime

from django.test import TestCase, override_settings

from courses.factories import CategorieFactory, CourseFactory
from meetnroll.tests_outils import date_figee

FERMETURE = datetime.date(2027, 5, 1)
COURSE = datetime.date(2027, 6, 12)
J = datetime.timedelta(days=1)

CHAMPS_INTERNES = {"lien_organisation", "proprietaire", "active", "publiee", "modele",
                   "enduroller_key", "dupliquee_de"}


def cles(objet):
    """Toutes les cles d'une reponse JSON, a toutes les profondeurs."""
    if isinstance(objet, dict):
        return set(objet) | {c for v in objet.values() for c in cles(v)}
    if isinstance(objet, list):
        return {c for v in objet for c in cles(v)}
    return set()


class ListeCoursesTests(TestCase):
    def test_filtre_et_trie(self):
        tardive = CourseFactory(uid="tardive", date_course=COURSE + 30 * J,
                                date_fermeture_inscriptions=FERMETURE)
        proche = CourseFactory(uid="proche", date_course=COURSE,
                               date_fermeture_inscriptions=FERMETURE)
        CourseFactory(uid="inactive", active=False, date_course=COURSE,
                      date_fermeture_inscriptions=FERMETURE)
        CourseFactory(uid="brouillon", publiee=False, date_course=COURSE,
                      date_fermeture_inscriptions=FERMETURE)
        CourseFactory(uid="passee", date_course=FERMETURE - 2 * J,
                      date_fermeture_inscriptions=FERMETURE - 9 * J)
        with date_figee(FERMETURE - J):
            reponse = self.client.get("/api/v1/courses")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual([c["uid"] for c in reponse.json()], [proche.uid, tardive.uid])

    def test_carte(self):
        CourseFactory(uid="roller-6h", nom="Roller 6h", ville="Lyon", pays="FR",
                      date_course=COURSE, date_fermeture_inscriptions=FERMETURE)
        with date_figee(FERMETURE):
            carte = self.client.get("/api/v1/courses").json()[0]
        self.assertEqual(carte, {
            "uid": "roller-6h", "nom": "Roller 6h", "logo": None, "date_course": "2027-06-12",
            "ville": "Lyon", "pays": "FR", "periode": "close", "nb_equipiers": 0, "nb_equipes": 0,
        })

    def test_aucun_champ_interne(self):
        CategorieFactory(course=CourseFactory(enduroller_key="cle", lien_organisation="officiel"))
        donnees = self.client.get("/api/v1/courses").json()
        self.assertFalse(cles(donnees) & CHAMPS_INTERNES)


class DetailCourseTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller-6h", nom="Roller 6h", date_course=COURSE,
                                    date_fermeture_inscriptions=FERMETURE,
                                    url_inscription="https://exemple.org/inscription",
                                    enduroller_key="roller/2027")

    def get(self, jour, uid="roller-6h"):
        with date_figee(jour):
            return self.client.get(f"/api/v1/courses/{uid}")

    def test_bornes_de_periode(self):
        self.assertEqual(self.get(FERMETURE - J).json()["periode"], "ouverte")
        self.assertEqual(self.get(FERMETURE).json()["periode"], "close")
        self.assertEqual(self.get(COURSE).status_code, 200)
        reponse = self.get(COURSE + J)
        self.assertEqual(reponse.status_code, 410)
        self.assertEqual(reponse.json(), {"uid": "roller-6h", "nom": "Roller 6h",
                                          "date_course": "2027-06-12", "periode": "terminee"})

    def test_404(self):
        self.assertEqual(self.get(FERMETURE, uid="inconnue").status_code, 404)
        CourseFactory(uid="inactive", active=False)
        CourseFactory(uid="brouillon", publiee=False)
        self.assertEqual(self.get(FERMETURE, uid="inactive").status_code, 404)
        self.assertEqual(self.get(FERMETURE, uid="brouillon").status_code, 404)
        # Inactive et terminee : 404 aussi, jamais 410
        CourseFactory(uid="vieille", active=False, terminee=True)
        self.assertEqual(self.client.get("/api/v1/courses/vieille").status_code, 404)

    def test_regroupement_par_epreuve(self):
        for ordre, (epreuve, code) in enumerate(
            [("24h", "A"), ("24h", "B"), ("6h", "C"), ("", "D"), ("24h", "E")]
        ):
            CategorieFactory(course=self.course, epreuve=epreuve, code=code, ordre=ordre)
        donnees = self.get(FERMETURE - J).json()
        self.assertEqual(
            [(e["nom"], [c["code"] for c in e["categories"]]) for e in donnees["epreuves"]],
            [("24h", ["A", "B", "E"]), ("6h", ["C"]), ("", ["D"])],
        )

    def test_champs_exposes(self):
        CategorieFactory(course=self.course, min_age=40, sexe="F", patins="quad")
        donnees = self.get(FERMETURE - J).json()
        self.assertFalse(cles(donnees) & CHAMPS_INTERNES)
        self.assertEqual(donnees["url_inscription"], "https://exemple.org/inscription")
        self.assertEqual(donnees["date_fermeture_inscriptions"], "2027-05-01")
        categorie = donnees["epreuves"][0]["categories"][0]
        self.assertEqual(set(categorie), {"id", "nom", "code", "min_equipiers", "max_equipiers",
                                          "min_age", "max_age", "sexe", "patins",
                                          "description"})


@override_settings(SITE_URL="https://meet.example")
class MetaCourseTests(TestCase):
    def test_balises_de_la_course(self):
        course = CourseFactory(uid="roller-6h", nom="Roller 6h", ville="Lyon")
        type(course).objects.filter(pk=course.pk).update(logo="courses/logos/logo.png")
        contenu = self.client.get("/courses/roller-6h").content.decode()
        self.assertIn('<meta property="og:title" content="Roller 6h — Meet and Roll">', contenu)
        self.assertIn("Lyon (France)", contenu)
        self.assertIn("0 équipier cherche une équipe", contenu)
        self.assertIn('<meta property="og:image" '
                      'content="https://meet.example/media/courses/logos/logo.png">', contenu)

    def test_course_terminee_noindex(self):
        CourseFactory(uid="passee", terminee=True)
        contenu = self.client.get("/courses/passee").content.decode()
        self.assertIn('<meta name="robots" content="noindex">', contenu)
        self.assertIn("<title>Meet and Roll</title>", contenu)

    def test_course_non_visible_valeurs_par_defaut(self):
        CourseFactory(uid="brouillon", publiee=False)
        contenu = self.client.get("/courses/brouillon").content.decode()
        self.assertIn("<title>Meet and Roll</title>", contenu)
        self.assertNotIn("noindex", contenu)

    def test_accueil(self):
        contenu = self.client.get("/").content.decode()
        self.assertIn("<title>Meet and Roll — la bourse aux équipiers</title>", contenu)
