import datetime

from django.core import mail
from django.test import TestCase, override_settings

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
)
from comptes.desinscription import desinscrire, jeton
from courses.factories import CourseFactory
from mails.models import AdresseSuspendue

AUJOURD = datetime.date.today()


@override_settings(MAILS_SYNCHRONES=True)
class PrevenirAnciensTests(TestCase):
    def setUp(self):
        self.origine = CourseFactory(uid="mans-2026", nom="24h 2026", publiee=True)
        self.equipier = AnnonceEquipierFactory(course=self.origine, publique=False)
        self.capitaine = AnnonceEquipeFactory(course=self.origine).profil.responsable
        # Deux equipes du meme responsable : un seul e-mail, deux boutons
        deuxieme = ProfilEquipeFactory(responsable=self.capitaine, nom="Les Seconds")
        AnnonceEquipeFactory(course=self.origine, profil=deuxieme)
        self.nouvelle = CourseFactory(uid="mans-2027", nom="24h 2027",
                                      proprietaire=self.origine.proprietaire,
                                      dupliquee_de=self.origine, publiee=False)
        mail.outbox.clear()

    def publier(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.nouvelle.publiee = True
            self.nouvelle.save()

    def mails_retour(self):
        return [m for m in mail.outbox if "est en ligne" in m.subject]

    def test_envoi_unique_a_la_premiere_visibilite(self):
        self.publier()
        envoyes = self.mails_retour()
        self.assertEqual(sorted(m.to[0] for m in envoyes),
                         sorted([self.equipier.profil.user.email, self.capitaine.email]))
        pour_capitaine = [m for m in envoyes if m.to == [self.capitaine.email]][0]
        self.assertIn("Publier l'annonce de Les Seconds", pour_capitaine.body)
        self.assertEqual(pour_capitaine.body.count("/courses/mans-2027/publier/equipe?equipe="), 2)
        self.assertIn("List-Unsubscribe", pour_capitaine.extra_headers)
        self.nouvelle.refresh_from_db()
        self.assertIsNotNone(self.nouvelle.anciens_prevenus_le)
        # Depublier puis republier : pas de second envoi
        mail.outbox.clear()
        self.nouvelle.publiee = False
        self.nouvelle.save()
        self.publier()
        self.assertEqual(self.mails_retour(), [])

    def test_exclusions(self):
        AnnonceEquipierFactory(course=self.nouvelle, profil=self.equipier.profil)  # deja la
        AdresseSuspendue.objects.create(email=self.capitaine.email, raison="bounce_definitif")
        self.publier()
        self.assertEqual(self.mails_retour(), [])

    def test_preference_et_desinscription(self):
        self.assertTrue(desinscrire(jeton(self.capitaine, "retour_course")))
        self.capitaine.refresh_from_db()
        self.assertFalse(self.capitaine.emails_retour_course)
        self.assertEqual(self.capitaine.frequence_suggestions, "hebdomadaire")
        self.publier()
        self.assertEqual([m.to[0] for m in self.mails_retour()],
                         [self.equipier.profil.user.email])

    def test_course_inactive_ou_close_rien(self):
        self.nouvelle.active = False
        self.nouvelle.save()
        self.publier()
        self.assertEqual(self.mails_retour(), [])
