import re
from email.message import EmailMessage
from email.mime.message import MIMEMessage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from django.core import mail
from django.test import TestCase, override_settings

from comptes.factories import UserFactory
from mails import envoyer
from mails.models import AdresseSuspendue, MailLog
from messagerie.reception import traiter

REPLY = "reply.meet.example"


def dsn(maillog_id, action="failed", statut="5.1.1", destinataire="alice@example.com"):
    rapport = MIMEMultipart("report", report_type="delivery-status")
    rapport["To"] = f"bounce+{maillog_id}@{REPLY}"
    rapport["From"] = "MAILER-DAEMON@mx.example"
    rapport["Subject"] = "Undelivered Mail Returned to Sender"
    rapport["Message-ID"] = f"<dsn-{maillog_id}-{action}-{statut}@mx.example>"
    rapport.attach(MIMEText("Delivery failed."))
    statut_part = EmailMessage()
    statut_part.set_type("message/delivery-status")
    entete = MIMEText("")
    del entete["Content-Type"]
    del entete["MIME-Version"]
    del entete["Content-Transfer-Encoding"]
    entete["Reporting-MTA"] = "dns; mx.example"
    destinataire_part = MIMEText("")
    for nom in ("Content-Type", "MIME-Version", "Content-Transfer-Encoding"):
        del destinataire_part[nom]
    destinataire_part["Final-Recipient"] = f"rfc822; {destinataire}"
    destinataire_part["Action"] = action
    destinataire_part["Status"] = statut
    destinataire_part["Diagnostic-Code"] = f"smtp; 550 {statut} User unknown"
    statut_mime = MIMEMessage(entete, "delivery-status")
    statut_mime.set_payload([entete, destinataire_part])
    rapport.attach(statut_mime)
    return rapport.as_bytes()


@override_settings(MAILS_SYNCHRONES=True, REPLY_DOMAIN=REPLY,
                   DEFAULT_FROM_EMAIL="notifications@meet.example")
class BouncesTests(TestCase):
    def envoyer(self, type="notification_message", destinataire="alice@example.com"):
        with self.captureOnCommitCallbacks(execute=True):
            return envoyer(destinataire=destinataire, sujet="Sujet", gabarit="compte/generique",
                           contexte={"corps": "x", "sujet": "Sujet"}, type=type,
                           nom_expediteur="Les Rapides via Meet and Roll")

    def test_enveloppe_verp_et_from_affiche(self):
        maillog = self.envoyer()
        message = mail.outbox[0]
        self.assertEqual(message.from_email, f"bounce+{maillog.pk}@{REPLY}")
        self.assertEqual(message.extra_headers["From"],
                         "Les Rapides via Meet and Roll <notifications@meet.example>")
        self.assertEqual(message.message().get("From"),
                         "Les Rapides via Meet and Roll <notifications@meet.example>")

    def test_bounce_definitif_suspend(self):
        maillog = self.envoyer()
        resultat = traiter(dsn(maillog.pk))
        self.assertEqual((resultat.statut, resultat.raison), ("accepte", "bounce"))
        maillog.refresh_from_db()
        self.assertEqual((maillog.statut, maillog.bounce_type), ("bounce", "definitif"))
        self.assertIn("5.1.1", maillog.bounce_diagnostic)
        self.assertTrue(AdresseSuspendue.est_suspendue("Alice@Example.com"))
        mail.outbox.clear()
        suivant = self.envoyer()
        self.assertEqual(suivant.statut, "supprime")
        self.assertEqual(mail.outbox, [])
        # L'authentification part toujours.
        self.envoyer(type="compte")
        self.assertEqual(len(mail.outbox), 1)

    def test_trois_temporaires_en_sept_jours(self):
        for i in range(3):
            maillog = self.envoyer()
            traiter(dsn(maillog.pk, action="delayed", statut="4.2.2"))
            self.assertEqual(AdresseSuspendue.objects.exists(), i == 2)
        self.assertEqual(AdresseSuspendue.objects.get().raison, "bounces_temporaires_repetes")

    def test_rapport_non_normalise_temporaire_et_bounce_inconnu(self):
        maillog = self.envoyer()
        m = EmailMessage()
        m["To"] = f"bounce+{maillog.pk}@{REPLY}"
        m["From"] = "postmaster@x.example"
        m["Subject"] = "Mail delivery failed"
        m["Message-ID"] = "<brut@x>"
        m.set_content("Votre message n'a pas pu être remis.")
        traiter(m.as_bytes())
        maillog.refresh_from_db()
        self.assertEqual(maillog.bounce_type, "temporaire")
        self.assertEqual(traiter(dsn(999999)).raison, "bounce_inconnu")

    def test_levee_a_la_connexion(self):
        user = UserFactory(email="alice@example.com", verifie=True)
        AdresseSuspendue.objects.create(email="alice@example.com", raison="bounce_definitif")
        from allauth.account.signals import user_logged_in
        user_logged_in.send(sender=type(user), request=None, user=user)
        self.assertFalse(AdresseSuspendue.objects.exists())


@override_settings(MAILS_SYNCHRONES=True)
class ReactivationTests(TestCase):
    def test_bandeau_et_code(self):
        user = UserFactory(email="alice@example.com", verifie=True)
        AdresseSuspendue.objects.create(email="alice@example.com", raison="bounce_definitif")
        self.client.force_login(user)
        self.assertTrue(self.client.get("/api/v1/moi").json()["email_suspendu"])
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post("/api/v1/moi/email/reactiver")
        code = re.search(r"^\s{4}(\d{6})\s*$", mail.outbox[-1].body, re.M).group(1)
        self.assertEqual(MailLog.objects.last().statut, "envoye")  # part malgre la suspension
        reponse = self.client.post("/api/v1/moi/email/reactiver/confirmer", {"code": "000000"},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 400 if code != "000000" else 200)
        reponse = self.client.post("/api/v1/moi/email/reactiver/confirmer", {"code": code},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(self.client.get("/api/v1/moi").json()["email_suspendu"])
