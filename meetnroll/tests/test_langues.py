from django.test import TestCase


class LanguesTests(TestCase):
    def test_lang_dans_l_adresse(self):
        html = self.client.get("/?lang=de").content.decode()
        self.assertIn('<html lang="de">', html)
        self.assertIn('<meta property="og:locale" content="de_DE">', html)
        self.assertIn('hreflang="it"', html)
        self.assertIn('hreflang="x-default"', html)

    def test_langue_inconnue_ignoree(self):
        html = self.client.get("/?lang=xx", HTTP_ACCEPT_LANGUAGE="fr").content.decode()
        self.assertIn('<html lang="fr">', html)

    def test_pas_de_hreflang_sur_une_page_noindex(self):
        html = self.client.get("/connexion").content.decode()
        if 'name="robots"' in html:
            self.assertNotIn("hreflang", html)

    def test_langue_du_compte(self):
        from comptes.factories import UserFactory

        user = UserFactory(verifie=True)
        self.client.force_login(user)
        reponse = self.client.patch("/api/v1/moi", {"langue": "it"},
                                    content_type="application/json")
        self.assertEqual(reponse.json()["langue"], "it")
