import datetime
from io import StringIO

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
from comptes.desinscription import jeton
from comptes.models import User
from courses.factories import CourseFactory
from mails.models import AdresseSuspendue, MailLog
from matchmaking.digests import PAR_ANNONCE, candidats, envoyer_digest
from matchmaking.models import Suggestion
from matchmaking.services import recalculer_course


def verifier(user):
    EmailAddress.objects.update_or_create(user=user, email=user.email,
                                          defaults={"verified": True, "primary": True})


@override_settings(MAILS_SYNCHRONES=True)
class DigestTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller", nom="24h du Mans 2027")
        self.equipe = AnnonceEquipeFactory(course=self.course)
        self.equipier = AnnonceEquipierFactory(course=self.course)
        recalculer_course(self.course)
        self.capitaine = self.equipe.profil.responsable
        self.user = self.equipier.profil.user
        verifier(self.capitaine)
        verifier(self.user)

    def test_envoi_contenu_et_marquage(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(envoyer_digest(self.user), 1)
        message = mail.outbox[-1]
        self.assertEqual(message.subject, "1 nouvelle suggestion pour 24h du Mans 2027")
        self.assertIn(self.equipe.profil.nom, message.body)
        self.assertIn("Même objectif", message.body)
        self.assertIn("/courses/roller/equipes/", message.body)
        self.assertIn("chaque semaine", message.body)
        self.assertNotIn(str(self.equipier.profil.date_naissance), message.body)
        self.assertIn("List-Unsubscribe=One-Click", message.extra_headers.values())
        self.assertIn("/api/v1/comptes/desinscription/", message.extra_headers["List-Unsubscribe"])
        self.assertEqual(MailLog.objects.filter(type="digest_suggestions").count(), 1)
        suggestion = Suggestion.objects.get()
        self.assertIsNotNone(suggestion.notifiee_equipier_le)
        self.assertIsNone(suggestion.notifiee_equipe_le)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.dernier_digest_le)
        # Rien de nouveau : pas de second digest
        self.assertEqual(envoyer_digest(self.user), 0)

    def test_pluriel_et_limite_par_annonce(self):
        for _i in range(PAR_ANNONCE + 1):
            AnnonceEquipierFactory(course=self.course)
        recalculer_course(self.course)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(envoyer_digest(self.capitaine), PAR_ANNONCE + 2)
        message = mail.outbox[-1]
        self.assertTrue(message.subject.startswith("7 nouvelles suggestions"))
        self.assertIn("et 2 autres", message.body)
        self.assertEqual(Suggestion.objects.filter(notifiee_equipe_le__isnull=True).count(), 0)

    def test_selection(self):
        self.assertEqual({u.pk for u in candidats()}, {self.capitaine.pk, self.user.pk})
        # Frequence jamais
        User.objects.filter(pk=self.user.pk).update(frequence_suggestions="jamais")
        self.assertEqual({u.pk for u in candidats()}, {self.capitaine.pk})
        # Adresse suspendue
        AdresseSuspendue.objects.create(email=self.capitaine.email, raison="bounce_definitif")
        self.assertEqual(candidats(), [])

    def test_intervalles(self):
        maintenant = timezone.now()
        User.objects.filter(pk=self.user.pk).update(
            dernier_digest_le=maintenant - datetime.timedelta(days=6, hours=19))
        self.assertNotIn(self.user.pk, {u.pk for u in candidats(maintenant)})
        User.objects.filter(pk=self.user.pk).update(
            dernier_digest_le=maintenant - datetime.timedelta(days=6, hours=21))
        self.assertIn(self.user.pk, {u.pk for u in candidats(maintenant)})
        User.objects.filter(pk=self.user.pk).update(
            frequence_suggestions="quotidienne",
            dernier_digest_le=maintenant - datetime.timedelta(hours=21))
        self.assertIn(self.user.pk, {u.pk for u in candidats(maintenant)})

    def test_commande(self):
        sortie = StringIO()
        call_command("envoie_digests", "--dry-run", stdout=sortie)
        self.assertIn("2 destinataire(s)", sortie.getvalue())
        self.assertEqual(len(mail.outbox), 0)
        call_command("envoie_digests", "--user", self.user.email, stdout=StringIO())
        self.assertEqual(MailLog.objects.filter(type="digest_suggestions").count(), 1)


class DesinscriptionTests(TestCase):
    def test_post_sans_session_ni_csrf(self):
        from django.test import Client

        from comptes.factories import UserFactory

        user = UserFactory()
        client = Client(enforce_csrf_checks=True)
        url = f"/api/v1/comptes/desinscription/{jeton(user)}"
        self.assertEqual(client.post(url).status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.frequence_suggestions, "jamais")
        self.assertEqual(client.post(url).status_code, 200)  # idempotent
        self.assertEqual(client.post("/api/v1/comptes/desinscription/faux").status_code, 400)

    def test_get_ne_desinscrit_pas(self):
        from comptes.factories import UserFactory

        user = UserFactory()
        reponse = self.client.get(f"/api/v1/comptes/desinscription/{jeton(user)}")
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith("/desinscription/"))
        user.refresh_from_db()
        self.assertEqual(user.frequence_suggestions, "hebdomadaire")

    def test_preferences(self):
        from comptes.factories import UserFactory

        self.client.force_login(UserFactory())
        self.assertEqual(self.client.get("/api/v1/comptes/preferences").json(),
                         {"frequence_suggestions": "hebdomadaire", "emails_retour_course": True})
        r = self.client.patch("/api/v1/comptes/preferences",
                              {"frequence_suggestions": "quotidienne"},
                              content_type="application/json")
        self.assertEqual(r.json()["frequence_suggestions"], "quotidienne")


@override_settings(MAILS_SYNCHRONES=True)
class ResumeGroupesTests(TestCase):
    def test_resume_pour_les_equipiers(self):
        from annonces.factories import ProfilEquipierFactory
        from courses.factories import CategorieFactory

        course = CourseFactory(uid="roller", nom="24h du Mans 2027")
        CategorieFactory(course=course, nom="Prestige mixte", sexe="X")
        equipe = AnnonceEquipeFactory(course=course)
        moi = AnnonceEquipierFactory(course=course)
        for _i in range(2):
            AnnonceEquipierFactory(course=course, profil=ProfilEquipierFactory(langues=["fr"]))
        recalculer_course(course)
        verifier(moi.profil.user)
        verifier(equipe.profil.responsable)
        with self.captureOnCommitCallbacks(execute=True):
            envoyer_digest(moi.profil.user)
        corps = mail.outbox[-1].body
        self.assertIn("Ils cherchent une équipe", corps)
        self.assertIn("3 équipiers cherchent en Prestige mixte (dont 3 parlent français)", corps)
        with self.captureOnCommitCallbacks(execute=True):
            envoyer_digest(equipe.profil.responsable)
        self.assertNotIn("Ils cherchent une équipe", mail.outbox[-1].body)
