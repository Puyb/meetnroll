from django.core import mail
from django.test import TestCase, override_settings

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from courses.factories import CategorieFactory, CourseFactory
from matchmaking.digests import candidats, envoyer_digest
from matchmaking.invitations import invitations_pour
from matchmaking.models import InvitationFormation


@override_settings(MAILS_SYNCHRONES=True)
class InvitationsTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller", nom="24h du Mans 2027")
        self.mixte = CategorieFactory(course=self.course, nom="Prestige mixte", sexe="X",
                                      min_equipiers=2)
        self.annonces = [AnnonceEquipierFactory(
            course=self.course, profil=ProfilEquipierFactory(langues=["fr"]))
            for _i in range(3)]
        self.moi = self.annonces[0]
        self.user = self.moi.profil.user

    def test_digest_sans_suggestion_mais_avec_invitation(self):
        self.assertIn(self.user.pk, {u.pk for u in candidats()})
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(envoyer_digest(self.user), 1)
        corps = mail.outbox[-1].body
        self.assertIn("2 équipiers comme vous cherchent en Prestige mixte et parlent français",
                      corps)
        self.assertIn(f"/moi/annonces/equipier/{self.moi.pk}/lancer-equipe?categorie="
                      f"{self.mixte.pk}", corps)
        for autre in self.annonces[1:]:
            self.assertNotIn(autre.profil.pseudo, corps)
        invitation = InvitationFormation.objects.get()
        self.assertEqual((invitation.categorie, invitation.langue), (self.mixte, "fr"))
        # Une seule fois par (annonce, categorie)
        self.assertEqual(invitations_pour(self.user), [])

    def test_doublon_avec_une_equipe_en_formation(self):
        equipe = AnnonceEquipeFactory(course=self.course, en_formation=True,
                                      profil=ProfilEquipeFactory(langues_acceptees=["fr"]))
        equipe.categories.set([self.mixte])
        self.assertEqual(invitations_pour(self.user), [])

    def test_annonce_privee_ignoree(self):
        self.moi.rendre_privee()
        self.assertEqual(invitations_pour(self.user), [])
