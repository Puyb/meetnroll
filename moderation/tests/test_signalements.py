from django.contrib.admin.models import LogEntry
from django.core import mail
from django.test import TestCase, override_settings

from annonces.factories import AnnonceEquipierFactory, ProfilEquipierFactory
from annonces.models import AnnonceEquipier
from comptes.factories import UserFactory
from messagerie.factories import ConversationFactory
from moderation.models import Signalement, Suspension


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class SignalementsTests(TestCase):
    def setUp(self):
        self.annonce = AnnonceEquipierFactory()
        self.proprietaire_course = self.annonce.course.proprietaire

    def signaler(self, user, type_="annonce_equipier", id_=None, motif="spam"):
        self.client.force_login(user)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/v1/moderation/signalements", {
                "type_cible": type_, "id_cible": id_ or self.annonce.pk, "motif": motif},
                content_type="application/json")

    def test_creation_et_doublon(self):
        user = UserFactory(verifie=True)
        reponse = self.signaler(user)
        self.assertEqual((reponse.status_code, reponse.json()["cree"]), (201, True))
        self.assertEqual(self.signaler(user).status_code, 200)
        self.assertEqual(Signalement.objects.count(), 1)
        self.assertEqual(Signalement.objects.get().course, self.annonce.course)

    def test_droits(self):
        self.client.force_login(UserFactory())  # e-mail non verifie
        reponse = self.client.post("/api/v1/moderation/signalements", {
            "type_cible": "annonce_equipier", "id_cible": self.annonce.pk, "motif": "spam"},
            content_type="application/json")
        self.assertEqual(reponse.status_code, 403)
        self.assertEqual(self.signaler(self.annonce.auteur).json()["code"], "propre_contenu")
        privee = AnnonceEquipierFactory(publique=False)
        self.assertEqual(self.signaler(UserFactory(verifie=True), id_=privee.pk).status_code, 404)

    def test_profil(self):
        reponse = self.signaler(UserFactory(verifie=True), "profil_equipier",
                                self.annonce.profil.pk, "faux_profil")
        self.assertEqual(reponse.status_code, 201)
        sans_annonce = ProfilEquipierFactory()
        self.assertEqual(self.signaler(UserFactory(verifie=True), "profil_equipier",
                                       sans_annonce.pk).status_code, 404)

    def test_message(self):
        conversation = ConversationFactory()
        message = conversation.messages.get()
        equipe = conversation.profil_equipe.responsable
        self.assertEqual(self.signaler(UserFactory(verifie=True), "message", message.pk)
                         .status_code, 404)
        self.assertEqual(self.signaler(conversation.profil_equipier.user, "message", message.pk)
                         .status_code, 409)  # son propre message
        self.assertEqual(self.signaler(equipe, "message", message.pk).status_code, 201)

    def test_proprietaire_prevenu_une_fois_par_24h(self):
        self.signaler(UserFactory(verifie=True))
        self.signaler(UserFactory(verifie=True))
        envoyes = [m for m in mail.outbox if m.to == [self.proprietaire_course.email]]
        self.assertEqual(len(envoyes), 1)
        self.assertIn("signalée", envoyes[0].subject)

    def test_suspension_automatique_au_troisieme_auteur(self):
        for i in range(3):
            self.signaler(UserFactory(verifie=True))
            self.annonce.refresh_from_db()
            self.assertEqual(self.annonce.statut, "suspendue" if i == 2 else "active")
        suspension = Suspension.objects.get()
        self.assertEqual(suspension.origine, "auto_signalements")
        self.assertTrue(suspension.a_examiner)
        self.assertNotIn(self.annonce, AnnonceEquipier.objects.listables())
        destinataires = {m.to[0] for m in mail.outbox}
        self.assertTrue({"admin@example.com", self.annonce.auteur.email,
                         self.proprietaire_course.email} <= destinataires)
        a_l_auteur = [m for m in mail.outbox if m.to == [self.annonce.auteur.email]][0]
        self.assertIn("examen de signalements", a_l_auteur.body)

    def test_non_fondes_non_comptes_et_levee(self):
        for _ in range(2):
            self.signaler(UserFactory(verifie=True))
        Signalement.objects.update(statut="non_fonde")
        self.signaler(UserFactory(verifie=True))
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.statut, "active")


class AdminTests(TestCase):
    def test_conversation_lisible_depuis_le_signalement_et_journalisee(self):
        conversation = ConversationFactory()
        message = conversation.messages.get()
        from django.contrib.contenttypes.models import ContentType
        signalement = Signalement.objects.create(
            auteur=conversation.profil_equipe.responsable, motif="spam",
            cible_type=ContentType.objects.get_for_model(message), cible_id=message.pk)
        admin = UserFactory(is_staff=True, is_superuser=True)
        self.client.force_login(admin)
        liste = self.client.get("/admin/moderation/signalement/")
        self.assertContains(liste, "Lire la conversation")
        reponse = self.client.get(f"/admin/moderation/signalement/{signalement.pk}/conversation/")
        self.assertContains(reponse, "Bonjour !")
        self.assertTrue(LogEntry.objects.filter(object_id=str(signalement.pk)).exists())
        self.client.post("/admin/moderation/signalement/", {
            "action": "marquer_fonde", "_selected_action": [signalement.pk]})
        signalement.refresh_from_db()
        self.assertEqual((signalement.statut, signalement.traite_par), ("fonde", admin))
