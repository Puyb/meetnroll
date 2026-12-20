import json

from django.core import mail
from django.test import TestCase, override_settings

from annonces.factories import AnnonceEquipeFactory
from courses.factories import CourseFactory
from integration.tests.test_socle import ACTIVE

CLE = {"HTTP_AUTHORIZATION": "Bearer cle-de-test"}
URL = "/api/v1/integration/equipes/6hdeparis/2027/17"


@override_settings(**ACTIVE, MAILS_SYNCHRONES=True)
class EquipeModifieeTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(enduroller_key="6hdeparis/2027")
        self.annonce = AnnonceEquipeFactory(
            course=self.course, places=3, enduroller_equipe="17",
            enduroller_nombre_au_lien=3, enduroller_places_au_lien=3)

    def post(self, nombre, h, f, url=URL):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(url, json.dumps(
                {"nombre": nombre, "composition_h": h, "composition_f": f, "categorie": "MIX"}),
                content_type="application/json", **CLE)

    def test_ajout_d_equipiers(self):
        reponse = self.post(4, 3, 1)
        self.assertEqual(reponse.json(), {"places": 2, "statut": "active"})
        self.annonce.refresh_from_db()
        self.assertEqual((self.annonce.places, self.annonce.composition_h,
                          self.annonce.composition_f), (2, 3, 1))

    def test_retrait_rend_des_places(self):
        self.assertEqual(self.post(2, 1, 1).json()["places"], 4)

    def test_complete_passe_pourvue_et_previent(self):
        mail.outbox.clear()
        reponse = self.post(6, 3, 3)
        self.assertEqual(reponse.json(), {"places": 0, "statut": "pourvue"})
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.statut, "pourvue")
        self.assertEqual(mail.outbox[-1].to, [self.annonce.profil.responsable.email])
        self.assertIn("rouvrir", mail.outbox[-1].body)

    def test_annonce_introuvable_404_sans_effet(self):
        reponse = self.post(4, 3, 1, url="/api/v1/integration/equipes/6hdeparis/2027/99")
        self.assertEqual((reponse.status_code, reponse.json()["erreur"]),
                         (404, "annonce_introuvable"))
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.places, 3)

    def test_sans_cle_401(self):
        reponse = self.client.post(URL, "{}", content_type="application/json")
        self.assertEqual(reponse.status_code, 401)
