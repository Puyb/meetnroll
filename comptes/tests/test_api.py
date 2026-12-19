from django.test import Client, TestCase, override_settings
from django.urls import path
from ninja import NinjaAPI, Schema

from comptes.factories import UserFactory
from comptes.schemas import MoiOut
from meetnroll.api import api
from meetnroll.api_outils import erreur_champ, public, session


class EchoIn(Schema):
    texte: str


api_de_test = NinjaAPI(urls_namespace="api_de_test", auth=public)


@api_de_test.post("/echo")
def echo(request, donnees: EchoIn):
    if donnees.texte == "interdit":
        raise erreur_champ("texte", "Texte interdit")
    return {"texte": donnees.texte}


@api_de_test.post("/prive", auth=session)
def prive(request):
    return {"ok": True}


urlpatterns = [path("api-test/", api_de_test.urls), path("api/v1/", api.urls)]


class ApiTests(TestCase):
    def test_sante(self):
        reponse = self.client.get("/api/v1/sante")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json(), {"ok": True})

    def test_moi_sans_session(self):
        self.assertEqual(self.client.get("/api/v1/moi").status_code, 401)

    def test_moi_avec_session(self):
        user = UserFactory(email="alice@example.com")
        self.client.force_login(user)
        reponse = self.client.get("/api/v1/moi")
        self.assertEqual(reponse.status_code, 200)
        donnees = reponse.json()
        self.assertEqual(donnees["id"], user.pk)
        self.assertEqual(donnees["email"], "alice@example.com")
        self.assertFalse(donnees["email_verifie"])
        self.assertEqual(donnees["langue"], "fr")
        self.assertFalse(donnees["est_admin"])

    @override_settings(DEBUG=False)
    def test_docs_masquee_hors_debug(self):
        self.assertEqual(self.client.get("/api/v1/docs").status_code, 404)

    @override_settings(DEBUG=True)
    def test_docs_en_debug(self):
        self.assertEqual(self.client.get("/api/v1/docs").status_code, 200)

    def test_schema_openapi(self):
        reponse = self.client.get("/api/v1/openapi.json")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("/api/v1/moi", reponse.json()["paths"])

    def test_moi_jamais_sur_une_route_publique(self):
        """Garde-fou (generalise en 2.3 bis) : MoiOut contient l'e-mail du compte."""
        for _prefixe, routeur in api._routers:
            for chemin, operations in routeur.path_operations.items():
                for operation in operations.operations:
                    reponses = operation.response_models.values()
                    utilise_moi = any(
                        getattr(modele, "__annotations__", {}).get("response") is MoiOut
                        for modele in reponses
                    )
                    if utilise_moi:
                        self.assertEqual(operation.auth_callbacks, [session], chemin)


@override_settings(ROOT_URLCONF=__name__)
class CsrfTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def jeton(self):
        from django.conf import settings

        self.client.get("/api/v1/sante")  # aucune route ne pose le cookie : on le cree
        from django.middleware.csrf import _get_new_csrf_string

        jeton = _get_new_csrf_string()
        self.client.cookies[settings.CSRF_COOKIE_NAME] = jeton
        return jeton

    def test_post_anonyme_sans_csrf_refuse(self):
        reponse = self.client.post(
            "/api-test/echo", {"texte": "a"}, content_type="application/json"
        )
        self.assertEqual(reponse.status_code, 403)

    def test_post_anonyme_avec_csrf(self):
        jeton = self.jeton()
        reponse = self.client.post("/api-test/echo", {"texte": "a"},
                                   content_type="application/json", HTTP_X_CSRFTOKEN=jeton)
        self.assertEqual(reponse.status_code, 200)

    def test_post_connecte_sans_csrf_refuse(self):
        self.client.force_login(UserFactory())
        reponse = self.client.post("/api-test/prive")
        self.assertEqual(reponse.status_code, 403)

    def test_erreur_champ(self):
        jeton = self.jeton()
        reponse = self.client.post("/api-test/echo", {"texte": "interdit"},
                                   content_type="application/json", HTTP_X_CSRFTOKEN=jeton)
        self.assertEqual(reponse.status_code, 422)
        self.assertEqual(
            reponse.json()["detail"],
            [{"loc": ["body", "texte"], "msg": "Texte interdit", "type": "value_error"}],
        )
