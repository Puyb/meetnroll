import json

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.test import TestCase, override_settings

from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
from annonces.models import AnnonceEquipier
from comptes.factories import UserFactory
from courses.factories import CourseFactory
from messagerie import services
from messagerie.factories import ConversationFactory
from moderation.bannissement import bannir, debannir, est_bannie
from moderation.models import AdresseBannie, Signalement, Suspension
from moderation.suspensions import lever_suspension, suspendre_annonce


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class ProprietaireTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.proprietaire = self.course.proprietaire
        self.proprietaire.save()
        from allauth.account.models import EmailAddress
        EmailAddress.objects.create(user=self.proprietaire, email=self.proprietaire.email,
                                    verified=True, primary=True)
        self.annonce = AnnonceEquipierFactory(course=self.course)
        self.client.force_login(self.proprietaire)

    def post(self, chemin, donnees=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(f"/api/v1/courses/roller/annonces/equipier/{self.annonce.pk}"
                                    f"/{chemin}", donnees or {}, content_type="application/json")

    def test_suspendre_sans_signalement(self):
        self.assertEqual(self.post("suspendre", {"motif": ""}).status_code, 422)
        self.assertEqual(self.post("suspendre", {"motif": "Annonce hors sujet"}).status_code,
                         204)
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.statut, "suspendue")
        suspension = Suspension.objects.get()
        self.assertEqual((suspension.origine, suspension.auteur),
                         ("proprietaire_course", self.proprietaire))
        auteur = [m for m in mail.outbox if m.to == [self.annonce.auteur.email]][0]
        self.assertIn("Annonce hors sujet", auteur.body)
        self.assertNotIn(self.proprietaire.email, auteur.body)
        self.assertTrue(any(m.to == ["admin@example.com"] for m in mail.outbox))

    def test_autre_course_404(self):
        autre = AnnonceEquipierFactory()
        reponse = self.client.post(f"/api/v1/courses/{autre.course.uid}/annonces/equipier/"
                                   f"{autre.pk}/suspendre", {"motif": "x"},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 404)
        reponse = self.client.post(f"/api/v1/courses/roller/annonces/equipier/{autre.pk}"
                                   "/suspendre", {"motif": "x"}, content_type="application/json")
        self.assertEqual(reponse.status_code, 404)

    def test_reviser_suspension_auto_et_page(self):
        contenu = ContentType.objects.get_for_model(self.annonce)
        for motif in ("spam", "spam", "faux_profil"):
            Signalement.objects.create(auteur=UserFactory(), cible_type=contenu,
                                       cible_id=self.annonce.pk, course=self.course,
                                       motif=motif, commentaire="secret du signaleur")
        suspendre_annonce(self.annonce, Suspension.Origine.AUTO, notifier=False)
        page = self.client.get("/api/v1/courses/roller/moderation").json()
        self.assertEqual(page["a_traiter"], 1)
        element = page["a_examiner"][0]
        self.assertEqual(element["motifs"], {"spam": 2, "faux_profil": 1})
        self.assertTrue(element["suspension"]["peut_reviser"])
        texte = json.dumps(page)
        self.assertNotIn("secret du signaleur", texte)
        self.assertNotIn("date_naissance", texte)
        self.assertNotIn(self.annonce.auteur.email, texte)
        self.assertEqual(self.post("maintenir", {"note": "Confirmé"}).status_code, 204)
        self.assertIn("reste suspendue", mail.outbox[-2].subject + mail.outbox[-1].subject)
        self.assertEqual(self.post("lever").status_code, 204)
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.statut, "active")
        mes_courses = self.client.get("/api/v1/mes-courses").json()
        self.assertEqual(mes_courses[0]["moderation_a_traiter"], 1)  # signalements actifs

    def test_suspension_admin_non_revisable_par_le_proprietaire(self):
        suspendre_annonce(self.annonce, Suspension.Origine.ADMIN,
                          auteur=UserFactory(is_superuser=True), motif="x", notifier=False)
        self.assertEqual(self.post("lever").status_code, 404)

    def test_fiche_indique_le_proprietaire(self):
        fiche = self.client.get(f"/api/v1/annonces-equipiers/{self.annonce.pk}").json()
        self.assertTrue(fiche["est_proprietaire_course"])


