import io

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings


@override_settings(MAILS_SYNCHRONES=True)
class MailTestTests(TestCase):
    def test_mail_fictif(self):
        with self.captureOnCommitCallbacks(execute=True):
            call_command("envoie_mail_test", "test@mail-tester.example", stdout=io.StringIO())
        message = mail.outbox[0]
        self.assertEqual(message.to, ["test@mail-tester.example"])
        self.assertTrue(message.reply_to[0].startswith("r+"))
        self.assertIn("sans donnée réelle", message.body)
        self.assertEqual(message.alternatives[0][1], "text/html")
        self.assertTrue(message.from_email.startswith("bounce+"))
