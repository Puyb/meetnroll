"""Comptes sans mot de passe : inscription, verification et connexion par code (fiche 0.2)."""
import re

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings

from comptes.factories import UserFactory
from mails.models import MailLog

API = "/_allauth/browser/v1"


def code_dans(message):
    return re.search(r"^\s{4}(\S+)\s*$", message.body, re.MULTILINE).group(1)


class InscriptionTests(TestCase):
    def post(self, chemin, donnees):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"{API}{chemin}", donnees, content_type="application/json")

    def test_inscription_puis_code_sur_la_meme_page(self):
        reponse = self.post("/auth/signup", {"email": "alice@example.com", "majeur": True,
                                              "accepte_cgu": True, "langue": "en"})
        self.assertEqual(reponse.status_code, 401)
        flux = {f["id"]: f for f in reponse.json()["data"]["flows"]}
        self.assertTrue(flux["verify_email"]["is_pending"])

        user = get_user_model().objects.get(email="alice@example.com")
        self.assertFalse(user.has_usable_password())
        self.assertIsNotNone(user.majeur_certifie_le)
        self.assertEqual(user.langue, "en")

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(MailLog.objects.get().type, "compte")
        self.assertEqual(mail.outbox[0].subject, "Confirm your email address")  # langue du compte

        reponse = self.post("/auth/email/verify", {"key": code_dans(mail.outbox[0])})
        self.assertEqual(reponse.status_code, 200, reponse.json())
        self.assertTrue(reponse.json()["meta"]["is_authenticated"])
        self.assertTrue(EmailAddress.objects.get(user=user).verified)
        moi = self.client.get("/api/v1/moi").json()
        self.assertTrue(moi["email_verifie"])

    def test_inscription_sans_majorite_refusee(self):
        reponse = self.post("/auth/signup", {"email": "bob@example.com", "majeur": False,
                                            "accepte_cgu": True})
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(reponse.json()["errors"][0]["param"], "majeur")
        self.assertIn("majeures", reponse.json()["errors"][0]["message"])
        self.assertFalse(get_user_model().objects.exists())

    def test_aucun_champ_mot_de_passe_exige(self):
        reponse = self.post("/auth/signup", {"email": "carol@example.com", "majeur": True,
                                            "accepte_cgu": True})
        self.assertEqual(reponse.status_code, 401)  # inscrit, verification en attente

    def test_adresse_deja_inscrite_invitee_a_se_connecter(self):
        """Meme reponse qu'une inscription (pas d'enumeration) ; l'e-mail, dans la langue du
        compte, mene a la connexion puis a la page demandee."""
        UserFactory(email="erin@example.com", langue="en")
        reponse = self.post("/auth/signup", {
            "email": "erin@example.com", "majeur": True, "accepte_cgu": True,
            "suivant": "/courses/abc/publier/equipier"})
        self.assertEqual(reponse.status_code, 401)
        flux = {f["id"]: f for f in reponse.json()["data"]["flows"]}
        self.assertTrue(flux["verify_email"]["is_pending"])
        self.assertEqual(get_user_model().objects.count(), 1)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "You already have a Meet and Roll account")
        self.assertIn("/connexion?next=%2Fcourses%2Fabc%2Fpublier%2Fequipier",
                      mail.outbox[0].body)
        self.assertNotIn("password", mail.outbox[0].body.lower())

    def test_adresse_deja_inscrite_suivant_externe_ignore(self):
        # (une adresse par essai : allauth limite les e-mails envoyes a une meme adresse)
        for n, suivant in enumerate(("https://pirate.example/", "//pirate.example", 42)):
            UserFactory(email=f"fred{n}@example.com")
            mail.outbox.clear()
            self.post("/auth/signup", {"email": f"fred{n}@example.com", "majeur": True,
                                       "accepte_cgu": True, "suivant": suivant})
            self.assertRegex(mail.outbox[0].body, r"/connexion\s")
            self.assertNotIn("pirate", mail.outbox[0].body)


