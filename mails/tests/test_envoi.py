import smtplib
from pathlib import Path
from unittest import mock

from django.core import mail
from django.db import transaction
from django.test import TestCase, override_settings

from comptes.factories import UserFactory
from mails import envoyer
from mails.consumers import MailConsumer
from mails.envoi import construire, expedier
from mails.models import MailLog

GABARITS_DE_TEST = Path(__file__).parent / "templates"


def reglages_gabarits():
    from django.conf import settings

    templates = [dict(t) for t in settings.TEMPLATES]
    templates[0] = {**templates[0], "DIRS": [GABARITS_DE_TEST, *templates[0]["DIRS"]]}
    return templates


@override_settings(
    MAILS_SYNCHRONES=True,
    SITE_DOMAIN="meet.example",
    SITE_URL="https://meet.example",
    DEFAULT_FROM_EMAIL="notifications@meet.example",
)
class EnvoyerTests(TestCase):
    def setUp(self):
        self.reglages = self.settings(TEMPLATES=reglages_gabarits())
        self.reglages.enable()
        self.addCleanup(self.reglages.disable)

    def envoyer(self, **kwargs):
        parametres = {
            "destinataire": "alice@example.com",
            "sujet": "Un sujet",
            "gabarit": "test_exemple",
            "contexte": {"prenom": "Alice"},
            "type": "test",
        }
        parametres.update(kwargs)
        with self.captureOnCommitCallbacks(execute=True):
            return envoyer(**parametres)

    def test_texte_html_et_maillog(self):
        user = UserFactory()
        maillog = self.envoyer(utilisateur=user)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["alice@example.com"])
        self.assertEqual(message.subject, "Un sujet")
        self.assertIn("Bonjour Alice !", message.body)
        self.assertIn("https://meet.example", message.body)
        html, type_mime = message.alternatives[0]
        self.assertEqual(type_mime, "text/html")
        self.assertIn("Bonjour Alice !", html)
        maillog.refresh_from_db()
        self.assertEqual(maillog.statut, MailLog.Statut.ENVOYE)
        self.assertIsNotNone(maillog.envoye_le)
        self.assertEqual(maillog.utilisateur, user)
        self.assertTrue(maillog.message_id.endswith("@meet.example"))
        self.assertEqual(message.extra_headers["Message-ID"], f"<{maillog.message_id}>")

    def test_texte_seul(self):
        self.envoyer(gabarit="test_texte_seul")
        self.assertEqual(mail.outbox[0].alternatives, [])

    def test_sujet_du_gabarit(self):
        maillog = self.envoyer(gabarit="test_sujet")
        self.assertEqual(mail.outbox[0].subject, "Sujet du gabarit")
        self.assertEqual(maillog.sujet, "Sujet du gabarit")

    def test_langue_anglaise(self):
        self.envoyer(langue="en", gabarit="test_sujet")
        self.assertEqual(mail.outbox[0].subject, "Template subject")
        self.assertIn("Brought to you by 24h Rollers", mail.outbox[0].body)
        self.envoyer(langue="en")
        self.assertIn("Hello Alice!", mail.outbox[1].body)

    def test_entetes_et_enveloppe(self):
        self.envoyer(
            nom_expediteur="Les Rouleurs via Meet and Roll",
            reply_to=["r+jeton@reply.meet.example"],
            entetes={
                "References": "<conv.1.2@meet.example>",
                "In-Reply-To": "<conv.1.2@meet.example>",
                "List-Unsubscribe": "<https://meet.example/desinscription/x>",
            },
            enveloppe="bounce+12@reply.meet.example",
        )
        message = mail.outbox[0]
        self.assertEqual(message.from_email, "bounce+12@reply.meet.example")
        self.assertEqual(message.reply_to, ["r+jeton@reply.meet.example"])
        brut = message.message()
        self.assertEqual(
            brut["From"], "Les Rouleurs via Meet and Roll <notifications@meet.example>"
        )
        self.assertEqual(brut["Reply-To"], "r+jeton@reply.meet.example")
        self.assertEqual(brut["References"], "<conv.1.2@meet.example>")
        self.assertEqual(brut["In-Reply-To"], "<conv.1.2@meet.example>")
        self.assertEqual(brut["List-Unsubscribe"], "<https://meet.example/desinscription/x>")
        self.assertEqual(brut["Auto-Submitted"], "auto-generated")

    def test_enveloppe_par_defaut(self):
        # VERP (fiche 3.5) : l'enveloppe rattache un eventuel bounce a son MailLog.
        from django.conf import settings
        maillog = self.envoyer()
        self.assertEqual(mail.outbox[0].from_email,
                         f"bounce+{maillog.pk}@{settings.REPLY_DOMAIN}")
        self.assertEqual(
            mail.outbox[0].message()["From"], "Meet and Roll <notifications@meet.example>"
        )

    def test_non_automatique(self):
        self.envoyer(automatique=False)
        self.assertIsNone(mail.outbox[0].message()["Auto-Submitted"])

    def test_aucun_corps_stocke(self):
        self.envoyer()
        champs = {f.name for f in MailLog._meta.get_fields()}
        self.assertFalse({"corps", "message", "texte", "html", "body"} & champs)

    def test_transaction_annulee(self):
        class Annulation(Exception):
            pass

        with self.captureOnCommitCallbacks(execute=True) as rappels:
            try:
                with transaction.atomic():
                    envoyer(destinataire="a@example.com", sujet="x", gabarit="test_exemple",
                            contexte={"prenom": "A"}, type="test")
                    raise Annulation
            except Annulation:
                pass
        self.assertEqual(rappels, [])
        self.assertEqual(mail.outbox, [])
        self.assertFalse(MailLog.objects.exists())

    def test_envoi_differe_jusquau_commit(self):
        with self.captureOnCommitCallbacks(execute=False) as rappels:
            envoyer(destinataire="a@example.com", sujet="x", gabarit="test_exemple",
                    contexte={"prenom": "A"}, type="test")
        self.assertEqual(len(rappels), 1)
        self.assertEqual(mail.outbox, [])

    def test_destinataire_refuse(self):
        erreur = smtplib.SMTPRecipientsRefused({"alice@example.com": (550, b"User unknown")})
        with mock.patch("django.core.mail.EmailMultiAlternatives.send", side_effect=erreur), \
                self.assertLogs("mails.envoi", "ERROR"):
            maillog = self.envoyer()
        maillog.refresh_from_db()
        self.assertEqual(maillog.statut, MailLog.Statut.ERREUR)
        self.assertIn("550", maillog.erreur)

    def test_autre_erreur(self):
        with mock.patch("django.core.mail.EmailMultiAlternatives.send",
                        side_effect=ConnectionRefusedError("refus")), \
                self.assertLogs("mails.envoi", "ERROR"):
            maillog = self.envoyer()
        maillog.refresh_from_db()
        self.assertEqual(maillog.statut, MailLog.Statut.ERREUR)
        self.assertIn("ConnectionRefusedError", maillog.erreur)

    @override_settings(MAILS_SYNCHRONES=False)
    def test_publication_sur_le_canal(self):
        with mock.patch("mails.envoi.get_channel_layer") as couche:
            envoi_canal = mock.AsyncMock()
            couche.return_value.send = envoi_canal
            self.envoyer()
        canal, message = envoi_canal.call_args.args
        self.assertEqual(canal, "mail")
        self.assertEqual(message["type"], "send.mail")
        self.assertEqual(mail.outbox, [])


