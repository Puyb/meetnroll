import datetime
import io
import re
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from annonces.actualite import envoyer_rappels, jeton
from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
from annonces.models import AnnonceEquipier
from comptes.factories import UserFactory
from courses.factories import CourseFactory
from mails.models import MailLog

J = datetime.timedelta(days=1)


def lancer(commande, *args):
    sortie = io.StringIO()
    call_command(commande, *args, stdout=sortie)
    return sortie.getvalue()


@override_settings(MAILS_SYNCHRONES=True, SITE_URL="https://meet.example")
class RappelsTests(TestCase):
    def rappels(self, quand=None):
        with self.captureOnCommitCallbacks(execute=True):
            return envoyer_rappels(quand)

    def test_rien_avant_21_jours(self):
        AnnonceEquipierFactory(confirmee_le=timezone.now() - 20 * J)
        self.assertEqual(self.rappels(), {"rappels": 0, "desactivees": 0})

    def test_cycle_complet_et_idempotence(self):
        debut = timezone.now()
        annonce = AnnonceEquipierFactory(confirmee_le=debut - 22 * J, publique=False)
        self.assertEqual(self.rappels(debut)["rappels"], 1)
        self.assertEqual(self.rappels(debut)["rappels"], 0)  # relancee le meme jour
        annonce.refresh_from_db()
        self.assertEqual(annonce.rappels_sans_reponse, 1)
        message = mail.outbox[-1]
        self.assertIn("toujours d'actualité", message.subject)
        self.assertIn("privée", message.body)
        self.assertIn("https://meet.example/annonces/actualite/", message.body)

        self.assertEqual(self.rappels(debut + 22 * J)["rappels"], 1)  # deuxieme rappel
        self.assertEqual(self.rappels(debut + 30 * J)["rappels"], 0)
        self.assertEqual(self.rappels(debut + 44 * J), {"rappels": 0, "desactivees": 1})
        annonce.refresh_from_db()
        self.assertEqual(annonce.statut, "desactivee")
        self.assertEqual(MailLog.objects.filter(type="rappel_actualite").count(), 2)
        self.assertEqual(MailLog.objects.filter(type="annonce_desactivee_auto").count(), 1)
        self.assertIn("désactivée", mail.outbox[-1].subject)

    def test_exclusions(self):
        vieux = timezone.now() - 40 * J
        AnnonceEquipierFactory(confirmee_le=vieux, statut="desactivee")
        AnnonceEquipierFactory(confirmee_le=vieux, course=CourseFactory(close=True))
        equipe = AnnonceEquipeFactory(confirmee_le=vieux)
        self.assertEqual(self.rappels()["rappels"], 1)
        self.assertEqual(MailLog.objects.get().utilisateur, equipe.auteur)

    def test_commande(self):
        AnnonceEquipierFactory(confirmee_le=timezone.now() - 30 * J)
        with self.captureOnCommitCallbacks(execute=True):
            sortie = lancer("envoie_rappels_actualite")
        self.assertIn("Rappels envoyes : 1", sortie)


class LiensTests(TestCase):
    def test_confirmer_sans_connexion(self):
        annonce = AnnonceEquipierFactory(rappels_sans_reponse=2)
        valeur = jeton(annonce, "confirmer")
        reponse = self.client.get("/api/v1/annonces/actualite", {"jeton": valeur})
        self.assertEqual(reponse.json()["action"], "confirmer")
        annonce.refresh_from_db()
        self.assertEqual(annonce.rappels_sans_reponse, 2)  # le GET ne fait rien
        reponse = self.client.post("/api/v1/annonces/actualite", {"jeton": valeur},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 200)
        annonce.refresh_from_db()
        self.assertEqual(annonce.rappels_sans_reponse, 0)

    def test_desactiver_puis_reactiver(self):
        annonce = AnnonceEquipeFactory()
        self.client.post("/api/v1/annonces/actualite", {"jeton": jeton(annonce, "desactiver")},
                         content_type="application/json")
        annonce.refresh_from_db()
        self.assertEqual(annonce.statut, "desactivee")
        reponse = self.client.post("/api/v1/annonces/actualite",
                                   {"jeton": jeton(annonce, "reactiver")},
                                   content_type="application/json")
        self.assertEqual(reponse.json()["statut"], "active")

    def test_reactiver_inscriptions_closes(self):
        annonce = AnnonceEquipierFactory(statut="desactivee", course=CourseFactory(close=True))
        reponse = self.client.post("/api/v1/annonces/actualite",
                                   {"jeton": jeton(annonce, "reactiver")},
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 422)

    def test_jeton_invalide_ou_expire(self):
        annonce = AnnonceEquipierFactory()
        reponse = self.client.get("/api/v1/annonces/actualite", {"jeton": "falsifie"})
        self.assertEqual((reponse.status_code, reponse.json()["code"]), (400, "jeton_invalide"))
        valeur = jeton(annonce, "desactiver")
        falsifie = valeur.replace("desactiver", "x")[:-2] + "aa"
        self.assertEqual(self.client.get("/api/v1/annonces/actualite",
                                         {"jeton": falsifie}).status_code, 400)
        plus_tard = timezone.now() + 31 * J
        with mock.patch("django.core.signing.time.time", return_value=plus_tard.timestamp()):
            reponse = self.client.get("/api/v1/annonces/actualite", {"jeton": valeur})
        self.assertEqual(reponse.json()["code"], "jeton_expire")
        self.assertTrue(re.match(r"^[\w.:-]+$", valeur))


class ExpirationTests(TestCase):
    def test_expire_les_courses_fermees(self):
        close = CourseFactory(close=True)
        a = AnnonceEquipierFactory(course=close)
        b = AnnonceEquipeFactory(course=close, statut="desactivee")
        pourvue = AnnonceEquipierFactory(course=close, statut="pourvue")
        ouverte = AnnonceEquipierFactory()
        self.assertIn("Annonces expirees : 2", lancer("expire_annonces"))
        self.assertIn("Annonces expirees : 0", lancer("expire_annonces"))
        for annonce, statut in ((a, "expiree"), (b, "expiree"), (pourvue, "pourvue"),
                                (ouverte, "active")):
            annonce.refresh_from_db()
            self.assertEqual(annonce.statut, statut)

    def test_le_jour_de_la_fermeture(self):
        course = CourseFactory(date_fermeture_inscriptions=timezone.localdate(),
                               date_course=timezone.localdate() + 5 * J)
        annonce = AnnonceEquipierFactory(course=course)
        lancer("expire_annonces")
        annonce.refresh_from_db()
        self.assertEqual(annonce.statut, "expiree")


class PurgeTests(TestCase):
    def test_purge(self):
        ancien = timezone.now() - 8 * J
        non_verifie = UserFactory(date_joined=ancien)
        AnnonceEquipierFactory(profil__user=non_verifie)
        recent = UserFactory()
        verifie = UserFactory(date_joined=ancien, verifie=True)
        staff = UserFactory(date_joined=ancien, is_staff=True)
        self.assertIn("a supprimer : 1", lancer("purge_comptes_non_verifies", "--dry-run"))
        self.assertTrue(type(non_verifie).objects.filter(pk=non_verifie.pk).exists())
        sortie = lancer("purge_comptes_non_verifies")
        self.assertIn("supprimes : 1", sortie)
        self.assertNotIn("@", sortie)
        restants = set(type(non_verifie).objects.values_list("pk", flat=True))
        self.assertNotIn(non_verifie.pk, restants)
        self.assertTrue({recent.pk, verifie.pk, staff.pk} <= restants)
        self.assertFalse(AnnonceEquipier.objects.exists())
