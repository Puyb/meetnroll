from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
from annonces.services import modifier_profil_equipier
from courses.factories import CourseFactory
from matchmaking.models import Suggestion
from matchmaking.services import recalculer_course, suggestions_visibles
from messagerie.models import Blocage, Conversation


class CalculTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.equipe = AnnonceEquipeFactory(course=self.course)
        self.equipier = AnnonceEquipierFactory(course=self.course)
        self.capitaine = self.equipe.profil.responsable
        self.user = self.equipier.profil.user

    def test_calcul_et_idempotence(self):
        bilan = recalculer_course(self.course)
        self.assertEqual((bilan.paires, bilan.creees), (1, 1))
        suggestion = Suggestion.objects.get()
        self.assertEqual(suggestion.score, 85)  # experience non renseignee : 0 sur 15
        bilan = recalculer_course(self.course)
        self.assertEqual((bilan.creees, bilan.mises_a_jour, bilan.devenues_incompatibles),
                         (0, 1, 0))
        self.assertEqual(Suggestion.objects.count(), 1)

    def test_visibilite_par_camp(self):
        recalculer_course(self.course)
        self.assertEqual(suggestions_visibles(self.capitaine).count(), 1)
        self.assertEqual(suggestions_visibles(self.user).count(), 1)
        # Annonce d'equipier privee : l'equipier voit encore l'equipe publique, pas l'inverse
        self.equipier.rendre_privee()
        self.assertEqual(suggestions_visibles(self.capitaine).count(), 0)
        self.assertEqual(suggestions_visibles(self.user).count(), 1)
        # « Pas interesse » : par camp
        Suggestion.objects.update(ecartee_par_equipier=True)
        self.assertEqual(suggestions_visibles(self.user).count(), 0)

    def test_deux_privees_aucune_ligne(self):
        self.equipe.rendre_privee()
        self.equipier.rendre_privee()
        recalculer_course(self.course)
        self.assertFalse(Suggestion.objects.exists())

    def test_devient_incompatible_puis_revient_en_gardant_l_ecart(self):
        recalculer_course(self.course)
        Suggestion.objects.update(ecartee_par_equipe=True)
        self.equipier.desactiver()
        bilan = recalculer_course(self.course)
        self.assertEqual(bilan.devenues_incompatibles, 1)
        self.assertFalse(Suggestion.objects.get().compatible)
        self.equipier.reactiver()
        recalculer_course(self.course)
        suggestion = Suggestion.objects.get()
        self.assertTrue(suggestion.compatible)
        self.assertTrue(suggestion.ecartee_par_equipe)

    def test_course_fermee_rien(self):
        self.course.date_fermeture_inscriptions = self.course.date_course.replace(
            year=2000)
        self.course.save()
        self.assertEqual(recalculer_course(self.course).paires, 0)

    def test_conversation_refusee_exclut(self):
        Conversation.objects.create(course=self.course, profil_equipe=self.equipe.profil,
                                    profil_equipier=self.equipier.profil, initiateur=self.user,
                                    sens_initial="equipier_vers_equipe", statut="refusee",
                                    refusee_le=timezone.now())
        recalculer_course(self.course)
        self.assertFalse(Suggestion.objects.exists())


class RecalculCibleTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.equipe = AnnonceEquipeFactory(course=self.course)
        self.equipier = AnnonceEquipierFactory(course=self.course)
        recalculer_course(self.course)

    def test_desactivation(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.equipe.desactiver()
        self.assertFalse(Suggestion.objects.get().compatible)

    def test_modification_du_profil(self):
        with self.captureOnCommitCallbacks(execute=True):
            modifier_profil_equipier(self.equipier.profil, langues=["de"])
        self.assertFalse(Suggestion.objects.get().compatible)

    def test_blocage(self):
        from matchmaking.services import notifier_changement

        with self.captureOnCommitCallbacks(execute=True):
            notifier_changement(Blocage.objects.create(user=self.equipier.profil.user,
                                                       bloque=self.equipe.profil.responsable))
        self.assertFalse(Suggestion.objects.get().compatible)

    def test_places_pourvues(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.equipe.retirer_une_place()
            self.equipe.retirer_une_place()
        self.assertFalse(Suggestion.objects.get().compatible)


class CommandeTests(TestCase):
    def test_commande(self):
        course = CourseFactory(uid="roller")
        AnnonceEquipeFactory(course=course)
        AnnonceEquipierFactory(course=course)
        sortie = StringIO()
        call_command("calcule_suggestions", "--dry-run", stdout=sortie)
        self.assertIn("1 paire(s)", sortie.getvalue())
        self.assertFalse(Suggestion.objects.exists())
        call_command("calcule_suggestions", stdout=StringIO())
        self.assertEqual(Suggestion.objects.count(), 1)
