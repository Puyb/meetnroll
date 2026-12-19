import datetime

from allauth.account.models import EmailAddress
from django.contrib.admin.models import CHANGE, LogEntry
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from comptes.factories import UserFactory
from courses.factories import CourseFactory
from courses.models import Course
from courses.services import dupliquer_course
from mails.models import MailLog

J = datetime.timedelta(days=1)


def dupliquer(source, proprietaire, uid="copie"):
    aujourd_hui = timezone.localdate()
    return dupliquer_course(source, proprietaire, nom="Copie", uid=uid,
                            date_course=aujourd_hui + 400 * J,
                            date_fermeture_inscriptions=aujourd_hui + 380 * J)


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class ActivationOfficeTests(TestCase):
    def setUp(self):
        self.alice = UserFactory(email="alice@example.com")
        self.bob = UserFactory(email="bob@example.com")

    def dupliquer(self, source, proprietaire, uid="copie"):
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            return dupliquer(source, proprietaire, uid)

    def test_source_active_meme_proprietaire(self):
        source = CourseFactory(proprietaire=self.alice, active=True, publiee=True)
        copie = self.dupliquer(source, self.alice)
        self.assertTrue(copie.active)
        self.assertFalse(copie.publiee)
        self.assertEqual([m.to for m in mail.outbox], [["admin@example.com"]])
        self.assertIn("activée d'office", mail.outbox[0].subject)
        self.assertIn(source.nom, mail.outbox[0].body)
        self.assertFalse(MailLog.objects.filter(type="course_activee").exists())
        self.assertTrue(MailLog.objects.filter(type="course_activee_office").exists())

    def test_source_inactive(self):
        source = CourseFactory(proprietaire=self.alice, active=False)
        copie = self.dupliquer(source, self.alice)
        self.assertFalse(copie.active)
        self.assertEqual(len(mail.outbox), 1)  # vide avant la duplication
        self.assertIn("à activer", mail.outbox[0].subject)
        self.assertIn(copie.nom, mail.outbox[0].subject)

    def test_source_active_autre_proprietaire(self):
        # Cas du service seul : l'API ne laisse dupliquer que ses propres courses.
        source = CourseFactory(proprietaire=self.alice, active=True)
        copie = self.dupliquer(source, self.bob)
        self.assertFalse(copie.active)
        self.assertTrue(MailLog.objects.filter(type="course_nouvelle").exists())

    def test_reaffectation_puis_duplication(self):
        source = CourseFactory(proprietaire=self.alice, active=True, uid="y")
        source.proprietaire = self.bob
        source.save()
        copie = self.dupliquer(source, self.bob)
        self.assertTrue(copie.active)
        self.assertEqual(copie.proprietaire, self.bob)


@override_settings(MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
class ApiTests(TestCase):
    def test_duplication_par_l_api_et_404_apres_reaffectation(self):
        alice, bob = UserFactory(), UserFactory()
        for user in (alice, bob):
            EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
        source = CourseFactory(proprietaire=alice, active=True, uid="y")
        aujourd_hui = timezone.localdate()
        corps = {"nom": "Y 2", "uid": "y-2", "date_course": str(aujourd_hui + 400 * J),
                 "date_fermeture_inscriptions": str(aujourd_hui + 380 * J)}

        self.client.force_login(alice)
        reponse = self.client.post("/api/v1/courses/y/dupliquer", corps,
                                   content_type="application/json")
        self.assertEqual(reponse.json()["etat_affiche"], "activee_non_publiee")

        source.proprietaire = bob
        source.save()
        self.assertEqual(self.client.get("/api/v1/courses/y/gestion").status_code, 404)
        self.assertNotIn("y", [c["uid"] for c in self.client.get("/api/v1/mes-courses").json()])
        self.client.force_login(bob)
        corps.update(uid="y-3")
        reponse = self.client.post("/api/v1/courses/y/dupliquer", corps,
                                   content_type="application/json")
        self.assertTrue(reponse.json()["active"])


class AdminReaffectationTests(TestCase):
    def setUp(self):
        self.admin = UserFactory(is_staff=True, is_superuser=True)
        self.client.force_login(self.admin)

    def test_proprietaire_avec_recherche_par_email(self):
        course = CourseFactory()
        reponse = self.client.get(reverse("admin:courses_course_change", args=[course.pk]))
        self.assertContains(reponse, "admin-autocomplete")
        nouveau = UserFactory(email="releve@example.com")
        reponse = self.client.get(reverse("admin:autocomplete"), {
            "term": "releve", "app_label": "courses", "model_name": "course",
            "field_name": "proprietaire"})
        self.assertEqual([r["id"] for r in reponse.json()["results"]], [str(nouveau.pk)])

    def test_course_sans_proprietaire_filtrable_et_reaffectable(self):
        orpheline = CourseFactory(terminee=True)
        orpheline.proprietaire.delete()
        CourseFactory()
        liste = reverse("admin:courses_course_changelist")
        reponse = self.client.get(liste + "?proprietaire=sans")
        self.assertEqual(list(reponse.context["cl"].result_list), [orpheline])

        nouveau = UserFactory()
        orpheline.refresh_from_db()
        orpheline.proprietaire = nouveau
        orpheline.save()
        self.assertIn(orpheline, Course.objects.de(nouveau))

    def test_reaffectation_tracee_dans_le_journal(self):
        course = CourseFactory()
        nouveau = UserFactory()
        url = reverse("admin:courses_course_change", args=[course.pk])
        formulaire = self.client.get(url).context["adminform"].form
        donnees = {nom: valeur for nom, valeur in formulaire.initial.items()
                   if valeur is not None and nom != "logo"}
        donnees.update({
            "proprietaire": nouveau.pk, "pays": "FR",
            "date_course": course.date_course.isoformat(),
            "date_fermeture_inscriptions": course.date_fermeture_inscriptions.isoformat(),
            "categories-TOTAL_FORMS": 0, "categories-INITIAL_FORMS": 0,
        })
        for booleen in ("active", "publiee", "modele"):
            if not donnees.get(booleen):
                donnees.pop(booleen, None)
        reponse = self.client.post(url, donnees)
        self.assertEqual(reponse.status_code, 302, getattr(reponse, "context", None)
                         and reponse.context["adminform"].form.errors)
        course.refresh_from_db()
        self.assertEqual(course.proprietaire, nouveau)
        self.assertTrue(LogEntry.objects.filter(object_id=str(course.pk),
                                                action_flag=CHANGE).exists())
