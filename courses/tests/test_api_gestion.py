import datetime
import io
import shutil
import tempfile

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from courses.models import Categorie, Course

AUJOURD_HUI = timezone.localdate()
J = datetime.timedelta(days=1)


def membre(verifie=True, **kwargs):
    user = UserFactory(**kwargs)
    EmailAddress.objects.create(user=user, email=user.email, primary=True, verified=verifie)
    return user


def image_png(nom="logo.png", taille=(800, 400)):
    tampon = io.BytesIO()
    Image.new("RGB", taille, (200, 30, 30)).save(tampon, "PNG")
    return SimpleUploadedFile(nom, tampon.getvalue(), content_type="image/png")


def donnees_course(**surcharges):
    return {
        "nom": "6h de Paris 2027", "uid": "6h-de-paris-2027", "organisateur": "Rollers Paris",
        "ville": "Paris", "pays": "FR", "url": "https://exemple.org", "url_inscription": "",
        "description": "", "lien_organisation": "officiel",
        "date_course": str(AUJOURD_HUI + 90 * J),
        "date_fermeture_inscriptions": str(AUJOURD_HUI + 60 * J),
        **surcharges,
    }


class Base(TestCase):
    def setUp(self):
        self.proprietaire = membre(email="orga@example.com")
        self.client.force_login(self.proprietaire)

    def post(self, chemin, donnees=None):
        return self.client.post(f"/api/v1{chemin}", donnees or {}, content_type="application/json")

    def patch(self, chemin, donnees):
        return self.client.patch(f"/api/v1{chemin}", donnees, content_type="application/json")

    def erreurs(self, reponse):
        self.assertEqual(reponse.status_code, 422, reponse.content)
        return {e["loc"][-1]: e["msg"] for e in reponse.json()["detail"]}


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class DroitsTests(Base):
    def test_anonyme(self):
        self.client.logout()
        self.assertEqual(self.client.get("/api/v1/mes-courses").status_code, 401)
        self.assertEqual(self.post("/courses", donnees_course()).status_code, 401)

    def test_email_non_verifie(self):
        self.client.force_login(membre(verifie=False))
        self.assertEqual(self.post("/courses", donnees_course()).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/mes-courses").status_code, 403)

    def test_non_proprietaire_404(self):
        course = CourseFactory()
        categorie = CategorieFactory(course=course)
        self.assertEqual(self.client.get(f"/api/v1/courses/{course.uid}/gestion").status_code, 404)
        self.assertEqual(self.patch(f"/courses/{course.uid}", {"nom": "X"}).status_code, 404)
        self.assertEqual(self.post(f"/courses/{course.uid}/publier").status_code, 404)
        self.assertEqual(self.post(f"/courses/{course.uid}/dupliquer", {
            "nom": "X", "uid": "x", "date_course": str(AUJOURD_HUI + 9 * J),
            "date_fermeture_inscriptions": str(AUJOURD_HUI + 8 * J)}).status_code, 404)
        self.assertEqual(self.patch(f"/categories/{categorie.pk}", {"nom": "X"}).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/categories/{categorie.pk}").status_code, 404)
        self.assertTrue(Categorie.objects.filter(pk=categorie.pk).exists())


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class CourseTests(Base):
    def test_creation(self):
        with self.captureOnCommitCallbacks(execute=True):
            reponse = self.post("/courses", donnees_course())
        self.assertEqual(reponse.status_code, 201, reponse.content)
        donnees = reponse.json()
        self.assertEqual(donnees["etat_affiche"], "en_attente_activation")
        self.assertFalse(donnees["active"])
        self.assertFalse(donnees["publiee"])
        self.assertEqual(donnees["categories"], [])
        course = Course.objects.get(uid="6h-de-paris-2027")
        self.assertEqual(course.proprietaire, self.proprietaire)
        self.assertEqual([m.to for m in mail.outbox], [["admin@example.com"]])

        mes_courses = self.client.get("/api/v1/mes-courses").json()
        self.assertEqual([c["uid"] for c in mes_courses], ["6h-de-paris-2027"])

    def test_champs_non_modifiables_ignores(self):
        donnees = donnees_course(active=True, publiee=True, modele=True, enduroller_key="x/y")
        self.assertEqual(self.post("/courses", donnees).status_code, 201)
        course = Course.objects.get()
        self.assertEqual((course.active, course.publiee, course.modele, course.enduroller_key),
                         (False, False, False, ""))
        autre = UserFactory()
        reponse = self.patch(f"/courses/{course.uid}", {
            "active": True, "proprietaire": autre.pk, "modele": True, "nom": "Nouveau nom"})
        self.assertEqual(reponse.status_code, 200)
        course.refresh_from_db()
        self.assertEqual(course.nom, "Nouveau nom")
        self.assertFalse(course.active)
        self.assertEqual(course.proprietaire, self.proprietaire)

    def test_validations_creation(self):
        CourseFactory(uid="deja-pris")
        cas = [
            ({"uid": "deja-pris"}, "uid"),
            ({"uid": "admin"}, "uid"),
            ({"uid": "Pas Un Slug"}, "uid"),
            ({"date_fermeture_inscriptions": str(AUJOURD_HUI + 100 * J)},
             "date_fermeture_inscriptions"),
            ({"date_course": str(AUJOURD_HUI - J), "date_fermeture_inscriptions":
              str(AUJOURD_HUI - 2 * J)}, "date_course"),
            ({"url": "pas une url"}, "url"),
            ({"pays": "ZZ"}, "pays"),
            ({"nom": ""}, "nom"),
        ]
        for surcharge, champ in cas:
            erreurs = self.erreurs(self.post("/courses", donnees_course(**surcharge)))
            self.assertIn(champ, erreurs, surcharge)
        self.assertEqual(Course.objects.count(), 1)

    def test_modification(self):
        course = CourseFactory(proprietaire=self.proprietaire)
        reponse = self.patch(f"/courses/{course.uid}",
                             {"ville": "Nantes", "date_age": "2027-01-01"})
        self.assertEqual(reponse.json()["ville"], "Nantes")
        self.assertEqual(reponse.json()["date_age"], "2027-01-01")
        erreurs = self.erreurs(self.patch(f"/courses/{course.uid}", {
            "date_fermeture_inscriptions": str(course.date_course + J)}))
        self.assertIn("date_fermeture_inscriptions", erreurs)

    def test_publication(self):
        course = CourseFactory(proprietaire=self.proprietaire, active=False, publiee=False)
        reponse = self.post(f"/courses/{course.uid}/publier")
        self.assertTrue(reponse.json()["publiee"])
        self.assertEqual(reponse.json()["etat_affiche"], "en_attente_activation")
        self.assertFalse(reponse.json()["visible"])
        course.refresh_from_db()
        course.active = True
        course.save()
        self.assertEqual(self.client.get("/api/v1/courses").json()[0]["uid"], course.uid)
        reponse = self.post(f"/courses/{course.uid}/depublier")
        self.assertEqual(reponse.json()["etat_affiche"], "activee_non_publiee")
        self.assertEqual(self.client.get("/api/v1/courses").json(), [])

    def test_etat_affiche(self):
        cas = [({"close": True}, "close"), ({"terminee": True}, "terminee"), ({}, "publiee")]
        for traits, attendu in cas:
            course = CourseFactory(proprietaire=self.proprietaire, **traits)
            reponse = self.client.get(f"/api/v1/courses/{course.uid}/gestion")
            self.assertEqual(reponse.json()["etat_affiche"], attendu)

    def test_mes_courses_trie_et_inclut_les_terminees(self):
        passee = CourseFactory(proprietaire=self.proprietaire, terminee=True)
        future = CourseFactory(proprietaire=self.proprietaire)
        CourseFactory()
        uids = [c["uid"] for c in self.client.get("/api/v1/mes-courses").json()]
        self.assertEqual(uids, [future.uid, passee.uid])


class AvecMedias(Base):
    def setUp(self):
        super().setUp()
        self.medias = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.medias, ignore_errors=True)
        reglage = override_settings(MEDIA_ROOT=self.medias)
        reglage.enable()
        self.addCleanup(reglage.disable)


class LogoTests(AvecMedias):
    def test_envoi_et_suppression(self):
        course = CourseFactory(proprietaire=self.proprietaire)
        reponse = self.client.post(f"/api/v1/courses/{course.uid}/logo", {"fichier": image_png()})
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertTrue(reponse.json()["logo"].startswith("/media/courses/logos/"))
        course.refresh_from_db()
        self.assertLessEqual(max(course.logo.width, course.logo.height), 600)
        chemin = course.logo.path

        reponse = self.client.post(f"/api/v1/courses/{course.uid}/logo",
                                   {"fichier": image_png("autre.png")})
        course.refresh_from_db()
        self.assertNotEqual(course.logo.path, chemin)
        self.assertFalse(course.logo.storage.exists(chemin))  # ancien fichier supprime

        reponse = self.client.delete(f"/api/v1/courses/{course.uid}/logo")
        self.assertIsNone(reponse.json()["logo"])

    def test_fichier_qui_n_est_pas_une_image(self):
        course = CourseFactory(proprietaire=self.proprietaire)
        faux = SimpleUploadedFile("logo.png", b"pas une image", content_type="image/png")
        reponse = self.client.post(f"/api/v1/courses/{course.uid}/logo", {"fichier": faux})
        self.assertIn("fichier", self.erreurs(reponse))


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class DuplicationTests(AvecMedias):
    def test_contenu_copie_et_non_copie(self):
        source = CourseFactory(proprietaire=self.proprietaire, uid="roller-2027",
                               nom="Roller 2027", description="Desc", ville="Lyon",
                               url_inscription="https://exemple.org/i", enduroller_key="r/2027",
                               lien_organisation="benevole", active=False, publiee=True,
                               date_age=AUJOURD_HUI + 80 * J)
        self.client.post(f"/api/v1/courses/{source.uid}/logo", {"fichier": image_png()})
        for ordre, code in enumerate(["B", "A"]):
            CategorieFactory(course=source, code=code, ordre=ordre, min_age=18, sexe="F",
                             epreuve="6h")
        source.refresh_from_db()

        reponse = self.post(f"/courses/{source.uid}/dupliquer", {
            "nom": "Roller 2028", "uid": "roller-2028",
            "date_course": str(AUJOURD_HUI + 400 * J),
            "date_fermeture_inscriptions": str(AUJOURD_HUI + 380 * J),
        })
        self.assertEqual(reponse.status_code, 201, reponse.content)
        donnees = reponse.json()
        self.assertEqual(donnees["dupliquee_de"], {"uid": "roller-2027", "nom": "Roller 2027"})
        self.assertEqual([c["code"] for c in donnees["categories"]], ["B", "A"])
        copie = Course.objects.get(uid="roller-2028")
        for champ in ("description", "ville", "url_inscription", "lien_organisation", "url",
                      "organisateur", "pays"):
            self.assertEqual(getattr(copie, champ), getattr(source, champ), champ)
        self.assertEqual(copie.enduroller_key, "")
        self.assertIsNone(copie.date_age)
        self.assertFalse(copie.publiee)
        self.assertFalse(copie.active)
        self.assertEqual(copie.categories.get(code="A").sexe, "F")
        self.assertEqual(source.categories.count(), 2)
        # Fichier du logo distinct : supprimer l'un ne touche pas l'autre
        self.assertNotEqual(copie.logo.name, source.logo.name)
        self.client.delete(f"/api/v1/courses/{copie.uid}/logo")
        self.assertTrue(source.logo.storage.exists(source.logo.name))

    def test_validations(self):
        source = CourseFactory(proprietaire=self.proprietaire)
        erreurs = self.erreurs(self.post(f"/courses/{source.uid}/dupliquer", {
            "nom": "X", "uid": source.uid, "date_course": str(AUJOURD_HUI - J),
            "date_fermeture_inscriptions": str(AUJOURD_HUI - 2 * J)}))
        self.assertIn("uid", erreurs)
        self.assertIn("date_course", erreurs)


class CategoriesTests(Base):
    def setUp(self):
        super().setUp()
        self.course = CourseFactory(proprietaire=self.proprietaire)

    def creer(self, **donnees):
        valeurs = {"nom": "Vétéran", "code": "VEX", "min_equipiers": 3, "max_equipiers": 5}
        valeurs.update(donnees)
        return self.post(f"/courses/{self.course.uid}/categories", valeurs)

    def test_crud(self):
        reponse = self.creer(max_age=17, epreuve="6h")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        categorie = reponse.json()
        self.assertTrue(categorie["aucun_membre_eligible"])
        self.assertEqual(categorie["ordre"], 0)
        self.assertEqual(self.creer(code="SNX").json()["ordre"], 1)

        reponse = self.patch(f"/categories/{categorie['id']}", {"max_age": None, "sexe": "X"})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(reponse.json()["aucun_membre_eligible"])
        self.assertEqual(reponse.json()["sexe"], "X")

        self.assertEqual(self.client.delete(f"/api/v1/categories/{categorie['id']}").status_code,
                         204)
        self.assertEqual(self.course.categories.count(), 1)

    def test_validations(self):
        self.creer()
        self.assertIn("code", self.erreurs(self.creer()))
        self.assertIn("min_equipiers", self.erreurs(self.creer(code="A", min_equipiers=0)))
        self.assertIn("max_equipiers", self.erreurs(self.creer(code="B", min_equipiers=6)))
        self.assertIn("max_age", self.erreurs(self.creer(code="C", min_age=40, max_age=30)))
        self.assertEqual(self.creer(code="D", sexe="Z").status_code, 422)
        autre = self.creer(code="E").json()
        self.assertIn("code", self.erreurs(self.patch(f"/categories/{autre['id']}",
                                                      {"code": "VEX"})))

    def test_ordre(self):
        a, b, c = (CategorieFactory(course=self.course, ordre=i) for i in range(3))
        reponse = self.post(f"/courses/{self.course.uid}/categories/ordre",
                            {"ids": [c.pk, a.pk, b.pk]})
        self.assertEqual([x["id"] for x in reponse.json()], [c.pk, a.pk, b.pk])
        gestion = self.client.get(f"/api/v1/courses/{self.course.uid}/gestion").json()
        self.assertEqual([x["id"] for x in gestion["categories"]], [c.pk, a.pk, b.pk])

        etrangere = CategorieFactory()
        reponse = self.post(f"/courses/{self.course.uid}/categories/ordre",
                            {"ids": [etrangere.pk]})
        self.assertIn("ids", self.erreurs(reponse))
