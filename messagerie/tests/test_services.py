import datetime
import threading

from django.db import connection
from django.test import TestCase, TransactionTestCase

from annonces.acces import peut_voir_annonce
from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from comptes.factories import UserFactory
from courses.factories import CourseFactory
from meetnroll.tests_outils import date_figee
from messagerie import services, signals
from messagerie.factories import ConversationFactory
from messagerie.models import Blocage, Conversation, Sens
from messagerie.services import ContactRefuse

EQUIPIER = Sens.EQUIPIER_VERS_EQUIPE
EQUIPE = Sens.EQUIPE_VERS_EQUIPIER


class Contexte(TestCase):
    def setUp(self):
        self.course = CourseFactory()
        self.equipe = ProfilEquipeFactory()
        self.equipier = ProfilEquipierFactory()
        self.annonce_equipe = AnnonceEquipeFactory(course=self.course, profil=self.equipe,
                                                   places=2)
        self.annonce_equipier = AnnonceEquipierFactory(course=self.course,
                                                       profil=self.equipier)
        self.responsable = self.equipe.responsable
        self.candidat = self.equipier.user

    def ouvrir(self, expediteur=None, sens=EQUIPIER, corps="Bonjour", **kwargs):
        valeurs = {"course": self.course, "profil_equipe": self.equipe,
                   "profil_equipier": self.equipier}
        valeurs.update(kwargs)
        return services.ouvrir_conversation(expediteur or self.candidat, sens=sens, corps=corps,
                                            **valeurs)

    def refus(self, code, fonction, *args, **kwargs):
        with self.assertRaises(ContactRefuse) as contexte:
            fonction(*args, **kwargs)
        self.assertEqual(contexte.exception.code, code)


class OuvertureTests(Contexte):
    def test_ouverture(self):
        conversation = self.ouvrir()
        self.assertEqual(conversation.statut, "ouverte")
        self.assertEqual(conversation.annonce_equipe, self.annonce_equipe)
        self.assertEqual(conversation.annonce_equipier, self.annonce_equipier)
        self.assertEqual({(p.role, p.user_id) for p in conversation.participants.all()},
                         {("equipe", self.responsable.pk), ("equipier", self.candidat.pk)})
        self.assertEqual(conversation.messages.get().role_auteur, "equipier")
        jetons = [p.jeton_reponse for p in conversation.participants.all()]
        self.assertTrue(all(len(j) == 32 and int(j, 16) >= 0 for j in jetons))
        self.assertTrue(peut_voir_annonce(self.responsable, self.annonce_equipier))

    def test_reouverture_ajoute_un_message(self):
        premiere = self.ouvrir()
        seconde = self.ouvrir(self.responsable, sens=EQUIPE, corps="Réponse")
        self.assertEqual(premiere.pk, seconde.pk)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(premiere.messages.count(), 2)

    def test_codes_de_refus(self):
        self.refus("pas_proprietaire", self.ouvrir, self.responsable, sens=EQUIPIER)
        self.refus("corps_vide", self.ouvrir, corps="   ")
        self.refus("email_non_verifie", self.ouvrir,
                   expediteur=ProfilEquipierFactory(user=UserFactory()).user,
                   profil_equipier=ProfilEquipierFactory(user=UserFactory()))
        meme = ProfilEquipeFactory(responsable=self.candidat)
        AnnonceEquipeFactory(course=self.course, profil=meme)
        self.refus("meme_compte", self.ouvrir, profil_equipe=meme)
        sans_annonce = ProfilEquipierFactory()
        self.refus("profil_requis", self.ouvrir, sans_annonce.user, profil_equipier=sans_annonce)
        self.annonce_equipier.suspendre()
        self.refus("annonce_suspendue", self.ouvrir)

    def test_bloque_dans_les_deux_sens(self):
        Blocage.objects.create(user=self.responsable, bloque=self.candidat)
        self.refus("bloque", self.ouvrir)
        Blocage.objects.all().delete()
        Blocage.objects.create(user=self.candidat, bloque=self.responsable)
        self.refus("bloque", self.ouvrir)

    def test_compte_banni(self):
        from unittest import mock
        with mock.patch("messagerie.services.est_banni", lambda u: u.pk == self.responsable.pk):
            self.refus("compte_banni", self.ouvrir)

    def test_periodes_de_la_course(self):
        fermeture = self.course.date_fermeture_inscriptions
        with date_figee(fermeture - datetime.timedelta(days=1)):
            conversation = self.ouvrir()
        with date_figee(fermeture):
            self.refus("course_fermee", self.ouvrir, self.responsable, sens=EQUIPE,
                       profil_equipier=ProfilEquipierFactory())
            services.envoyer_message(self.responsable, conversation, "Toujours possible")
        with date_figee(self.course.date_course):
            services.envoyer_message(self.candidat, conversation, "Le jour J")
        with date_figee(self.course.date_course + datetime.timedelta(days=1)):
            self.refus("conversation_lecture_seule", services.envoyer_message, self.candidat,
                       conversation, "Trop tard")


