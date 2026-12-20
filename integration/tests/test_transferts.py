import datetime
import json
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from integration.models import TransfertEquipier
from integration.signature import verifier
from integration.tests.test_socle import ACTIVE
from messagerie.models import Message

CLE = {"HTTP_AUTHORIZATION": "Bearer cle-de-test"}


def conversation_conclue(enduroller_key):
    from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
    from courses.factories import CourseFactory
    from messagerie import services
    from messagerie.models import Sens

    course = CourseFactory(enduroller_key=enduroller_key)
    equipe = AnnonceEquipeFactory(course=course, places=2)
    equipier = AnnonceEquipierFactory(course=course)
    conversation = services.ouvrir_conversation(
        equipier.profil.user, course=course, profil_equipe=equipe.profil,
        profil_equipier=equipier.profil, sens=Sens.EQUIPIER_VERS_EQUIPE, corps="Bonjour")
    services.accepter(equipe.profil.responsable, conversation)
    services.accepter(equipier.profil.user, conversation)
    conversation.refresh_from_db()
    return conversation


@override_settings(**ACTIVE, MAILS_SYNCHRONES=True)
class TransfertTests(TestCase):
    def setUp(self):
        self.conversation = conversation_conclue(enduroller_key="6hdeparis/2027")
        self.conversation.annonce_equipe.enduroller_equipe = "17"
        self.conversation.annonce_equipe.save()
        self.equipier = self.conversation.participants.get(role="equipier").user
        self.capitaine = self.conversation.participants.get(role="equipe").user
        self.url = f"/api/v1/integration/conversations/{self.conversation.pk}/transfert"

    def transmettre(self, **corps):
        self.client.force_login(self.equipier)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.url, json.dumps(
                {"nom": "Durand", "prenom": "Zoé", "consentement": True, **corps}),
                content_type="application/json")

    def test_etat_et_transmission(self):
        self.client.force_login(self.equipier)
        self.assertTrue(self.client.get(self.url).json()["possible"])
        reponse = self.transmettre()
        self.assertEqual(reponse.status_code, 200, reponse.content)
        self.assertEqual(reponse.json()["transfert"]["etat"], "actif")
        transfert = TransfertEquipier.objects.get()
        message = Message.objects.filter(conversation=self.conversation).latest("pk")
        self.assertEqual(message.source, "auto")
        self.assertIn("enduroller.test/6hdeparis/2027/meetnroll/equipier/?jeton=", message.corps)
        jeton = message.corps.rsplit("jeton=", 1)[1].split()[0]
        donnees = verifier("transfert-equipier", jeton)
        self.assertEqual(donnees, {"v": 1, "course": "6hdeparis/2027",
                                   "reference": transfert.reference, "equipe": "17"})
        self.assertNotIn("Durand", message.corps)  # le lien ne porte aucune donnee personnelle
        # Un seul transfert actif a la fois
        self.assertEqual(self.transmettre().status_code, 409)

    def test_consentement_et_nom_obligatoires(self):
        self.assertEqual(self.transmettre(consentement=False).status_code, 400)
        self.assertEqual(self.transmettre(nom=" ").status_code, 400)
        self.assertFalse(TransfertEquipier.objects.exists())

    def test_capitaine_ne_peut_pas_transmettre(self):
        self.client.force_login(self.capitaine)
        self.assertFalse(self.client.get(self.url).json()["possible"])
        reponse = self.client.post(self.url, json.dumps(
            {"nom": "X", "prenom": "Y", "consentement": True}), content_type="application/json")
        self.assertEqual(reponse.status_code, 409)

    def test_lecture_par_enduroller_usage_unique(self):
        self.transmettre()
        reference = TransfertEquipier.objects.get().reference
        url = f"/api/v1/integration/transferts/{reference}"
        reponse = self.client.get(url, **CLE)
        self.assertEqual(reponse.status_code, 200, reponse.content)
        profil = self.conversation.profil_equipier
        self.assertEqual(reponse.json(), {
            "nom": "Durand", "prenom": "Zoé", "sexe": profil.sexe,
            "date_de_naissance": profil.date_naissance.isoformat(),
            "course": "6hdeparis/2027"})
        self.assertEqual(self.client.get(url, **CLE).status_code, 410)
        self.assertEqual(self.client.get("/api/v1/integration/transferts/inconnu",
                                         **CLE).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 401)  # sans cle

    def test_revocation_et_expiration(self):
        self.transmettre()
        reference = TransfertEquipier.objects.get().reference
        self.client.post(self.url + "/revoquer")
        self.assertEqual(self.client.get(f"/api/v1/integration/transferts/{reference}",
                                         **CLE).status_code, 410)
        self.transmettre()  # nouveau transfert possible apres revocation
        nouveau = TransfertEquipier.objects.latest("pk")
        with mock.patch("django.utils.timezone.now",
                        return_value=timezone.now() + datetime.timedelta(days=15)):
            self.assertEqual(self.client.get(
                f"/api/v1/integration/transferts/{nouveau.reference}", **CLE).status_code, 410)

    def test_sans_cle_enduroller_rien(self):
        self.conversation.course.enduroller_key = ""
        self.conversation.course.save()
        self.client.force_login(self.equipier)
        self.assertFalse(self.client.get(self.url).json()["possible"])

    def test_integration_inactive_404(self):
        self.client.force_login(self.equipier)
        with self.settings(INTEGRATION_SECRET=""):
            self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_mention_dans_l_email_de_conclusion(self):
        from messagerie.notifications import conversation_conclue as notifier

        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            notifier(self.conversation)
        pour_equipier = [m for m in mail.outbox if m.to == [self.equipier.email]][0]
        pour_capitaine = [m for m in mail.outbox if m.to == [self.capitaine.email]][0]
        self.assertIn("transmettre vos informations", pour_equipier.body)
        self.assertNotIn("transmettre vos informations", pour_capitaine.body)
