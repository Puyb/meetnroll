import json
from unittest import mock

from allauth.account.models import EmailAddress
from allauth.account.signals import email_confirmed
from django.core import mail
from django.test import TestCase, override_settings

from annonces.factories import AnnonceEquipierFactory
from comptes.factories import UserFactory
from courses.models import Course, InvitationProprietaire
from integration.courses import code_pays
from integration.tests.test_socle import ACTIVE

CLE = "6hdeparis/2027"
URL = f"/api/v1/integration/courses/{CLE}"


def message(**extra):
    return {
        "nom": "6h de Paris 2027", "organisateur": "Paris Roller", "ville": "Paris",
        "pays": "France", "url": "https://6h.example", "description": "La course",
        "date_course": "2027-09-12", "date_fermeture_inscriptions": "2027-09-01",
        "enduroller_active": False, "email_invitation": "orga@example.com",
        "categories": [
            {"code": "MIX", "nom": "Mixte", "min_equipiers": 3, "max_equipiers": 6,
             "sexe": "X"},
            {"code": "FEM", "nom": "Femmes", "min_equipiers": 3, "max_equipiers": 6,
             "sexe": "F", "min_age": 18},
        ],
        **extra,
    }


@override_settings(**ACTIVE, MAILS_SYNCHRONES=True, ADMIN_EMAILS=["admin@example.com"])
@mock.patch("integration.courses.telecharger_logo")
class SynchronisationTests(TestCase):
    def put(self, corps):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.put(URL, json.dumps(corps), content_type="application/json",
                                   HTTP_AUTHORIZATION="Bearer cle-de-test")

    def test_creation_avec_invitation_puis_attribution(self, _logo):
        reponse = self.put(message())
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertEqual(reponse.json()["statut"], "invitation_envoyee")
        course = Course.objects.get()
        self.assertEqual((course.uid, course.enduroller_key, course.pays.code),
                         ("6hdeparis-2027", CLE, "FR"))
        self.assertIsNone(course.proprietaire)
        self.assertFalse(course.active)
        self.assertFalse(course.publiee)
        self.assertEqual(course.lien_organisation, "officiel")
        self.assertEqual([c.code for c in course.categories.order_by("ordre")], ["MIX", "FEM"])
        sujets = [m.subject for m in mail.outbox]
        self.assertTrue(any("vous attend" in s for s in sujets))  # invitation
        self.assertIn("orga@example.com", [m.to[0] for m in mail.outbox])
        self.assertIn("admin@example.com", [m.to[0] for m in mail.outbox])  # nouvelle course
        # Le compte cree avec cette adresse devient proprietaire
        user = UserFactory(email="orga@example.com")
        adresse = EmailAddress.objects.create(user=user, email=user.email, verified=True)
        email_confirmed.send(sender=EmailAddress, request=None, email_address=adresse)
        course.refresh_from_db()
        self.assertEqual(course.proprietaire, user)
        self.assertIsNotNone(InvitationProprietaire.objects.get().acceptee_le)

    def test_compte_existant_et_activation_office(self, _logo):
        user = UserFactory(email="orga@example.com")
        reponse = self.put(message(enduroller_active=True))
        self.assertEqual(reponse.json()["statut"], "proprietaire_existant")
        course = Course.objects.get()
        self.assertEqual(course.proprietaire, user)
        self.assertTrue(course.active)
        self.assertFalse(course.publiee)
        admin = [m for m in mail.outbox if m.to == ["admin@example.com"]]
        self.assertIn("enduroller", admin[0].body)
        self.assertFalse(any("activée" in m.subject and m.to == [user.email]
                             for m in mail.outbox))

    def test_mise_a_jour_idempotente(self, _logo):
        self.put(message())
        course = Course.objects.get()
        course.uid = "ma-course"
        course.publiee = True
        course.save()
        mixte = course.categories.get(code="MIX")
        mixte.epreuve, mixte.patins, mixte.max_age = "6h", "quad", 60
        mixte.save()
        AnnonceEquipierFactory(course=course).categories.set([course.categories.get(code="FEM")])
        corps = message(nom="6h de Paris (nouveau nom)", categories=[
            {"code": "MIX", "nom": "Mixte !", "min_equipiers": 2, "max_equipiers": 6,
             "sexe": "X"},
            {"code": "VET", "nom": "Vétérans", "min_equipiers": 3, "max_equipiers": 5,
             "min_age": 40}])
        reponse = self.put(corps)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.json()["categories_orphelines"], ["FEM"])
        self.assertEqual(reponse.json()["uid"], "ma-course")
        self.assertEqual(Course.objects.count(), 1)
        course.refresh_from_db()
        self.assertEqual((course.uid, course.nom, course.publiee),
                         ("ma-course", "6h de Paris (nouveau nom)", True))
        mixte.refresh_from_db()
        self.assertEqual((mixte.nom, mixte.min_equipiers, mixte.epreuve, mixte.patins,
                          mixte.max_age), ("Mixte !", 2, "6h", "quad", 60))
        self.assertEqual(sorted(course.categories.values_list("code", flat=True)),
                         ["FEM", "MIX", "VET"])

    def test_activation_a_la_mise_a_jour_sauf_refus_de_l_admin(self, _logo):
        self.put(message())
        self.put(message(enduroller_active=True))
        course = Course.objects.get()
        self.assertTrue(course.active)
        course.active = False  # desactivee par l'admin
        course.save()
        self.put(message(enduroller_active=True))
        course.refresh_from_db()
        self.assertFalse(course.active)
        self.assertTrue(course.activation_office_refusee)
        self.put(message(enduroller_active=False))
        course.refresh_from_db()
        self.assertFalse(course.active)

    def test_dates_incoherentes_400(self, _logo):
        reponse = self.put(message(date_fermeture_inscriptions="2027-10-01"))
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(reponse.json()["erreur"], "validation")
        self.assertIn("date_fermeture_inscriptions", reponse.json()["detail"])
        self.assertFalse(Course.objects.exists())

    def test_collision_d_uid(self, _logo):
        from courses.factories import CourseFactory

        CourseFactory(uid="6hdeparis-2027")
        self.put(message())
        self.assertEqual(Course.objects.get(enduroller_key=CLE).uid, "6hdeparis-2027-2")

    def test_sans_configuration_404(self, _logo):
        with self.settings(INTEGRATION_API_KEY=""):
            self.assertEqual(self.put(message()).status_code, 404)


class PaysTests(TestCase):
    def test_correspondance(self):
        self.assertEqual(code_pays("BE"), "BE")
        self.assertEqual(code_pays("Belgique"), "BE")
        self.assertEqual(code_pays("Germany"), "DE")
        self.assertEqual(code_pays("Atlantide"), "FR")
        self.assertEqual(code_pays(""), "FR")