@override_settings(DEFAULT_FROM_EMAIL="notifications@meet.example")
class ConsommateurTests(TestCase):
    def message(self, maillog):
        return {
            "type": "send.mail",
            "maillog_id": maillog.pk,
            "destinataire": "bob@example.com",
            "sujet": "Sujet",
            "texte": "Corps",
            "html": None,
            "nom_expediteur": "Meet and Roll",
            "reply_to": [],
            "entetes": {},
            "message_id": maillog.message_id,
            "enveloppe": None,
        }

    def test_consommateur(self):
        maillog = MailLog.objects.create(destinataire="bob@example.com", type="t", sujet="Sujet",
                                         message_id="abc@meet.example")
        MailConsumer().send_mail(self.message(maillog))
        self.assertEqual(len(mail.outbox), 1)
        maillog.refresh_from_db()
        self.assertEqual(maillog.statut, MailLog.Statut.ENVOYE)

    def test_consommateur_ne_plante_jamais(self):
        maillog = MailLog.objects.create(destinataire="bob@example.com", type="t", sujet="Sujet",
                                         message_id="def@meet.example")
        with mock.patch("mails.envoi.construire", side_effect=RuntimeError("boum")), \
                self.assertLogs("mails.envoi", "ERROR"):
            MailConsumer().send_mail(self.message(maillog))
            expedier(self.message(maillog))
        maillog.refresh_from_db()
        self.assertEqual(maillog.statut, MailLog.Statut.ERREUR)

    def test_construire_nom_non_ascii(self):
        maillog = MailLog(message_id="ghi@meet.example")
        message = self.message(maillog)
        message["nom_expediteur"] = "Les Écureuils via Meet and Roll"
        brut = construire(message).message()
        self.assertIn("notifications@meet.example", brut["From"])
        self.assertNotIn("\n", brut["From"])
