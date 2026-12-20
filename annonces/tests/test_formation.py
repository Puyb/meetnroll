from django.test import TestCase

from annonces.choix import StatutAnnonce
from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from annonces.models import AnnonceEquipe, ProfilEquipe
from courses.factories import CategorieFactory, CourseFactory
from matchmaking.models import Suggestion


class LancerEquipeTests(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.mixte = CategorieFactory(course=self.course, nom="Prestige mixte", sexe="X",
                                      max_equipiers=6)
        self.hommes = CategorieFactory(course=self.course, nom="Prestige hommes", sexe="H",
                                       max_equipiers=6)
        self.annonce = AnnonceEquipierFactory(
            course=self.course, objectif="classement", message="Motivée",
            profil=ProfilEquipierFactory(sexe="F", langues=["fr", "en"],
                                         niveau="confirme", experience_endurance="plusieurs"))
        self.user = self.annonce.profil.user
        self.client.force_login(self.user)
        self.url = f"/api/v1/annonces-equipiers/{self.annonce.pk}/lancer-equipe"

    def test_preremplissage(self):
        donnees = self.client.get(self.url).json()
        valeurs = donnees["valeurs"]
        self.assertEqual(valeurs["categories"], [self.mixte.pk])  # eligible seulement
        self.assertEqual(valeurs["places"], 5)
        self.assertEqual(valeurs["langues_acceptees"], ["fr", "en"])
        self.assertEqual(valeurs["niveau"], "confirme")
        self.assertEqual(valeurs["objectif"], "classement")
        self.assertTrue(valeurs["publique"])
        self.assertEqual([c["id"] for c in donnees["categories_possibles"]], [self.mixte.pk])
        self.assertIsNone(donnees["annonce_equipe_existante"])

    def corps(self, **extra):
        valeurs = self.client.get(self.url).json()["valeurs"]
        return {**valeurs, "nom": "Les Nouvelles", **extra}

    def test_lancement(self):
        autre = AnnonceEquipierFactory(course=self.course,
                                       profil=ProfilEquipierFactory(sexe="H"))
        with self.captureOnCommitCallbacks(execute=True):
            reponse = self.client.post(self.url, self.corps(), content_type="application/json")
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertTrue(reponse.json()["en_formation"])
        equipe = AnnonceEquipe.objects.get()
        self.assertEqual((equipe.composition_h, equipe.composition_f), (0, 1))
        self.assertEqual(equipe.profil.responsable, self.user)
        self.assertEqual(ProfilEquipe.objects.get().niveau, "confirme")
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.statut, StatutAnnonce.POURVUE)
        # Recalcul cible : la nouvelle equipe est suggeree a l'autre equipier
        self.assertTrue(Suggestion.objects.filter(annonce_equipe=equipe,
                                                  annonce_equipier=autre).exists())

    def test_refus_si_equipe_existante(self):
        AnnonceEquipeFactory(course=self.course, profil=ProfilEquipeFactory(responsable=self.user))
        self.assertIsNotNone(self.client.get(self.url).json()["annonce_equipe_existante"])
        reponse = self.client.post(self.url, self.corps(), content_type="application/json")
        self.assertEqual(reponse.status_code, 409)
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.statut, StatutAnnonce.ACTIVE)

    def test_categorie_non_eligible_et_atomicite(self):
        reponse = self.client.post(self.url, self.corps(categories=[self.hommes.pk]),
                                   content_type="application/json")
        self.assertEqual(reponse.status_code, 422)
        self.assertFalse(ProfilEquipe.objects.exists())
        self.annonce.refresh_from_db()
        self.assertEqual(self.annonce.statut, StatutAnnonce.ACTIVE)

    def test_annonce_d_un_autre_404(self):
        self.client.force_login(ProfilEquipierFactory().user)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_annonce_non_active(self):
        self.annonce.desactiver()
        reponse = self.client.post(self.url, self.corps(), content_type="application/json")
        self.assertEqual(reponse.status_code, 409)

