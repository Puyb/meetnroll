import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from annonces.factories import AnnonceEquipeFactory, ProfilEquipeFactory, ProfilEquipierFactory
from annonces.models import AnnonceEquipe, ProfilEquipe, ProfilEquipier
from comptes.factories import UserFactory


def image(format="JPEG", taille=(1600, 1200), exif=False, nom=None):
    tampon = io.BytesIO()
    options = {}
    if exif:
        donnees = Image.Exif()
        donnees[0x010F] = "Fabricant secret"  # Make
        options["exif"] = donnees.tobytes()
    Image.new("RGB", taille, (10, 120, 200)).save(tampon, format, **options)
    extension = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif"}[format]
    return SimpleUploadedFile(nom or f"image.{extension}", tampon.getvalue())


def profil_valide(**surcharges):
    jour = timezone.localdate()
    return {
        "pseudo": "Alice", "date_naissance": str(jour.replace(year=jour.year - 25)),
        "sexe": "F", "langues": ["fr", "en"], "pratiques": ["endurance", "vitesse"],
        "niveau": "confirme", "patins": "quad", "club": "Rollers 72", **surcharges,
    }


def equipe_valide(**surcharges):
    return {"nom": "Les Rapides", "pays": "FR", "langues_acceptees": ["fr"],
            "pratiques": ["endurance"], "niveau": "intermediaire", "ville": "Tours",
            **surcharges}


class Base(TestCase):
    def setUp(self):
        self.user = UserFactory(verifie=True)
        self.client.force_login(self.user)
        self.medias = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.medias, ignore_errors=True)
        reglage = override_settings(MEDIA_ROOT=self.medias)
        reglage.enable()
        self.addCleanup(reglage.disable)

    def json(self, methode, chemin, donnees=None):
        return getattr(self.client, methode)(f"/api/v1{chemin}", donnees or {},
                                             content_type="application/json")

    def erreurs(self, reponse):
        self.assertEqual(reponse.status_code, 422, reponse.content)
        return {e["loc"][-1]: e["msg"] for e in reponse.json()["detail"]}


class ReferentielsTests(TestCase):
    def test_listes(self):
        donnees = self.client.get("/api/v1/referentiels").json()
        self.assertEqual(donnees["langues"][:3], ["fr", "en", "de"])
        self.assertEqual([c["valeur"] for c in donnees["niveaux"]],
                         ["debutant", "intermediaire", "confirme", "competition"])
        self.assertEqual(donnees["sexes"][0], {"valeur": "H", "libelle": "Homme"})
        for cle in ("pratiques", "patins", "experiences", "objectifs", "participations",
                    "sexes_recherches"):
            self.assertTrue(donnees[cle], cle)

    def test_libelles_en_anglais(self):
        donnees = self.client.get("/api/v1/referentiels", HTTP_ACCEPT_LANGUAGE="en").json()
        self.assertEqual(donnees["sexes"][1]["libelle"], "Woman")


