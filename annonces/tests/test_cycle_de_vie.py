from django.test import TestCase
from django.utils import timezone

from annonces.factories import AnnonceEquipeFactory, AnnonceEquipierFactory
from annonces.models import TransitionInterdite
from courses.factories import CourseFactory

STATUTS = ["active", "desactivee", "pourvue", "expiree", "suspendue"]

# methode -> (statuts de depart autorises, statut d'arrivee)
MATRICE = {
    "desactiver": (["active"], "desactivee"),
    "reactiver": (["desactivee"], "active"),
    "marquer_pourvue": (["active", "desactivee"], "pourvue"),
    "rouvrir": (["pourvue"], "active"),
    "expirer": (["active", "desactivee"], "expiree"),
    "suspendre": (["active", "desactivee"], "suspendue"),
    "lever_suspension": (["suspendue"], "active"),
    "confirmer_actualite": (["active"], "active"),
}


class MatriceTests(TestCase):
    def test_matrice_complete(self):
        for fabrique in (AnnonceEquipierFactory, AnnonceEquipeFactory):
            for methode, (depuis, vers) in MATRICE.items():
                for statut in STATUTS:
                    annonce = fabrique(statut=statut)
                    with self.subTest(modele=fabrique.__name__, methode=methode, statut=statut):
                        if statut in depuis:
                            getattr(annonce, methode)()
                            annonce.refresh_from_db()
                            self.assertEqual(annonce.statut, vers)
                        else:
                            with self.assertRaises(TransitionInterdite):
                                getattr(annonce, methode)()
                            annonce.refresh_from_db()
                            self.assertEqual(annonce.statut, statut)
                    annonce.delete()

    def test_statut_relu_en_base(self):
        annonce = AnnonceEquipierFactory()
        type(annonce).objects.filter(pk=annonce.pk).update(statut="expiree")
        with self.assertRaises(TransitionInterdite):
            annonce.desactiver()  # l'objet en memoire est encore « active »


class EffetsTests(TestCase):
    def test_reactiver_remet_les_rappels_a_zero(self):
        annonce = AnnonceEquipierFactory(statut="desactivee", rappels_sans_reponse=2,
                                         confirmee_le=timezone.now() - timezone.timedelta(days=60))
        annonce.reactiver()
        annonce.refresh_from_db()
        self.assertEqual(annonce.rappels_sans_reponse, 0)
        self.assertGreater(annonce.confirmee_le, timezone.now() - timezone.timedelta(minutes=1))

    def test_confirmer_actualite(self):
        annonce = AnnonceEquipierFactory(rappels_sans_reponse=1)
        annonce.confirmer_actualite()
        annonce.refresh_from_db()
        self.assertEqual(annonce.rappels_sans_reponse, 0)

    def test_reactiver_refuse_si_inscriptions_closes(self):
        annonce = AnnonceEquipierFactory(statut="desactivee", course=CourseFactory(close=True))
        with self.assertRaises(TransitionInterdite) as contexte:
            annonce.reactiver()
        self.assertEqual(contexte.exception.code, "inscriptions_closes")

    def test_rouvrir_refuse(self):
        close = AnnonceEquipierFactory(statut="pourvue", course=CourseFactory(close=True))
        with self.assertRaises(TransitionInterdite) as contexte:
            close.rouvrir()
        self.assertEqual(contexte.exception.code, "inscriptions_closes")

        pourvue = AnnonceEquipierFactory(statut="pourvue")
        AnnonceEquipierFactory(profil=pourvue.profil, course=pourvue.course)
        with self.assertRaises(TransitionInterdite) as contexte:
            pourvue.rouvrir()
        self.assertEqual(contexte.exception.code, "annonce_existante")

    def test_rouvrir_annonce_equipe_avec_places(self):
        annonce = AnnonceEquipeFactory(statut="pourvue", places=0)
        with self.assertRaises(TransitionInterdite) as contexte:
            annonce.rouvrir()
        self.assertEqual(contexte.exception.code, "places_requises")
        annonce.rouvrir(places=2)
        annonce.refresh_from_db()
        self.assertEqual((annonce.statut, annonce.places), ("active", 2))

    def test_publier_refuse_si_close(self):
        for statut in ("pourvue", "expiree"):
            with self.assertRaises(TransitionInterdite):
                AnnonceEquipierFactory(statut=statut, publique=False).publier()

    def test_retirer_une_place(self):
        annonce = AnnonceEquipeFactory(places=2)
        annonce.retirer_une_place()
        self.assertEqual((annonce.places, annonce.statut), (1, "active"))
        annonce.retirer_une_place()
        annonce.refresh_from_db()
        self.assertEqual((annonce.places, annonce.statut), (0, "pourvue"))
