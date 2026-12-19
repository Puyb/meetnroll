from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from comptes.factories import UserFactory
from courses.factories import CourseFactory
from courses.models import Course
from mails.models import MailLog


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin1@example.com", "admin2@example.com"],
                   SITE_URL="https://meet.example")
class ActivationTests(TestCase):
    def creer(self, **kwargs):
        with self.captureOnCommitCallbacks(execute=True):
            return CourseFactory(**{"active": False, **kwargs})

    def enregistrer(self, course):
        with self.captureOnCommitCallbacks(execute=True):
            course.save()

    def test_creation_previent_chaque_admin(self):
        proprietaire = UserFactory(email="orga@example.com")
        course = self.creer(nom="6h de Paris", uid="6h-de-paris-2027", proprietaire=proprietaire)
        self.assertEqual(sorted(m.to[0] for m in mail.outbox),
                         ["admin1@example.com", "admin2@example.com"])
        message = mail.outbox[0]
        self.assertIn("6h de Paris", message.subject)
        self.assertIn("orga@example.com", message.body)
        self.assertIn(f"https://meet.example/admin/courses/course/{course.pk}/change/",
                      message.body)
        self.assertEqual(MailLog.objects.filter(type="course_nouvelle").count(), 2)

    def test_creation_deja_active_ne_previent_pas_l_admin(self):
        with self.captureOnCommitCallbacks(execute=True):
            CourseFactory(active=True)
        self.assertEqual(mail.outbox, [])

    def test_activation_previent_le_proprietaire_une_seule_fois(self):
        proprietaire = UserFactory(email="orga@example.com", langue="en")
        course = self.creer(proprietaire=proprietaire, publiee=False, nom="Roller 6h")
        mail.outbox.clear()
        course.active = True
        self.enregistrer(course)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["orga@example.com"])
        self.assertIn("activated", message.subject)  # langue du proprietaire
        self.assertIn(f"/mes-courses/{course.uid}", message.body)
        self.assertEqual(MailLog.objects.get(type="course_activee").utilisateur, proprietaire)

        self.enregistrer(course)  # reenregistrer une course deja active
        course.nom = "Autre nom"
        self.enregistrer(course)
        self.assertEqual(len(mail.outbox), 1)

    def test_activation_course_publiee_donne_le_lien_public(self):
        course = self.creer(publiee=True)
        mail.outbox.clear()
        course.active = True
        self.enregistrer(course)
        self.assertIn(f"https://meet.example/courses/{course.uid}", mail.outbox[0].body)

    def test_desactivation_n_envoie_rien(self):
        course = CourseFactory(active=True)
        course.active = False
        self.enregistrer(course)
        self.assertEqual(mail.outbox, [])

    def test_visible_seulement_si_activee_et_publiee(self):
        course = self.creer(publiee=False)
        course.active = True
        self.enregistrer(course)
        self.assertNotIn(course, Course.objects.visibles())
        course.publiee = True
        self.enregistrer(course)
        self.assertIn(course, Course.objects.visibles())


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class AdminTests(TestCase):
    def setUp(self):
        self.client.force_login(UserFactory(is_staff=True, is_superuser=True))

    def test_action_activer(self):
        courses = [CourseFactory(active=False) for _ in range(2)]
        deja_active = CourseFactory(active=True)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            reponse = self.client.post(reverse("admin:courses_course_changelist"), {
                "action": "activer",
                "_selected_action": [c.pk for c in [*courses, deja_active]],
            })
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(Course.objects.filter(active=True).count(), 3)
        self.assertEqual(sorted(m.to[0] for m in mail.outbox),
                         sorted(c.proprietaire.email for c in courses))

    def test_action_desactiver(self):
        course = CourseFactory(active=True)
        self.client.post(reverse("admin:courses_course_changelist"),
                         {"action": "desactiver", "_selected_action": [course.pk]})
        course.refresh_from_db()
        self.assertFalse(course.active)

    def test_courses_en_attente_en_tete(self):
        active = CourseFactory(active=True)
        en_attente = CourseFactory(active=False)
        reponse = self.client.get(reverse("admin:courses_course_changelist"))
        liste = list(reponse.context["cl"].result_list)
        self.assertLess(liste.index(en_attente), liste.index(active))

    def test_filtre_periode_et_fiche(self):
        course = CourseFactory(close=True)
        CourseFactory()
        reponse = self.client.get(reverse("admin:courses_course_changelist") + "?periode=close")
        self.assertEqual(list(reponse.context["cl"].result_list), [course])
        reponse = self.client.get(reverse("admin:courses_course_change", args=[course.pk]))
        self.assertEqual(reponse.status_code, 200)
