import datetime
import io
import json
from unittest import mock

from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipierFactory,
)
from comptes.factories import UserFactory
from courses.factories import CourseFactory
from messagerie.factories import ConversationFactory
from messagerie.models import Conversation
from moderation import limites, turnstile


class LimitesTests(TestCase):
    def test_trois_annonces_par_jour(self):
        profil = ProfilEquipierFactory()
        user = profil.user
        user.date_joined = timezone.now() - datetime.timedelta(days=10)
        for _ in range(2):
            AnnonceEquipierFactory(profil=profil)
        AnnonceEquipeFactory(profil__responsable=user)
        with self.assertRaises(limites.LimiteAtteinte) as contexte:
            limites.verifier(user, "annonce")
        self.assertEqual(contexte.exception.limite, 3)
        self.assertIsNotNone(contexte.exception.reessayer_apres)

    def test_fenetre_glissante(self):
        profil = ProfilEquipierFactory()
        for _ in range(3):
            AnnonceEquipierFactory(profil=profil)
        type(profil.annonces.first()).objects.update(
            cree_le=timezone.now() - datetime.timedelta(hours=25))
        limites.verifier(profil.user, "annonce")  # sorties de la fenetre

    def test_conversations_compte_recent_et_ancien(self):
        conversation = ConversationFactory()
        user = conversation.initiateur
        for _ in range(2):
            ConversationFactory(initiateur=user)
        with self.assertRaises(limites.LimiteAtteinte):  # compte recent : 3
            limites.verifier(user, "nouvelle_conversation")
        user.date_joined = timezone.now() - datetime.timedelta(days=3)
        limites.verifier(user, "nouvelle_conversation")  # ancien : 10
        self.assertEqual(limites.limite(user, "nouvelle_conversation"), 10)

    def test_superuser_exempte(self):
        profil = ProfilEquipierFactory(user=UserFactory(is_superuser=True, verifie=True))
        for _ in range(4):
            AnnonceEquipierFactory(profil=profil)
        limites.verifier(profil.user, "annonce")

    def test_messages_en_attente_comptes(self):
        from messagerie.models import MessageEnAttente
        conversation = ConversationFactory()
        user = UserFactory()
        for _ in range(3):
            MessageEnAttente.objects.create(
                expediteur=user, course=conversation.course,
                profil_equipe=conversation.profil_equipe,
                profil_equipier=conversation.profil_equipier, sens="equipier_vers_equipe",
                corps="x")
        with self.assertRaises(limites.LimiteAtteinte):
            limites.verifier(user, "nouvelle_conversation")


class ApiLimitesTests(TestCase):
    def test_429_a_la_quatrieme_annonce(self):
        profil = ProfilEquipierFactory()
        self.client.force_login(profil.user)
        for i in range(4):
            course = CourseFactory()
            reponse = self.client.post(f"/api/v1/courses/{course.uid}/annonces-equipiers",
                                       {"objectif": "fun"}, content_type="application/json")
        self.assertEqual(reponse.status_code, 429)
        donnees = reponse.json()
        self.assertEqual((donnees["code"], donnees["action"], donnees["limite"]),
                         ("limite_atteinte", "annonce", 3))
        self.assertIsNotNone(donnees["reessayer_apres"])

    def test_messages_d_une_conversation_existante_jamais_limites(self):
        conversation = ConversationFactory()
        self.client.force_login(conversation.initiateur)
        with mock.patch("moderation.limites.verifier",
                        side_effect=limites.LimiteAtteinte("nouvelle_conversation")):
            reponse = self.client.post(
                f"/api/v1/messagerie/conversations/{conversation.pk}/messages",
                {"corps": "Encore"}, content_type="application/json")
        self.assertEqual(reponse.status_code, 201)
        self.assertEqual(Conversation.objects.count(), 1)


class TurnstileTests(TestCase):
    def test_secret_vide_accepte(self):
        self.assertTrue(turnstile.verifier_jeton(""))

    @override_settings(TURNSTILE_SECRET="secret")
    def test_verification(self):
        def reponse(succes):
            objet = mock.MagicMock()
            objet.__enter__.return_value = io.BytesIO(json.dumps({"success": succes}).encode())
            return objet

        with mock.patch("urllib.request.urlopen", return_value=reponse(True)) as appel:
            self.assertTrue(turnstile.verifier_jeton("jeton", "1.2.3.4"))
        self.assertIn(b"remoteip=1.2.3.4", appel.call_args.kwargs["data"])
        self.assertEqual(appel.call_args.kwargs["timeout"], 5)
        with mock.patch("urllib.request.urlopen", return_value=reponse(False)):
            self.assertFalse(turnstile.verifier_jeton("jeton"))
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError):
            self.assertFalse(turnstile.verifier_jeton("jeton"))  # injoignable : refus
        self.assertFalse(turnstile.verifier_jeton(""))

    def test_ip_client_derriere_le_proxy(self):
        """Seule l'entree ajoutee par nginx compte : le debut de X-Forwarded-For vient du client."""
        requete = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="6.6.6.6, 5.6.7.8",
                                       REMOTE_ADDR="172.18.0.1")
        with override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=1):
            self.assertEqual(turnstile.ip_client(requete), "5.6.7.8")
        with override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=0):  # acces direct (dev)
            self.assertEqual(turnstile.ip_client(requete), "172.18.0.1")

    @override_settings(TURNSTILE_SECRET="secret", ALLAUTH_TRUSTED_PROXY_COUNT=1)
    def test_exiger_transmet_l_ip_du_proxy(self):
        requete = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="6.6.6.6, 5.6.7.8")
        with mock.patch.object(turnstile, "verifier_jeton", return_value=True) as verifier:
            turnstile.exiger(requete, "jeton")
        verifier.assert_called_once_with("jeton", "5.6.7.8")

    @override_settings(TURNSTILE_SECRET="secret")
    def test_endpoints_400_captcha_invalide(self):
        profil = ProfilEquipierFactory()
        self.client.force_login(profil.user)
        course = CourseFactory()
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError):
            reponse = self.client.post(f"/api/v1/courses/{course.uid}/annonces-equipiers",
                                       {"objectif": "fun", "turnstile_token": "x"},
                                       content_type="application/json")
        self.assertEqual((reponse.status_code, reponse.json()["code"]),
                         (400, "captcha_invalide"))
        cible = AnnonceEquipeFactory(course=course)
        self.client.logout()
        reponse = self.client.post("/api/v1/candidatures", {"donnees": json.dumps({
            "cible": {"type": "annonce_equipe", "id": cible.pk}, "message": "x"})})
        self.assertEqual(reponse.status_code, 400)

    @override_settings(TURNSTILE_SECRET="secret")
    def test_inscription(self):
        reponse = self.client.post("/_allauth/browser/v1/auth/signup", {
            "email": "robot@example.com", "majeur": True}, content_type="application/json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("turnstile", json.dumps(reponse.json()))