class ConnexionParCodeTests(TestCase):
    def setUp(self):
        self.user = UserFactory(email="dan@example.com")
        EmailAddress.objects.create(user=self.user, email=self.user.email, primary=True,
                                    verified=True)

    def post(self, chemin, donnees):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"{API}{chemin}", donnees, content_type="application/json")

    def test_connexion_par_code(self):
        reponse = self.post("/auth/code/request", {"email": "dan@example.com"})
        self.assertEqual(reponse.status_code, 401)
        flux = {f["id"]: f for f in reponse.json()["data"]["flows"]}
        self.assertTrue(flux["login_by_code"]["is_pending"])
        self.assertEqual(mail.outbox[0].subject, "Votre code de connexion Meet and Roll")

        reponse = self.post("/auth/code/confirm", {"code": code_dans(mail.outbox[0])})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/moi").json()["email"], "dan@example.com")

    def test_adresse_inconnue_invitee_a_s_inscrire(self):
        reponse = self.post("/auth/code/request", {"email": "zoe@example.com",
                                                    "suivant": "/courses/abc/publier/equipe"})
        self.assertEqual(reponse.status_code, 401)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/inscription?next=%2Fcourses%2Fabc%2Fpublier%2Fequipe",
                      mail.outbox[0].body)

    def test_mauvais_code(self):
        self.post("/auth/code/request", {"email": "dan@example.com"})
        reponse = self.post("/auth/code/confirm", {"code": "XXXXXX"})
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(self.client.get("/api/v1/moi").status_code, 401)

    def test_session_et_deconnexion(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(f"{API}/auth/session").status_code, 200)
        self.assertEqual(self.client.delete(f"{API}/auth/session").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/moi").status_code, 401)

    def test_langue_des_emails(self):
        self.client.force_login(self.user)
        reponse = self.client.patch("/api/v1/moi", {"langue": "en"},
                                    content_type="application/json")
        self.assertEqual(reponse.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.langue, "en")
        reponse = self.client.patch("/api/v1/moi", {"langue": "xx"},
                                    content_type="application/json")
        self.assertEqual(reponse.status_code, 422)


@override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=1)
class LimitesParIpTests(TestCase):
    """Derriere nginx, la limite de demandes de code compte par IP du client, pas pour le proxy
    entier, et un X-Forwarded-For falsifie n'y echappe pas (revue du 22/12/2026, point 6)."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def demander_code(self, n, xff):
        return self.client.post(f"{API}/auth/code/request", {"email": f"u{n}@example.com"},
                                content_type="application/json", REMOTE_ADDR="172.18.0.1",
                                HTTP_X_FORWARDED_FOR=xff)

    def test_limite_par_client(self):
        for n in range(20):  # request_login_code : 20/m/ip par defaut
            reponse = self.demander_code(n, f"10.0.0.{n}, 5.6.7.8")
            self.assertEqual(reponse.status_code, 401)
        reponse = self.demander_code(20, "10.0.0.99, 5.6.7.8")
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(reponse.json()["errors"][0]["code"], "too_many_login_attempts")
        self.assertEqual(self.demander_code(21, "1.2.3.4").status_code, 401)


class AucunMotDePasseTests(TestCase):
    def test_endpoints_mot_de_passe_404(self):
        for client in ("browser", "app"):
            for chemin in ("auth/login", "auth/reauthenticate", "auth/password/request",
                           "auth/password/reset", "account/password/change"):
                reponse = self.client.post(f"/_allauth/{client}/v1/{chemin}",
                                           {"email": "a@example.com", "password": "x"},
                                           content_type="application/json")
                self.assertEqual(reponse.status_code, 404, f"{client} {chemin}")

    def test_adresse_e_mail_non_modifiable(self):
        """Revue de code du 22/12/2026, point 11 : l'adresse d'un compte ne se change pas."""
        user = UserFactory(email="gil@example.com", verifie=True)
        self.client.force_login(user)
        for client in ("browser", "app"):
            for methode in ("get", "post", "put", "patch", "delete"):
                reponse = getattr(self.client, methode)(
                    f"/_allauth/{client}/v1/account/email", {"email": "autre@example.com"},
                    content_type="application/json")
                self.assertEqual(reponse.status_code, 404, f"{client} {methode}")
        user.refresh_from_db()
        self.assertEqual(user.email, "gil@example.com")
        self.assertEqual(list(EmailAddress.objects.values_list("email", flat=True)),
                         ["gil@example.com"])
        self.assertEqual(mail.outbox, [])

    def test_createsuperuser_sans_mot_de_passe(self):
        from django.core.management import call_command

        call_command("createsuperuser", email="admin@example.com", interactive=False,
                     stdout=open("/dev/null", "w"))
        user = get_user_model().objects.get(email="admin@example.com")
        self.assertTrue(user.is_superuser)
        self.assertFalse(user.has_usable_password())
        # Sans adresse verifiee, la connexion par code s'arrete sur l'etape « verifier
        # l'e-mail » (arrive avec le createsuperuser de Django, qui masquait le notre).
        self.assertTrue(EmailAddress.objects.filter(
            user=user, email="admin@example.com", verified=True, primary=True).exists())

    def test_createsuperuser_est_celui_de_comptes(self):
        from django.core.management import get_commands

        self.assertEqual(get_commands()["createsuperuser"], "comptes")


class AdminTests(TestCase):
    def test_admin_redirige_vers_la_connexion_par_code(self):
        reponse = self.client.get("/admin/")
        self.assertEqual(reponse.status_code, 302)
        reponse = self.client.get(reponse["Location"])
        self.assertRedirects(reponse, "/connexion?next=%2Fadmin%2F", fetch_redirect_response=False)

    def test_staff_connecte_par_code_accede_a_l_admin(self):
        staff = UserFactory(is_staff=True, is_superuser=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertRedirects(self.client.get("/admin/login/?next=/admin/mails/"),
                             "/admin/mails/", fetch_redirect_response=False)

    def test_redirection_externe_refusee(self):
        reponse = self.client.get("/admin/login/?next=https://pirate.example/")
        self.assertEqual(reponse["Location"], "/connexion?next=%2Fadmin%2F")



class CguTests(TestCase):
    def test_cgu_obligatoires_et_enregistrees(self):
        from django.conf import settings
        reponse = self.client.post("/_allauth/browser/v1/auth/signup", {
            "email": "dan@example.com", "majeur": True}, content_type="application/json")
        self.assertEqual(reponse.json()["errors"][0]["param"], "accepte_cgu")
        self.client.post("/_allauth/browser/v1/auth/signup", {
            "email": "dan@example.com", "majeur": True, "accepte_cgu": True},
            content_type="application/json")
        user = get_user_model().objects.get(email="dan@example.com")
        self.assertEqual(user.cgu_version, settings.CGU_VERSION)
        self.assertIsNotNone(user.cgu_acceptees_le)

    def test_nouvelle_version(self):
        user = UserFactory(verifie=True)
        self.client.force_login(user)
        self.assertTrue(self.client.get("/api/v1/moi").json()["cgu_a_accepter"])
        reponse = self.client.post("/api/v1/moi/cgu")
        self.assertFalse(reponse.json()["cgu_a_accepter"])