class LeveeTests(TestCase):
    def test_levee_apres_fermeture_expire(self):
        annonce = AnnonceEquipeFactory(course=CourseFactory(close=True))
        suspendre_annonce(annonce, Suspension.Origine.ADMIN, motif="x", notifier=False)
        lever_suspension(annonce, UserFactory(is_superuser=True))
        annonce.refresh_from_db()
        self.assertEqual(annonce.statut, "expiree")
        self.assertIsNotNone(Suspension.objects.get().levee_le)


@override_settings(MAILS_SYNCHRONES=True, BANNISSEMENT_CLE="cle-de-test")
class BannissementTests(TestCase):
    def test_effets_du_bannissement(self):
        conversation = ConversationFactory()
        banni = conversation.profil_equipier.user
        banni.email = "Jean.Dupont+mnr@gmail.com"
        banni.save()
        participant = conversation.participants.get(user=banni)
        jeton = participant.jeton_reponse
        self.client.force_login(banni)
        admin = UserFactory(is_superuser=True)
        with self.captureOnCommitCallbacks(execute=True):
            bannir(banni, admin, "Comportement abusif")
        banni.refresh_from_db()
        self.assertFalse(banni.is_active)
        self.assertEqual(self.client.get("/api/v1/moi").status_code, 401)  # session fermee
        annonce = AnnonceEquipier.objects.get(profil__user=banni)
        self.assertEqual(annonce.statut, "suspendue")
        participant.refresh_from_db()
        self.assertNotEqual(participant.jeton_reponse, jeton)
        self.assertIn("Comportement abusif", mail.outbox[-1].body)
        nombre = len(mail.outbox)
        from messagerie.services import ContactRefuse
        with self.assertRaises(ContactRefuse):
            services.envoyer_message(conversation.profil_equipe.responsable, conversation, "x")
        import mails as module_mails
        with self.captureOnCommitCallbacks(execute=True):
            module_mails.envoyer(destinataire=banni.email, sujet="s", gabarit="compte/generique",
                                 contexte={"corps": "x", "sujet": "s"}, type="notification",
                                 utilisateur=banni)
        self.assertEqual(len(mail.outbox), nombre)  # plus rien ne part
        # Adresse bannie, y compris variantes Gmail, meme apres suppression du compte.
        self.assertTrue(est_bannie("jeandupont@googlemail.com"))
        self.assertFalse(AdresseBannie.objects.filter(empreinte__contains="@").exists())
        banni.delete()
        reponse = self.client.post("/_allauth/browser/v1/auth/signup", {
            "email": "jean.dupont+autre@gmail.com", "majeur": True},
            content_type="application/json")
        self.assertEqual(reponse.status_code, 400)
        self.assertIn("ne peut pas être utilisée", json.dumps(reponse.json(), ensure_ascii=False))

    def test_debannir(self):
        user = AnnonceEquipierFactory().profil.user
        bannir(user, None, "x")
        debannir(user)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertFalse(est_bannie(user.email))
        self.assertEqual(AnnonceEquipier.objects.get(profil__user=user).statut, "suspendue")
        self.assertTrue(get_user_model().objects.filter(pk=user.pk).exists())


class AdminTests(TestCase):
    def test_actions_avec_motif(self):
        admin = UserFactory(is_staff=True, is_superuser=True)
        self.client.force_login(admin)
        annonce = AnnonceEquipierFactory()
        url = "/admin/annonces/annonceequipier/"
        page = self.client.post(url, {"action": "action_suspendre",
                                      "_selected_action": [annonce.pk]})
        self.assertContains(page, "Motif")
        self.client.post(url, {"action": "action_suspendre", "_selected_action": [annonce.pk],
                               "confirmer": "1", "motif": "Décision de l'admin"})
        annonce.refresh_from_db()
        self.assertEqual(annonce.statut, "suspendue")
        reponse = self.client.get("/admin/moderation/adressebannie/", {"verifier": "x@y.z"})
        self.assertContains(reponse, "non bannie")
