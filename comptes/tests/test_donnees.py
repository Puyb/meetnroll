import datetime
import json
import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from annonces.factories import AnnonceEquipierFactory, ProfilEquipeFactory
from annonces.models import AnnonceEquipier
from comptes.donnees import supprimer_compte
from comptes.factories import UserFactory
from courses.factories import CourseFactory
from mails.models import MailLog
from messagerie import services
from messagerie.factories import ConversationFactory
from messagerie.models import Conversation, Message
from moderation.bannissement import bannir, est_bannie
from moderation.models import Signalement

J = datetime.timedelta(days=1)


def lancer(*args):
    import io
    sortie = io.StringIO()
    call_command("purge_donnees", *args, stdout=sortie)
    return sortie.getvalue()


@override_settings(MAILS_SYNCHRONES=True)
class ExportTests(TestCase):
    def test_export_complet_sans_e_mail_des_autres(self):
        conversation = ConversationFactory()
        moi = conversation.profil_equipier.user
        autre = conversation.profil_equipe.responsable
        ProfilEquipeFactory(responsable=moi, nom="Mon équipe")
        self.client.force_login(moi)
        reponse = self.client.get("/api/v1/moi/export")
        self.assertIn("attachment; filename=\"meetnroll-export-", reponse["Content-Disposition"])
        donnees = json.loads(reponse.content)
        self.assertEqual(donnees["compte"]["email"], moi.email)
        self.assertIn("date_naissance", donnees["profil_equipier"])
        self.assertEqual(donnees["profils_equipe"][0]["nom"], "Mon équipe")
        self.assertEqual(donnees["conversations"][0]["avec"], conversation.profil_equipe.nom)
        self.assertEqual(donnees["conversations"][0]["messages"][0]["de"], "moi")
        self.assertEqual(len(donnees["annonces"]), 1)
        self.assertNotIn(autre.email, reponse.content.decode())


@override_settings(MAILS_SYNCHRONES=True)
class SuppressionTests(TestCase):
    def test_refus_si_course_non_terminee(self):
        course = CourseFactory()
        with self.assertRaises(Exception) as contexte:
            supprimer_compte(course.proprietaire)
        self.assertEqual(contexte.exception.code, "course_non_terminee")
        terminee = CourseFactory(terminee=True)
        proprietaire = terminee.proprietaire
        supprimer_compte(proprietaire)
        terminee.refresh_from_db()
        self.assertIsNone(terminee.proprietaire)

    def test_effets(self):
        conversation = ConversationFactory()
        moi = conversation.profil_equipier.user
        adresse = moi.email
        services.envoyer_message(conversation.profil_equipe.responsable, conversation, "Salut")
        from django.contrib.contenttypes.models import ContentType
        Signalement.objects.create(auteur=moi, motif="spam", cible_id=1,
                                   cible_type=ContentType.objects.get_for_model(Message))
        with self.captureOnCommitCallbacks(execute=True):
            supprimer_compte(moi)
        self.assertFalse(get_user_model().objects.filter(email=adresse).exists())
        self.assertFalse(AnnonceEquipier.objects.exists())
        conversation.refresh_from_db()
        self.assertIsNone(conversation.profil_equipier)
        self.assertEqual(conversation.messages.filter(auteur__isnull=True).count(), 1)
        self.assertIsNone(Signalement.objects.get().auteur)
        self.assertEqual(mail.outbox[-1].to, [adresse])  # confirmation
        self.assertFalse(MailLog.objects.filter(destinataire__iexact=adresse).exists())
        # Les deux parties parties : conversation supprimee.
        supprimer_compte(conversation.profil_equipe.responsable)
        self.assertFalse(Conversation.objects.exists())

    @override_settings(BANNISSEMENT_CLE="cle")
    def test_empreinte_bannie_conservee(self):
        user = UserFactory()
        bannir(user, None, "x")
        adresse = user.email
        supprimer_compte(user)
        self.assertTrue(est_bannie(adresse))

    def test_api_reauthentification_et_confirmation(self):
        user = UserFactory(verifie=True)
        self.client.force_login(user)
        reponse = self.client.post("/api/v1/moi/supprimer", {"confirmation": "non"},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 422)
        reponse = self.client.post("/api/v1/moi/supprimer", {"confirmation": "SUPPRIMER"},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 401)  # pas de reauthentification recente
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post("/_allauth/browser/v1/auth/reauthenticate/code/request",
                             {"email": user.email}, content_type="application/json")
        code = re.search(r"^\s{4}(\S+)\s*$", mail.outbox[-1].body, re.M).group(1)
        self.client.post("/_allauth/browser/v1/auth/reauthenticate/code/confirm",
                         {"code": code}, content_type="application/json")
        reponse = self.client.post("/api/v1/moi/supprimer", {"confirmation": "SUPPRIMER"},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 204)
        self.assertFalse(get_user_model().objects.filter(pk=user.pk).exists())

    def test_api_refus_409_garde_la_session(self):
        """Point 18 : une suppression refusee ne deconnecte pas le membre."""
        user = UserFactory(verifie=True)
        CourseFactory(proprietaire=user)
        self.client.force_login(user)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post("/_allauth/browser/v1/auth/reauthenticate/code/request",
                             {"email": user.email}, content_type="application/json")
        code = re.search(r"^\s{4}(\S+)\s*$", mail.outbox[-1].body, re.M).group(1)
        self.client.post("/_allauth/browser/v1/auth/reauthenticate/code/confirm",
                         {"code": code}, content_type="application/json")
        reponse = self.client.post("/api/v1/moi/supprimer", {"confirmation": "SUPPRIMER"},
                                   content_type="application/json")
        self.assertEqual((reponse.status_code, reponse.json()["code"]),
                         (409, "course_non_terminee"))
        self.assertEqual(self.client.get("/api/v1/moi").status_code, 200)


