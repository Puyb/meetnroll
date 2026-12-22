"""Images enregistrees sans metadonnees, plafond de pixels (revue de code du 22/12/2026, points 7
et 8)."""
import io
import os
import shutil
import tempfile

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from PIL import Image, PngImagePlugin

from annonces.factories import ProfilEquipeFactory, ProfilEquipierFactory
from annonces.models import ProfilEquipier
from courses.factories import CourseFactory

XMP = (b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
       b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
       b'xmlns:exif="http://ns.adobe.com/exif/1.0/" exif:GPSLatitude="47,57.1N" '
       b'exif:GPSLongitude="0,12.3E"/></rdf:RDF></x:xmpmeta>')


def exif_gps(orientation=None):
    exif = Image.Exif()
    exif[0x010F] = "Fabricant secret"  # Make
    exif.get_ifd(0x8825)[2] = (47.0, 57.0, 1.0)  # GPSInfo > GPSLatitude
    if orientation:
        exif[0x0112] = orientation
    return exif.tobytes()


def fichier(format_, taille=(400, 200), **options):
    tampon = io.BytesIO()
    Image.new("RGB", taille, (10, 120, 200)).save(tampon, format_, **options)
    return ContentFile(tampon.getvalue())


class ImageSansMetadonneesTests(TestCase):
    def setUp(self):
        medias = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, medias, ignore_errors=True)
        reglage = override_settings(MEDIA_ROOT=medias)
        reglage.enable()
        self.addCleanup(reglage.disable)

    def verifier_sans_metadonnees(self, champ, format_):
        with Image.open(champ.path) as enregistree:
            self.assertEqual(enregistree.format, format_)
            self.assertEqual(dict(enregistree.getexif()), {})
            self.assertEqual(set(enregistree.info) & {"exif", "xmp", "XML:com.adobe.xmp",
                                                      "comment", "Description"}, set())
        with open(champ.path, "rb") as brut:
            contenu = brut.read()
        self.assertNotIn(b"GPSLatitude", contenu)
        self.assertNotIn(b"Fabricant secret", contenu)

    def test_photo_jpeg(self):
        profil = ProfilEquipierFactory()
        profil.photo.save("photo.jpg", fichier("JPEG", exif=exif_gps(orientation=6), xmp=XMP,
                                               comment=b"Fabricant secret"))
        self.verifier_sans_metadonnees(profil.photo, "JPEG")
        with Image.open(profil.photo.path) as enregistree:
            self.assertEqual(enregistree.size, (200, 400))  # orientation appliquee aux pixels

    def test_logo_webp(self):
        profil = ProfilEquipeFactory()
        profil.logo.save("logo.webp", fichier("WEBP", taille=(1600, 800), exif=exif_gps(),
                                              xmp=XMP))
        self.verifier_sans_metadonnees(profil.logo, "WEBP")
        with Image.open(profil.logo.path) as enregistree:
            self.assertEqual(enregistree.size, (800, 400))

    def test_logo_course_png(self):
        texte = PngImagePlugin.PngInfo()
        texte.add_text("Description", "Fabricant secret")
        texte.add_itxt("XML:com.adobe.xmp", XMP.decode())
        course = CourseFactory()
        course.logo.save("logo.png", fichier("PNG", exif=exif_gps(), pnginfo=texte))
        self.verifier_sans_metadonnees(course.logo, "PNG")

    def test_plafond_de_pixels(self):
        """Aussi pour les enregistrements hors API : admin, logo telecharge depuis enduroller."""
        course = CourseFactory()
        with override_settings(PIXELS_MAX_IMAGE=400 * 200 - 1):
            with self.assertRaises(ValidationError):
                course.logo.save("logo.png", fichier("PNG"))
        course.refresh_from_db()
        self.assertFalse(course.logo)
        course.logo.save("logo.png", fichier("PNG"))
        self.assertTrue(course.logo)


class SuppressionDesFichiersTests(TestCase):
    """Point 12 : le fichier part avec la ligne, y compris par cascade (purges, compte)."""

    def setUp(self):
        medias = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, medias, ignore_errors=True)
        reglage = override_settings(MEDIA_ROOT=medias)
        reglage.enable()
        self.addCleanup(reglage.disable)

    def test_cascade_depuis_le_compte(self):
        from django.core.management import call_command
        from django.utils import timezone

        profil = ProfilEquipierFactory(user__date_joined=timezone.now()
                                       - timezone.timedelta(days=30))
        profil.photo.save("photo.jpg", fichier("JPEG"))
        equipe = ProfilEquipeFactory(responsable=profil.user)
        equipe.logo.save("logo.png", fichier("PNG"))
        chemins = [profil.photo.path, equipe.logo.path]
        self.assertTrue(all(os.path.exists(c) for c in chemins))
        profil.user.emailaddress_set.update(verified=False)  # compte jamais verifie
        with self.captureOnCommitCallbacks(execute=True):
            call_command("purge_comptes_non_verifies", stdout=io.StringIO())
        self.assertFalse(ProfilEquipier.objects.exists())
        self.assertFalse(any(os.path.exists(c) for c in chemins))

    def test_fichier_introuvable_signale(self):
        course = CourseFactory()
        course.logo.save("logo.png", fichier("PNG"))
        os.remove(course.logo.path)
        with self.assertLogs("meetnroll.images", "WARNING"), \
                self.captureOnCommitCallbacks(execute=True):
            course.delete()