class MessagesTests(Contexte):
    def test_reponse_par_email_ne_lit_que_le_notifie(self):
        """Point 15 : un message arrive apres la notification reste non lu et sera notifie."""
        from messagerie import lecture
        from messagerie.models import Source
        from messagerie.notifications import _a_notifier

        conversation = self.ouvrir()  # message du candidat, notifie au responsable
        moi = conversation.participants.get(user=self.responsable)
        moi.notifie_jusqua = conversation.messages.get().cree_le
        moi.save()
        inedit = services.envoyer_message(self.candidat, conversation, "Encore moi")
        services.envoyer_message(self.responsable, conversation, "Réponse", source=Source.EMAIL)
        moi.refresh_from_db()
        self.assertLess(moi.lu_jusqua, inedit.cree_le)
        self.assertEqual(lecture.non_lus(self.responsable), 1)
        self.assertEqual(_a_notifier(moi), [inedit])
        # Depuis le site, envoyer vaut lecture de tout le fil.
        services.envoyer_message(self.responsable, conversation, "Vu", source=Source.WEB)
        self.assertEqual(lecture.non_lus(self.responsable), 0)

    def test_envoi_et_lecture(self):
        recus = []
        signals.message_cree.connect(lambda **k: recus.append(k["message"]), weak=False,
                                     dispatch_uid="test")
        self.addCleanup(signals.message_cree.disconnect, dispatch_uid="test")
        with self.captureOnCommitCallbacks(execute=True):
            conversation = self.ouvrir()
        participant = conversation.participants.get(user=self.responsable)
        participant.archivee = True
        participant.save()
        with self.captureOnCommitCallbacks(execute=True):
            message = services.envoyer_message(self.candidat, conversation, "x" * 20_000)
        self.assertEqual(len(message.corps), 10_000)
        participant.refresh_from_db()
        self.assertFalse(participant.archivee)
        self.assertEqual(len(recus), 2)
        self.refus("pas_participant", services.envoyer_message, UserFactory(), conversation, "x")

    def test_blocage_depuis_conversation(self):
        conversation = self.ouvrir()
        services.bloquer(self.responsable, conversation)
        self.assertTrue(conversation.participants.get(user=self.responsable).archivee)
        self.refus("bloque", services.envoyer_message, self.candidat, conversation, "x")

    def test_suppression_de_compte(self):
        conversation = self.ouvrir()
        services.envoyer_message(self.responsable, conversation, "Salut")
        self.candidat.delete()
        conversation.refresh_from_db()
        self.assertIsNone(conversation.profil_equipier)
        self.assertEqual(conversation.messages.filter(auteur__isnull=True).count(), 1)
        self.assertEqual(conversation.messages.count(), 2)


