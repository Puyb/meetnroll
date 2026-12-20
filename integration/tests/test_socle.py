import json
from pathlib import Path
from unittest import mock

from django.core import signing
from django.test import SimpleTestCase, TestCase, override_settings

from integration.models import AppelIntegration
from integration.signature import JetonInvalide, signer, verifier

VECTEURS = json.loads((Path(__file__).parents[1] / "vecteurs_signature.json").read_text())
ACTIVE = {"ENDUROLLER_URL": "https://enduroller.test", "INTEGRATION_SECRET": "s" * 40,
          "INTEGRATION_API_KEY": "cle-de-test", "INTEGRATION_SECRET_ANCIENS": []}


class SignatureTests(SimpleTestCase):
    def test_vecteurs_partages(self):
        for v in VECTEURS["vecteurs"]:
            charge = {k: x for k, x in v["payload"].items() if k != "v"}
            with mock.patch("django.core.signing.time.time", return_value=v["horodatage"]):
                self.assertEqual(signer(v["usage"], charge, secret=v["secret"]), v["jeton"])
                self.assertEqual(verifier(v["usage"], v["jeton"], secret=v["secret"],
                                          anciens=[]), v["payload"])

    @override_settings(**ACTIVE)
    def test_usage_expiration_et_rotation(self):
        jeton = signer("prefill-equipe", {"equipe": 1})
        self.assertEqual(verifier("prefill-equipe", jeton)["equipe"], 1)
        with self.assertRaises(JetonInvalide):
            verifier("transfert-equipier", jeton)  # autre usage, autre sel
        with self.assertRaises(JetonInvalide):
            verifier("prefill-equipe", jeton + "x")
        with mock.patch("django.core.signing.time.time",
                        return_value=signing.time.time() + 31 * 86400):
            with self.assertRaises(JetonInvalide):
                verifier("prefill-equipe", jeton)
        # Rotation : un jeton signe avec l'ancien secret reste accepte
        ancien = signer("prefill-equipe", {"equipe": 2}, secret="a" * 40)
        with self.settings(INTEGRATION_SECRET_ANCIENS=["a" * 40]):
            self.assertEqual(verifier("prefill-equipe", ancien)["equipe"], 2)
        with self.assertRaises(JetonInvalide):
            verifier("prefill-equipe", ancien)


class ApiTests(TestCase):
    def test_inactive_404_sans_journal(self):
        self.assertEqual(self.client.get("/api/v1/integration/ping").status_code, 404)
        self.assertFalse(AppelIntegration.objects.exists())

    @override_settings(**ACTIVE)
    def test_cle(self):
        reponse = self.client.get("/api/v1/integration/ping")
        self.assertEqual((reponse.status_code, reponse.json()["erreur"]), (401, "cle_absente"))
        reponse = self.client.get("/api/v1/integration/ping",
                                  HTTP_AUTHORIZATION="Bearer mauvaise")
        self.assertEqual((reponse.status_code, reponse.json()["erreur"]), (401, "cle_invalide"))
        reponse = self.client.get("/api/v1/integration/ping",
                                  HTTP_AUTHORIZATION="Bearer cle-de-test")
        self.assertEqual(reponse.json(), {"ok": True})
        appels = list(AppelIntegration.objects.order_by("pk").values_list("route", "statut"))
        self.assertEqual(appels, [("/api/v1/integration/ping", 401)] * 2
                         + [("/api/v1/integration/ping", 200)])

    @override_settings(**ACTIVE, INTEGRATION_LIMITE_PAR_MINUTE=2)
    def test_limite(self):
        from django.core.cache import cache

        cache.clear()
        statuts = [self.client.get("/api/v1/integration/ping",
                                   HTTP_AUTHORIZATION="Bearer cle-de-test").status_code
                   for _i in range(3)]
        self.assertEqual(statuts, [200, 200, 429])
