import datetime
import io
import tempfile
from email.message import EmailMessage

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings

from meetnroll.tests_outils import date_figee
from messagerie import services
from messagerie.factories import ConversationFactory
from messagerie.models import MailEntrant
from messagerie.reception import nettoyer, traiter

REPLY = "reply.meet.example"


def courriel(a, de, corps="Avec plaisir !", html=None, piece=False, message_id=None,
             sujet="Re: Les Rapides · Roller · Meet and Roll", **entetes):
    m = EmailMessage()
    m["From"] = de
    m["To"] = a
    m["Subject"] = sujet
    m["Message-ID"] = message_id or f"<{abs(hash((a, corps, sujet)))}@client.example>"
    m["Return-Path"] = f"<{de}>"
    for nom, valeur in entetes.items():
        m[nom.replace("_", "-")] = valeur
    if corps is not None:
        m.set_content(corps)
    if html is not None:
        if corps is None:
            m.set_content(html, subtype="html")
        else:
            m.add_alternative(html, subtype="html")
    if piece:
        m.add_attachment(b"%PDF-1.4", maintype="application", subtype="pdf",
                         filename="licence.pdf")
    return m.as_bytes()


@override_settings(MAILS_SYNCHRONES=True, REPLY_DOMAIN=REPLY, SITE_URL="https://meet.example")
class ReceptionTests(TestCase):
    def setUp(self):
        self.conversation = ConversationFactory()
        self.equipe = self.conversation.participants.get(role="equipe")
        self.adresse = f"r+{self.equipe.jeton_reponse}@{REPLY}"
        self.compte = self.equipe.user.email

    def recevoir(self, octets):
        with self.captureOnCommitCallbacks(execute=True):
            return traiter(octets)

    def test_reponse_acceptee(self):
        corps = ("Avec plaisir, bienvenue !\n\n—— Répondez au-dessus de cette ligne ——\n"
                 "Bonjour !\n")
        resultat = self.recevoir(courriel(self.adresse, self.compte, corps))
        self.assertEqual((resultat.statut, resultat.raison), ("accepte", ""))
        message = self.conversation.messages.order_by("-cree_le").first()
        self.assertEqual(message.corps, "Avec plaisir, bienvenue !")
        self.assertEqual(message.source, "email")
        self.assertEqual(message.auteur, self.equipe.user)
        self.assertEqual(MailEntrant.objects.get().statut, "accepte")

    def test_doublon(self):
        octets = courriel(self.adresse, self.compte, message_id="<unique@x>")
        self.recevoir(octets)
        self.assertEqual(self.recevoir(octets).raison, "doublon")
        self.assertEqual(self.conversation.messages.count(), 2)

    def test_messages_automatiques(self):
        cas = [{"Auto_Submitted": "auto-replied"}, {"X_Autoreply": "yes"},
               {"Precedence": "bulk"}, {"sujet": "Réponse automatique : absent"},
               {"sujet": "Out of Office: back monday"}]
        for i, entetes in enumerate(cas):
            octets = courriel(self.adresse, self.compte, message_id=f"<auto{i}@x>", **entetes)
            self.assertEqual(self.recevoir(octets).raison, "automatique", entetes)
        self.assertEqual(self.conversation.messages.count(), 1)
        self.assertEqual(mail.outbox, [])

    def test_jeton_inconnu_ou_revoque(self):
        self.assertEqual(self.recevoir(courriel(f"r+{'0' * 32}@{REPLY}", self.compte)).raison,
                         "jeton_inconnu")
        self.equipe.revoquer_jeton()
        self.assertEqual(self.recevoir(courriel(self.adresse, self.compte)).raison,
                         "jeton_inconnu")
        self.assertEqual(mail.outbox, [])

    def test_destinataire_inconnu(self):
        self.assertEqual(self.recevoir(courriel(f"notifications@{REPLY}", self.compte)).raison,
                         "destinataire_inconnu")

    def test_autre_expediteur_explication_une_fois_par_jour(self):
        resultat = self.recevoir(courriel(self.adresse, "pirate@example.com",
                                          message_id="<a@x>"))
        self.assertEqual((resultat.statut, resultat.raison), ("rejete", "expediteur_different"))
        self.assertEqual([m.to for m in mail.outbox], [[self.compte]])
        self.assertIn("***@", mail.outbox[0].body)
        self.recevoir(courriel(self.adresse, "pirate@example.com", message_id="<b@x>"))
        self.assertEqual(len(mail.outbox), 1)

    def test_gmail_normalise(self):
        self.equipe.user.email = "jean.dupont@gmail.com"
        self.equipe.user.save()
        resultat = self.recevoir(courriel(self.adresse, "Jean.Dupont+mnr@googlemail.com"))
        self.assertEqual(resultat.statut, "accepte")

    def test_html_et_piece_jointe(self):
        resultat = self.recevoir(courriel(
            self.adresse, self.compte, corps=None, piece=True,
            html="<html><body><p>Bonjour <b>équipe</b></p><style>x{}</style></body></html>"))
        self.assertEqual(resultat.statut, "accepte")
        message = resultat.message
        self.assertEqual(message.corps, "Bonjour équipe")
        self.assertTrue(message.piece_jointe_ignoree)

    def test_vide_et_trop_gros(self):
        corps = "\n> citation seule\n—— Reply above this line ——\nancien"
        self.assertEqual(self.recevoir(courriel(self.adresse, self.compte, corps)).raison, "vide")
        with override_settings(MAIL_IN_TAILLE_MAX=10):
            self.assertEqual(self.recevoir(courriel(self.adresse, self.compte)).raison,
                             "trop_gros")

    def test_conversation_close_ou_lecture_seule(self):
        lendemain = self.conversation.course.date_course + datetime.timedelta(days=1)
        with date_figee(lendemain):
            resultat = self.recevoir(courriel(self.adresse, self.compte))
        self.assertEqual(resultat.raison, "conversation_lecture_seule")
        self.assertIn("close", mail.outbox[-1].body)
        refusee = ConversationFactory()
        participant = refusee.participants.get(role="equipier")
        services.refuser(refusee.profil_equipe.responsable, refusee)
        resultat = self.recevoir(courriel(f"r+{participant.jeton_reponse}@{REPLY}",
                                          participant.user.email))
        self.assertEqual(resultat.raison, "conversation_refusee")

    def test_erreur_inattendue_journalisee(self):
        from unittest import mock
        with mock.patch("messagerie.reception.destinataire", side_effect=RuntimeError("x")):
            resultat = traiter(courriel(self.adresse, self.compte))
        self.assertEqual(resultat.statut, "erreur")
        self.assertIn("RuntimeError", MailEntrant.objects.get().details)

    def test_bounce_delegue(self):
        resultat = self.recevoir(courriel(f"bounce+abc@{REPLY}", "mailer-daemon@x.example"))
        self.assertEqual(resultat.statut, "ignore")

    def test_commande_fichier(self):
        with tempfile.NamedTemporaryFile(suffix=".eml") as fichier:
            fichier.write(courriel(self.adresse, self.compte, "Par fichier"))
            fichier.flush()
            sortie = io.StringIO()
            with self.captureOnCommitCallbacks(execute=True):
                call_command("releve_mails", fichier=fichier.name, stdout=sortie)
        self.assertEqual(sortie.getvalue().strip(), "accepte")


class NettoyageTests(TestCase):
    def test_coupures(self):
        self.assertEqual(nettoyer("Oui\n> —— Répondez au-dessus de cette ligne ——\nx"), "Oui")
        self.assertEqual(nettoyer("Yes\n\nOn Mon, 12 May 2027, Les Rapides wrote:\n> Hello"),
                         "Yes")
        self.assertEqual(nettoyer("Ja\nAm 12.05.2027 schrieb X:\n> Hallo"), "Ja")
        self.assertEqual(nettoyer("Oui !\n\nLe lun. 12 mai 2027 à 14:32, X a écrit :\n> Salut"),
                         "Oui !")
        self.assertEqual(nettoyer("Ok\n-----Original Message-----\nFrom: x"), "Ok")