class DoubleAcceptationTests(Contexte):
    def setUp(self):
        super().setUp()
        self.conversation = self.ouvrir()

    def relire(self):
        for objet in (self.conversation, self.annonce_equipe, self.annonce_equipier):
            objet.refresh_from_db()

    def test_acceptation_d_une_seule_partie_et_annulation(self):
        services.accepter(self.responsable, self.conversation)
        services.accepter(self.responsable, self.conversation)  # idempotent
        self.relire()
        self.assertIsNotNone(self.conversation.acceptee_equipe_le)
        self.assertEqual((self.conversation.statut, self.annonce_equipe.places), ("ouverte", 2))
        services.annuler_acceptation(self.responsable, self.conversation)
        self.relire()
        self.assertIsNone(self.conversation.acceptee_equipe_le)

    def test_conclusion(self):
        services.accepter(self.candidat, self.conversation)
        conclues = []
        signals.conversation_conclue.connect(lambda **k: conclues.append(k), weak=False,
                                             dispatch_uid="t")
        self.addCleanup(signals.conversation_conclue.disconnect, dispatch_uid="t")
        with self.captureOnCommitCallbacks(execute=True):
            services.accepter(self.responsable, self.conversation)
        self.relire()
        self.assertEqual(self.conversation.statut, "conclue")
        self.assertIsNotNone(self.conversation.conclue_le)
        self.assertEqual((self.annonce_equipe.places, self.annonce_equipe.statut), (1, "active"))
        self.assertEqual(self.annonce_equipier.statut, "pourvue")
        self.assertEqual(len(conclues), 1)
        services.envoyer_message(self.candidat, self.conversation, "Merci !")  # toujours permis
        self.refus("conversation_close", services.accepter, self.candidat, self.conversation)
        self.refus("conversation_close", services.refuser, self.candidat, self.conversation)

    def test_effets_de_bord(self):
        # L'equipier a accepte une autre equipe, qui n'a qu'une place.
        autre_equipe = ProfilEquipeFactory()
        AnnonceEquipeFactory(course=self.course, profil=autre_equipe, places=1)
        autre = self.ouvrir(profil_equipe=autre_equipe)
        services.accepter(self.candidat, autre)
        # Un autre equipier a ete accepte par cette autre equipe.
        candidat2 = ProfilEquipierFactory()
        AnnonceEquipierFactory(course=self.course, profil=candidat2)
        troisieme = self.ouvrir(candidat2.user, profil_equipe=autre_equipe,
                                profil_equipier=candidat2)
        services.accepter(autre_equipe.responsable, troisieme)
        annulees = []
        signals.acceptation_annulee.connect(lambda **k: annulees.append(k), weak=False,
                                            dispatch_uid="a")
        self.addCleanup(signals.acceptation_annulee.disconnect, dispatch_uid="a")
        services.accepter(self.candidat, self.conversation)
        with self.captureOnCommitCallbacks(execute=True):
            services.accepter(self.responsable, self.conversation)  # conclusion ici
        autre.refresh_from_db()
        self.assertIsNone(autre.acceptee_equipier_le)
        self.assertEqual(autre.statut, "ouverte")
        self.assertEqual([(k["conversation"].pk, k["motif"]) for k in annulees],
                         [(autre.pk, "equipier_engage")])
        troisieme.refresh_from_db()
        self.assertIsNotNone(troisieme.acceptee_equipe_le)  # l'autre equipe garde sa place
        self.refus("annonce_close", services.accepter, self.candidat, autre)

    def test_equipe_complete(self):
        self.annonce_equipe.places = 1
        self.annonce_equipe.save()
        candidat2 = ProfilEquipierFactory()
        AnnonceEquipierFactory(course=self.course, profil=candidat2)
        autre = self.ouvrir(candidat2.user, profil_equipier=candidat2)
        services.accepter(self.responsable, autre)
        services.accepter(self.candidat, self.conversation)
        services.accepter(self.responsable, self.conversation)
        self.relire()
        self.assertEqual((self.annonce_equipe.places, self.annonce_equipe.statut), (0, "pourvue"))
        autre.refresh_from_db()
        self.assertIsNone(autre.acceptee_equipe_le)
        self.refus("annonce_close", services.accepter, self.responsable, autre)

    def test_refus_d_acceptation(self):
        sans = ConversationFactory(annonce_equipe=None)
        self.refus("annonce_equipe_requise", services.accepter, sans.profil_equipe.responsable,
                   sans)
        plein = ConversationFactory()
        type(plein.annonce_equipe).objects.filter(pk=plein.annonce_equipe_id).update(
            statut="desactivee", places=0)
        self.refus("annonce_close", services.accepter, plein.profil_equipe.responsable, plein)
        self.annonce_equipier.marquer_pourvue()
        self.refus("annonce_close", services.accepter, self.candidat, self.conversation)
        desactivee = ConversationFactory()
        desactivee.annonce_equipier.desactiver()
        services.accepter(desactivee.profil_equipier.user, desactivee)  # non close : permis

    def test_conclusion_reverifie_l_annonce_de_l_autre_partie(self):
        """Point 14 : l'autre partie a accepte, puis son annonce a change."""
        services.accepter(self.candidat, self.conversation)
        self.annonce_equipier.delete()
        self.refus("annonce_close", services.accepter, self.responsable, self.conversation)

        autre = ConversationFactory()
        services.accepter(autre.profil_equipe.responsable, autre)
        type(autre.annonce_equipe).objects.filter(pk=autre.annonce_equipe_id).update(
            statut="suspendue")
        self.refus("annonce_suspendue", services.accepter, autre.profil_equipier.user, autre)
        autre.refresh_from_db()
        autre.annonce_equipe.refresh_from_db()
        self.assertEqual(autre.statut, "ouverte")
        self.assertIsNone(autre.acceptee_equipier_le)
        self.assertEqual(autre.annonce_equipe.places, 2)

    def test_plus_de_place(self):
        # Annonce active sans place : impossible par la contrainte en base, mais le service le
        # verifie quand meme (places modifiees entre deux lectures).
        self.annonce_equipe.places = 0
        from messagerie.services import _peut_accepter_equipe
        self.refus("plus_de_place", _peut_accepter_equipe, self.annonce_equipe)

    def test_refus(self):
        services.accepter(self.responsable, self.conversation)
        refusees = []
        signals.conversation_refusee.connect(lambda **k: refusees.append(k), weak=False,
                                             dispatch_uid="r")
        self.addCleanup(signals.conversation_refusee.disconnect, dispatch_uid="r")
        with self.captureOnCommitCallbacks(execute=True):
            services.refuser(self.candidat, self.conversation)
        self.relire()
        self.assertEqual(self.conversation.statut, "refusee")
        self.assertEqual(self.conversation.refusee_par, self.candidat)
        self.assertIsNone(self.conversation.acceptee_equipe_le)
        self.assertEqual(len(refusees), 1)
        self.refus("conversation_refusee", services.envoyer_message, self.responsable,
                   self.conversation, "x")
        self.refus("conversation_refusee", self.ouvrir)
        services.archiver(self.candidat, self.conversation)

    def test_matrice(self):
        # (premiere acceptation, acteur) -> actions possibles
        for premier in (None, "equipe", "equipier"):
            conversation = ConversationFactory()
            equipe = conversation.profil_equipe.responsable
            equipier = conversation.profil_equipier.user
            if premier == "equipe":
                services.accepter(equipe, conversation)
            elif premier == "equipier":
                services.accepter(equipier, conversation)
            for acteur, role in ((equipe, "equipe"), (equipier, "equipier")):
                with self.subTest(premier=premier, role=role):
                    if premier == role:
                        services.annuler_acceptation(acteur, conversation)
                        services.accepter(acteur, conversation)
            conversation.refresh_from_db()
            self.assertEqual(conversation.statut, "ouverte")


class ConcurrenceTests(TransactionTestCase):
    def test_deux_acceptations_simultanees(self):
        conversation = ConversationFactory()
        acteurs = [conversation.profil_equipe.responsable, conversation.profil_equipier.user]
        barriere = threading.Barrier(2)
        erreurs = []

        def accepter(user):
            try:
                barriere.wait()
                services.accepter(user, Conversation.objects.get(pk=conversation.pk))
            except Exception as erreur:  # pragma: no cover - remonte dans l'assertion
                erreurs.append(erreur)
            finally:
                connection.close()

        fils = [threading.Thread(target=accepter, args=(u,)) for u in acteurs]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join()
        self.assertEqual(erreurs, [])
        conversation.refresh_from_db()
        conversation.annonce_equipe.refresh_from_db()
        self.assertEqual(conversation.statut, "conclue")
        self.assertEqual(conversation.annonce_equipe.places, 1)