class ProfilEquipierTests(Base):
    def test_droits(self):
        self.client.logout()
        self.assertEqual(self.client.get("/api/v1/moi/profil-equipier").status_code, 401)
        self.client.force_login(UserFactory())
        self.assertEqual(self.json("post", "/moi/profil-equipier", profil_valide()).status_code,
                         403)

    def test_creation_lecture_modification(self):
        self.assertEqual(self.client.get("/api/v1/moi/profil-equipier").status_code, 404)
        reponse = self.json("post", "/moi/profil-equipier", profil_valide(pseudo="  Alice "))
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertEqual(reponse.json()["pseudo"], "Alice")
        self.assertIn("date_naissance", reponse.json())
        self.assertEqual(self.json("post", "/moi/profil-equipier", profil_valide()).status_code,
                         409)
        reponse = self.json("put", "/moi/profil-equipier", profil_valide(niveau="competition"))
        self.assertEqual(reponse.json()["niveau"], "competition")
        self.assertEqual(ProfilEquipier.objects.get(user=self.user).niveau, "competition")

    def test_validations(self):
        jour = timezone.localdate()
        mineur = str(jour.replace(year=jour.year - 17))
        erreurs = self.erreurs(self.json("post", "/moi/profil-equipier", profil_valide(
            date_naissance=mineur, langues=[], pratiques=[], pseudo="A")))
        self.assertIn("majeures", erreurs["date_naissance"])
        self.assertEqual({"date_naissance", "langues", "pratiques", "pseudo"}, set(erreurs))
        self.assertIn("langues", self.erreurs(self.json("post", "/moi/profil-equipier",
                                                        profil_valide(langues=["xx"]))))
        self.assertIn("niveau", self.erreurs(self.json("post", "/moi/profil-equipier",
                                                       profil_valide(niveau="pro"))))

    def test_toutes_les_erreurs_en_une_fois(self):
        erreurs = self.erreurs(self.json("post", "/moi/profil-equipier", {
            "pseudo": "", "date_naissance": None, "sexe": "", "langues": [], "pratiques": [],
            "niveau": "", "patins": ""}))
        self.assertEqual(set(erreurs), {"pseudo", "date_naissance", "sexe", "langues",
                                        "pratiques", "niveau", "patins"})

    def test_erreur_de_type_traduite(self):
        erreurs = self.erreurs(self.json("post", "/moi/profil-equipier",
                                         profil_valide(date_naissance="pas une date")))
        self.assertEqual(erreurs["date_naissance"], "Valeur invalide.")
        erreurs = self.erreurs(self.client.post(
            "/api/v1/moi/profil-equipier", {"pseudo": "A"}, content_type="application/json",
            HTTP_ACCEPT_LANGUAGE="en"))
        self.assertEqual(erreurs["sexe"], "This field is required.")

    def test_photo(self):
        self.json("post", "/moi/profil-equipier", profil_valide())
        reponse = self.client.post("/api/v1/moi/profil-equipier/photo",
                                   {"photo": image(exif=True)})
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertTrue(reponse.json()["photo_url"].startswith("/media/profils/photos/"))
        profil = ProfilEquipier.objects.get(user=self.user)
        with Image.open(profil.photo.path) as enregistree:
            self.assertLessEqual(max(enregistree.size), 800)
            self.assertNotIn(0x010F, enregistree.getexif())
        ancien = profil.photo.path

        self.client.post("/api/v1/moi/profil-equipier/photo", {"photo": image("WEBP")})
        profil.refresh_from_db()
        self.assertNotEqual(profil.photo.path, ancien)

        self.assertEqual(self.client.delete("/api/v1/moi/profil-equipier/photo").status_code, 204)
        profil.refresh_from_db()
        self.assertFalse(profil.photo)

    def test_photo_refusee(self):
        self.json("post", "/moi/profil-equipier", profil_valide())
        for fichier in (image("GIF"), SimpleUploadedFile("x.jpg", b"pas une image")):
            reponse = self.client.post("/api/v1/moi/profil-equipier/photo", {"photo": fichier})
            self.assertIn("photo", self.erreurs(reponse))
        with override_settings(TAILLE_MAX_IMAGE=100):
            reponse = self.client.post("/api/v1/moi/profil-equipier/photo", {"photo": image()})
            self.assertIn("5 Mo", self.erreurs(reponse)["photo"])
        with override_settings(PIXELS_MAX_IMAGE=1600 * 1200 - 1):
            reponse = self.client.post("/api/v1/moi/profil-equipier/photo", {"photo": image()})
            self.assertIn("40 mégapixels", self.erreurs(reponse)["photo"])
        self.assertFalse(ProfilEquipier.objects.get(user=self.user).photo)


class ProfilEquipeTests(Base):
    def test_crud_et_droits(self):
        reponse = self.json("post", "/moi/equipes", equipe_valide())
        self.assertEqual(reponse.status_code, 201, reponse.content)
        id_ = reponse.json()["id"]
        self.json("post", "/moi/equipes", equipe_valide(nom="Deuxième"))
        self.assertEqual([e["nom"] for e in self.client.get("/api/v1/moi/equipes").json()],
                         ["Deuxième", "Les Rapides"])
        reponse = self.json("put", f"/moi/equipes/{id_}", equipe_valide(region="Centre"))
        self.assertEqual(reponse.json()["region"], "Centre")
        self.assertNotIn("responsable", reponse.json())

        autre = ProfilEquipeFactory()
        self.assertEqual(self.client.get(f"/api/v1/moi/equipes/{autre.pk}").status_code, 404)
        self.assertEqual(self.json("put", f"/moi/equipes/{autre.pk}",
                                   equipe_valide()).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/v1/moi/equipes/{autre.pk}").status_code, 404)
        self.assertNotIn(autre.nom, str(self.client.get("/api/v1/moi/equipes").json()))

    def test_validations(self):
        erreurs = self.erreurs(self.json("post", "/moi/equipes", equipe_valide(
            nom="", pays="ZZ", langues_acceptees=[], pratiques=[], site_web="pas une url")))
        self.assertEqual({"nom", "pays", "langues_acceptees", "pratiques", "site_web"},
                         set(erreurs))

    def test_suppression_en_cascade(self):
        equipe = ProfilEquipeFactory(responsable=self.user)
        AnnonceEquipeFactory(profil=equipe)
        self.assertEqual(self.client.delete(f"/api/v1/moi/equipes/{equipe.pk}").status_code, 204)
        self.assertFalse(ProfilEquipe.objects.exists())
        self.assertFalse(AnnonceEquipe.objects.exists())

    def test_logo(self):
        equipe = ProfilEquipeFactory(responsable=self.user)
        reponse = self.client.post(f"/api/v1/moi/equipes/{equipe.pk}/logo",
                                   {"logo": image("PNG")})
        self.assertTrue(reponse.json()["logo_url"].startswith("/media/equipes/logos/"))
        self.assertEqual(self.client.delete(f"/api/v1/moi/equipes/{equipe.pk}/logo").status_code,
                         204)
        equipe.refresh_from_db()
        self.assertFalse(equipe.logo)


class ProfilExistantTests(TestCase):
    def test_lecture_du_profil_cree_par_factory(self):
        profil = ProfilEquipierFactory()
        self.client.force_login(profil.user)
        self.assertEqual(self.client.get("/api/v1/moi/profil-equipier").json()["id"], profil.pk)
