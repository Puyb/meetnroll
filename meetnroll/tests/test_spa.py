import json
import re

from django.test import TestCase, override_settings

from meetnroll import meta as module_meta
from meetnroll.meta import Meta, enregistrer_meta


@override_settings(SITE_URL="https://meet.example")
class SpaTests(TestCase):
    def setUp(self):
        self._registre = list(module_meta._registre)
        self.addCleanup(self._restaurer)

    def _restaurer(self):
        module_meta._registre[:] = self._registre

    def config(self, reponse):
        bloc = re.search(
            r'<script id="mnr-config" type="application/json">(.*?)</script>',
            reponse.content.decode(),
        )
        return json.loads(bloc.group(1))

    def test_route_quelconque_sert_la_spa(self):
        for chemin in ("/", "/courses/xyz", "/une/route/inconnue"):
            reponse = self.client.get(chemin)
            self.assertEqual(reponse.status_code, 200, chemin)
            self.assertTemplateUsed(reponse, "spa.html")
            self.assertContains(reponse, '<div id="app"></div>', html=False)

    def test_valeurs_par_defaut(self):
        reponse = self.client.get("/page/sans/meta")
        contenu = reponse.content.decode()
        self.assertIn("<title>Meet and Roll</title>", contenu)
        self.assertIn('<meta property="og:title" content="Meet and Roll">', contenu)
        self.assertIn('<meta property="og:url" content="https://meet.example/page/sans/meta">',
                      contenu)
        self.assertNotIn('name="robots"', contenu)
        self.assertNotIn("og:image", contenu)

    def test_registre_des_balises_meta(self):
        @enregistrer_meta(r"^/essai/(?P<uid>[\w-]+)/?$")
        def meta_essai(request, uid):
            if uid == "absent":
                return None
            return Meta(titre=f"Course {uid}", description="Une description",
                        image="/media/logo.png", robots="noindex")

        contenu = self.client.get("/essai/24h-du-mans").content.decode()
        self.assertIn("<title>Course 24h-du-mans</title>", contenu)
        self.assertIn('<meta property="og:description" content="Une description">', contenu)
        self.assertIn('<meta property="og:image" content="https://meet.example/media/logo.png">',
                      contenu)
        self.assertIn('<meta name="robots" content="noindex">', contenu)
        self.assertIn('content="summary_large_image"', contenu)
        # None : valeurs par defaut du site
        self.assertIn("<title>Meet and Roll</title>",
                      self.client.get("/essai/absent").content.decode())

    def test_config_et_cookie_csrf(self):
        from django.conf import settings

        reponse = self.client.get("/")
        self.assertEqual(self.config(reponse)["csrfCookieName"], settings.CSRF_COOKIE_NAME)
        self.assertIn(settings.CSRF_COOKIE_NAME, reponse.cookies)

    def test_langue(self):
        reponse = self.client.get("/", HTTP_ACCEPT_LANGUAGE="en")
        self.assertContains(reponse, '<html lang="en">')
        self.assertEqual(self.config(reponse)["langue"], "en")

    def test_prefixes_reserves(self):
        self.assertEqual(self.client.get("/api/v1/inexistant").status_code, 404)
        self.assertTemplateNotUsed(self.client.get("/api/v1/inexistant"), "spa.html")
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertTemplateNotUsed(self.client.get("/static/x.js"), "spa.html")
        self.assertTemplateNotUsed(self.client.get("/media/x.png"), "spa.html")
        # un chemin qui commence seulement par un prefixe reserve reste une route de la SPA
        self.assertTemplateUsed(self.client.get("/administration"), "spa.html")
