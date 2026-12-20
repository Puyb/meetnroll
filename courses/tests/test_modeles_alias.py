import datetime
import json

from django.test import TestCase

from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from courses.models import AliasCourse, Course
from courses.services import definir_alias

AUJOURD = datetime.date.today()


class ModelesTests(TestCase):
    def setUp(self):
        self.modele = CourseFactory(uid="modele-24h", nom="24h en équipe", modele=True,
                                    organisateur="Autre asso", url="https://autre.example",
                                    enduroller_key="autre/2026")
        CategorieFactory(course=self.modele, code="MIX", epreuve="24h")
        CategorieFactory(course=self.modele, code="FEM", epreuve="24h")
        self.user = UserFactory(verifie=True)
        self.client.force_login(self.user)

    def test_liste(self):
        CourseFactory(uid="pas-modele")
        donnees = self.client.get("/api/v1/courses/modeles").json()
        self.assertEqual([(m["uid"], m["epreuves"], m["nb_categories"]) for m in donnees],
                         [("modele-24h", ["24h"], 2)])

    def test_creation_depuis_un_modele(self):
        corps = {"nom": "Ma course", "uid": "ma-course", "organisateur": "Moi",
                 "ville": "Lyon", "url": "https://moi.example", "lien_organisation": "officiel",
                 "date_course": str(AUJOURD + datetime.timedelta(days=90)),
                 "date_fermeture_inscriptions": str(AUJOURD + datetime.timedelta(days=60)),
                 "depuis_modele": "modele-24h"}
        reponse = self.client.post("/api/v1/courses", corps, content_type="application/json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        course = Course.objects.get(uid="ma-course")
        self.assertIsNone(course.dupliquee_de)
        self.assertFalse(course.active)
        self.assertEqual((course.organisateur, course.enduroller_key), ("Moi", ""))
        self.assertEqual(sorted(course.categories.values_list("code", flat=True)),
                         ["FEM", "MIX"])
        corps.update(uid="autre", depuis_modele="pas-un-modele")
        self.assertEqual(self.client.post("/api/v1/courses", corps,
                                          content_type="application/json").status_code, 422)


class AliasTests(TestCase):
    def setUp(self):
        self.user = UserFactory(verifie=True)
        self.c2026 = CourseFactory(uid="mans-2026", proprietaire=self.user, publiee=True,
                                   date_course=AUJOURD - datetime.timedelta(days=200),
                                   date_fermeture_inscriptions=AUJOURD - datetime.timedelta(
                                       days=210))
        self.c2027 = CourseFactory(uid="mans-2027", proprietaire=self.user, publiee=True,
                                   dupliquee_de=self.c2026)

    def test_redirection_vers_la_prochaine(self):
        AliasCourse.objects.create(slug="24h-du-mans", course=self.c2026)
        reponse = self.client.get("/24h-du-mans")
        self.assertEqual((reponse.status_code, reponse["Location"]), (302, "/courses/mans-2027"))

    def test_sans_edition_visible(self):
        self.c2027.publiee = False
        self.c2027.save()
        AliasCourse.objects.create(slug="24h-du-mans", course=self.c2026)
        reponse = self.client.get("/24h-du-mans")
        self.assertEqual(reponse["Location"], "/edition-a-venir/24h-du-mans")
        donnees = self.client.get("/api/v1/alias/24h-du-mans").json()
        self.assertEqual(donnees, {"uid": None, "derniere": self.c2027.nom})

    def test_route_inconnue_sert_la_spa(self):
        self.assertEqual(self.client.get("/autre-chose").status_code, 200)

    def test_un_seul_alias_par_lignee_et_espace_de_noms(self):
        definir_alias(self.c2027, "24h-du-mans")
        definir_alias(self.c2026, "les-24h")  # meme lignee : modifie l'alias existant
        self.assertEqual(list(AliasCourse.objects.values_list("slug", flat=True)), ["les-24h"])
        self.client.force_login(self.user)
        url = "/api/v1/courses/mans-2027/alias"
        for refuse in ("mans-2026", "moi", "courses", "Pas Bon"):
            reponse = self.client.put(url, json.dumps({"slug": refuse}),
                                      content_type="application/json")
            self.assertEqual(reponse.status_code, 422, refuse)
        self.assertEqual(self.client.get(url).json()["slug"], "les-24h")
        # Un uid de course ne peut pas reprendre un alias
        autre = CourseFactory.build(uid="les-24h", proprietaire=self.user)
        with self.assertRaises(Exception):
            autre.full_clean()
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(AliasCourse.objects.exists())

    def test_alias_d_un_autre_404(self):
        self.client.force_login(UserFactory(verifie=True))
        self.assertEqual(self.client.get("/api/v1/courses/mans-2027/alias").status_code, 404)
