import datetime

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from mails.models import MailLog
from messagerie import services
from messagerie.factories import ConversationFactory
from messagerie.notifications import envoyer_notifications, nettoyer_nom

M = datetime.timedelta(minutes=1)


@override_settings(MAILS_SYNCHRONES=True, SITE_DOMAIN="meet.example",
                   SITE_URL="https://meet.example", REPLY_DOMAIN="reply.meet.example",
                   DEFAULT_FROM_EMAIL="notifications@meet.example")
class NotificationsTests(TestCase):
    def setUp(self):
        self.conversation = ConversationFactory()  # premier message de l'equipier
        self.equipe = self.conversation.participants.get(role="equipe")
        self.equipier = self.conversation.participants.get(role="equipier")

    def envoyer(self, quand=None):
        with self.captureOnCommitCallbacks(execute=True):
            return envoyer_notifications(quand)

    def test_entetes_et_corps(self):
        self.assertEqual(self.envoyer(), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.equipe.user.email])
        pseudo = self.conversation.profil_equipier.pseudo
        self.assertIn(f"{pseudo} via Meet and Roll", message.extra_headers["From"])
        self.assertEqual(message.reply_to,
                         [f"r+{self.equipe.jeton_reponse}@reply.meet.example"])
        self.assertEqual(message.subject,
                         f"{pseudo} · {self.conversation.course.nom} · Meet and Roll")
        racine = f"<conv.{self.conversation.pk}.{self.equipe.pk}@meet.example>"
        self.assertEqual(message.extra_headers["In-Reply-To"], racine)
        self.assertEqual(message.extra_headers["Auto-Submitted"], "auto-generated")
        self.assertEqual(message.extra_headers["X-Meetnroll-Type"], "notification-message")
        self.assertTrue(message.extra_headers["Message-ID"].startswith("<notif."))
        self.assertIn("Bonjour !", message.body)
        self.assertIn("—— Répondez au-dessus de cette ligne ——", message.body)
        self.assertIn(f"https://meet.example/moi/messages/{self.conversation.pk}", message.body)
        self.assertNotIn(self.equipier.user.email, message.body)
        html = message.alternatives[0][0]
        self.assertNotIn("<img", html)
        self.assertEqual(MailLog.objects.get().type, "notification_message")

    def test_regroupement_et_idempotence(self):
        maintenant = timezone.now()
        self.assertEqual(self.envoyer(maintenant), 1)
        self.assertEqual(self.envoyer(maintenant), 0)
        services.envoyer_message(self.equipier.user, self.conversation, "Deux")
        services.envoyer_message(self.equipier.user, self.conversation, "Trois")
        self.assertEqual(self.envoyer(maintenant + 5 * M), 0)  # regroupement de 10 minutes
        self.assertEqual(self.envoyer(maintenant + 11 * M), 1)
        corps = mail.outbox[-1].body
        self.assertIn("Deux", corps)
        self.assertIn("Trois", corps)
        self.assertIn("Historique récent", corps)
        self.assertEqual(len(mail.outbox), 2)

    def test_message_lu_sur_le_site_non_notifie(self):
        services.marquer_lu(self.equipe.user, self.conversation)
        self.assertEqual(self.envoyer(), 0)

    def test_lecture_seule_et_refusee(self):
        from meetnroll.tests_outils import date_figee
        with date_figee(self.conversation.course.date_course + datetime.timedelta(days=1)):
            self.assertEqual(self.envoyer(), 0)
        with self.captureOnCommitCallbacks(execute=True):
            services.refuser(self.equipe.user, self.conversation)
        mail.outbox.clear()
        self.assertEqual(self.envoyer(), 0)

    def test_compte_inactif(self):
        self.equipe.user.is_active = False
        self.equipe.user.save()
        self.assertEqual(self.envoyer(), 0)

    def test_nettoyer_nom(self):
        self.assertEqual(nettoyer_nom('Les "Rouleurs"\r\nBcc: x@y.z'), "Les Rouleurs Bcc: x@y.z")
        self.assertEqual(len(nettoyer_nom("x" * 200)), 60)


@override_settings(MAILS_SYNCHRONES=True)
class EvenementsTests(TestCase):
    def setUp(self):
        self.conversation = ConversationFactory()
        self.equipe = self.conversation.profil_equipe.responsable
        self.equipier = self.conversation.profil_equipier.user

    def agir(self, fonction, user):
        with self.captureOnCommitCallbacks(execute=True):
            fonction(user, self.conversation)

    def test_proposition_puis_conclusion(self):
        self.agir(services.accepter, self.equipe)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.equipier.email])
        self.assertIn("vous propose de rejoindre l'équipe", mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].extra_headers["X-Meetnroll-Type"],
                         "acceptation-proposee")
        self.agir(services.accepter, self.equipier)
        conclues = [m for m in mail.outbox if "Vous faites équipe" in m.subject]
        self.assertEqual(sorted(m.to[0] for m in conclues),
                         sorted([self.equipe.email, self.equipier.email]))

    def test_proposition_de_l_equipier(self):
        self.agir(services.accepter, self.equipier)
        self.assertIn("souhaite rejoindre", mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].to, [self.equipe.email])

    def test_refus_neutre_a_l_autre_partie(self):
        self.agir(services.refuser, self.equipier)
        self.assertEqual([m.to for m in mail.outbox], [[self.equipe.email]])
        self.assertIn("Conversation close", mail.outbox[0].subject)
        self.assertNotIn("refus", mail.outbox[0].body.lower())

    def test_acceptation_annulee(self):
        from annonces.factories import AnnonceEquipeFactory, ProfilEquipeFactory
        autre_equipe = ProfilEquipeFactory()
        AnnonceEquipeFactory(course=self.conversation.course, profil=autre_equipe)
        autre = services.ouvrir_conversation(
            self.equipier, self.conversation.course, autre_equipe,
            self.conversation.profil_equipier, "equipier_vers_equipe", "Bonjour")
        self.agir(lambda u, c: services.accepter(u, autre), self.equipier)
        self.agir(services.accepter, self.equipier)
        mail.outbox.clear()
        self.agir(services.accepter, self.equipe)
        retirees = [m for m in mail.outbox if "Proposition retirée" in m.subject]
        self.assertEqual([m.to for m in retirees], [[autre_equipe.responsable.email]])
        self.assertIn("a rejoint une autre équipe", retirees[0].body)