@override_settings(MAILS_SYNCHRONES=True)
class PurgeTests(TestCase):
    def test_courses_passees(self):
        ancienne = CourseFactory(date_course=timezone.localdate() - 400 * J,
                                 date_fermeture_inscriptions=timezone.localdate() - 410 * J)
        AnnonceEquipierFactory(course=ancienne)
        ConversationFactory(course=ancienne)
        recente = AnnonceEquipierFactory()
        self.assertIn("[simulation]", lancer("--simulation"))
        self.assertEqual(AnnonceEquipier.objects.count(), 3)
        lancer()
        self.assertEqual(list(AnnonceEquipier.objects.all()), [recente])
        self.assertFalse(Conversation.objects.filter(course=ancienne).exists())
        ancienne.refresh_from_db()  # la course reste

    def test_comptes_inactifs(self):
        maintenant = timezone.now()
        inactif = UserFactory(date_joined=maintenant - 4 * 365 * J,
                              derniere_activite_le=maintenant - 4 * 365 * J)
        proprietaire = CourseFactory().proprietaire
        get_user_model().objects.filter(pk=proprietaire.pk).update(
            derniere_activite_le=maintenant - 4 * 365 * J, date_joined=maintenant - 4 * 365 * J)
        with self.captureOnCommitCallbacks(execute=True):
            lancer()
        inactif.refresh_from_db()
        self.assertIsNotNone(inactif.avertissement_inactivite_le)
        self.assertIn("sera supprimé", mail.outbox[0].body)
        get_user_model().objects.filter(pk__in=[inactif.pk, proprietaire.pk]).update(
            avertissement_inactivite_le=maintenant - 31 * J)
        sortie = lancer()
        self.assertFalse(get_user_model().objects.filter(pk=inactif.pk).exists())
        self.assertTrue(get_user_model().objects.filter(pk=proprietaire.pk).exists())
        self.assertIn("a reaffecter : 1", sortie)

    def test_activite_annule_l_avertissement(self):
        from comptes.activite import noter
        user = UserFactory(avertissement_inactivite_le=timezone.now())
        noter(user)
        user.refresh_from_db()
        self.assertIsNone(user.avertissement_inactivite_le)
        self.assertIsNotNone(user.derniere_activite_le)
