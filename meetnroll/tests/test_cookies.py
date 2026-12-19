"""Isolation des cookies vis-a-vis d'enduroller (spec §8.1 bis, fiche 0.1)."""
from django.http import HttpResponse
from django.middleware.csrf import get_token
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import path
from django.views.i18n import set_language

from meetnroll.settings.environnement import reglages_domaine


def vue_qui_pose_les_cookies(request):
    request.session["visite"] = True
    get_token(request)
    return HttpResponse("ok")


urlpatterns = [
    path("cookies/", vue_qui_pose_les_cookies),
    path("langue/", set_language),
]


class DerivationDomaineTests(SimpleTestCase):
    def test_valeurs_par_defaut(self):
        r = reglages_domaine({})
        self.assertEqual(r["SITE_DOMAIN"], "meet.enduroller.fr")
        self.assertEqual(r["SITE_URL"], "https://meet.enduroller.fr")
        self.assertEqual(r["ALLOWED_HOSTS"], ["meet.enduroller.fr"])
        self.assertEqual(r["REPLY_DOMAIN"], "reply.meet.enduroller.fr")
        self.assertEqual(r["DEFAULT_FROM_EMAIL"], "notifications@meet.enduroller.fr")
        self.assertEqual(r["CSRF_TRUSTED_ORIGINS"], ["https://meet.enduroller.fr"])

    def test_changement_de_domaine(self):
        r = reglages_domaine({"SITE_DOMAIN": "meetandroll.example"})
        self.assertEqual(r["SITE_URL"], "https://meetandroll.example")
        self.assertEqual(r["ALLOWED_HOSTS"], ["meetandroll.example"])
        self.assertEqual(r["REPLY_DOMAIN"], "reply.meetandroll.example")
        self.assertEqual(r["DEFAULT_FROM_EMAIL"], "notifications@meetandroll.example")

    def test_surcharges_explicites(self):
        r = reglages_domaine({
            "SITE_DOMAIN": "meetandroll.example",
            "HTTPS": "False",
            "ALLOWED_HOSTS": "localhost,127.0.0.1",
            "REPLY_DOMAIN": "r.example",
            "DEFAULT_FROM_EMAIL": "bot@example.org",
        })
        self.assertEqual(r["SITE_URL"], "http://meetandroll.example")
        self.assertEqual(r["ALLOWED_HOSTS"], ["localhost", "127.0.0.1"])
        self.assertEqual(r["REPLY_DOMAIN"], "r.example")
        self.assertEqual(r["DEFAULT_FROM_EMAIL"], "bot@example.org")

    def test_noms_de_cookies(self):
        https = reglages_domaine({"HTTPS": "True"})
        self.assertEqual(https["SESSION_COOKIE_NAME"], "__Host-mnr_session")
        self.assertEqual(https["CSRF_COOKIE_NAME"], "__Host-mnr_csrf")
        http = reglages_domaine({"HTTPS": "False"})
        self.assertEqual(http["SESSION_COOKIE_NAME"], "mnr_session")
        self.assertEqual(http["CSRF_COOKIE_NAME"], "mnr_csrf")
        for r in (https, http):
            self.assertIsNone(r["SESSION_COOKIE_DOMAIN"])
            self.assertIsNone(r["CSRF_COOKIE_DOMAIN"])
            self.assertIsNone(r["LANGUAGE_COOKIE_DOMAIN"])


@override_settings(ROOT_URLCONF=__name__, ALLOWED_HOSTS=["testserver"])
class EnTetesSetCookieTests(TestCase):
    def verifier(self, https):
        reglages = {
            cle: valeur for cle, valeur in reglages_domaine({"HTTPS": str(https)}).items()
            if "COOKIE" in cle
        }
        with self.settings(**reglages):
            reponses = [
                self.client.get("/cookies/"),
                self.client.post("/langue/", {"language": "en"}),
            ]
        cookies = {}
        for reponse in reponses:
            cookies.update(reponse.cookies)
        attendus = {reglages["SESSION_COOKIE_NAME"], reglages["CSRF_COOKIE_NAME"], "mnr_langue"}
        self.assertEqual(set(cookies), attendus)
        for nom, morsel in cookies.items():
            entete = morsel.OutputString()
            self.assertNotIn("domain=", entete.lower(), nom)
            self.assertEqual(morsel["path"], "/", nom)
            self.assertEqual(bool(morsel["secure"]), https, nom)
        for nom_enduroller in ("sessionid", "csrftoken", "django_language"):
            self.assertNotIn(nom_enduroller, cookies)

    def test_https(self):
        self.verifier(https=True)

    def test_http(self):
        self.verifier(https=False)
