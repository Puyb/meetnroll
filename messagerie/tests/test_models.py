from django.db import IntegrityError, transaction
from django.test import TestCase

from messagerie.factories import ConversationFactory
from messagerie.models import Blocage, Conversation


class ModelesTests(TestCase):
    def test_unicite_du_triplet(self):
        conversation = ConversationFactory()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.create(course=conversation.course,
                                        profil_equipe=conversation.profil_equipe,
                                        profil_equipier=conversation.profil_equipier,
                                        sens_initial="equipe_vers_equipier")
        # Apres suppression d'un compte (profil NULL), plus de contrainte.
        Conversation.objects.create(course=conversation.course, profil_equipe=None,
                                    profil_equipier=conversation.profil_equipier,
                                    sens_initial="equipe_vers_equipier")
        Conversation.objects.create(course=conversation.course, profil_equipe=None,
                                    profil_equipier=conversation.profil_equipier,
                                    sens_initial="equipe_vers_equipier")

    def test_coherence_des_statuts(self):
        conversation = ConversationFactory()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.filter(pk=conversation.pk).update(statut="conclue")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Conversation.objects.filter(pk=conversation.pk).update(statut="refusee")

    def test_jetons(self):
        conversation = ConversationFactory()
        participant = conversation.participants.first()
        ancien = participant.jeton_reponse
        self.assertRegex(ancien, r"^[0-9a-f]{32}$")
        participant.revoquer_jeton()
        self.assertNotEqual(participant.jeton_reponse, ancien)
        self.assertIsNotNone(participant.jeton_revoque_le)
        self.assertTrue(participant.adresse_reponse.startswith(f"r+{participant.jeton_reponse}@"))

    def test_blocage(self):
        conversation = ConversationFactory()
        a, b = (p.user for p in conversation.participants.all())
        with self.assertRaises(IntegrityError), transaction.atomic():
            Blocage.objects.create(user=a, bloque=a)
        Blocage.objects.create(user=a, bloque=b)
        self.assertTrue(Blocage.entre(b, a))

    def test_admin_sans_corps_des_messages(self):
        from comptes.factories import UserFactory
        conversation = ConversationFactory()
        self.client.force_login(UserFactory(is_staff=True, is_superuser=True))
        reponse = self.client.get(f"/admin/messagerie/conversation/{conversation.pk}/change/")
        self.assertEqual(reponse.status_code, 200)
        self.assertNotContains(reponse, "Bonjour !")
