from dataclasses import replace

from django.test import SimpleTestCase, override_settings

from matchmaking.moteur import (
    AnnonceEquipeData,
    AnnonceEquipierData,
    ContexteCourse,
    evaluer,
    raison_incompatibilite,
    score,
)

EQUIPE = AnnonceEquipeData(
    annonce_id=1, user_id=10, profil_id=100, active=True, publique=True,
    categories=frozenset({1, 2}), langues_acceptees=frozenset({"fr", "en"}), places=2,
    sexe_recherche="indifferent", composition_h=None, composition_f=None, objectif="fun",
    niveau="intermediaire", experience_endurance="1_2")
EQUIPIER = AnnonceEquipierData(
    annonce_id=2, user_id=20, profil_id=200, active=True, publique=True,
    categories_visees=frozenset(), categories_eligibles=frozenset({2, 3}),
    langues=frozenset({"fr"}), sexe="F", objectif="fun", niveau="intermediaire",
    experience_endurance="1_2")
CTX = ContexteCourse(categories_course=frozenset({1, 2, 3}), regles_categories={},
                     blocages=frozenset(), conversations=frozenset())


class FiltresTests(SimpleTestCase):
    def test_compatible(self):
        self.assertIsNone(raison_incompatibilite(EQUIPE, EQUIPIER, CTX))

    def test_chaque_regle_dans_l_ordre(self):
        cas = [
            (replace(EQUIPE, active=False), EQUIPIER, CTX, "inactive"),
            (replace(EQUIPE, places=0), EQUIPIER, CTX, "plus_de_place"),
            (replace(EQUIPE, user_id=20), EQUIPIER, CTX, "meme_compte"),
            (replace(EQUIPE, categories=frozenset({1})), EQUIPIER, CTX, "categories"),
            (replace(EQUIPE, langues_acceptees=frozenset({"de"})), EQUIPIER, CTX, "langue"),
            (replace(EQUIPE, sexe_recherche="H"), EQUIPIER, CTX, "sexe_recherche"),
            (EQUIPE, EQUIPIER, replace(CTX, blocages=frozenset({(20, 10)})), "blocage"),
            (EQUIPE, EQUIPIER, replace(CTX, conversations=frozenset({(100, 200)})),
             "conversation"),
        ]
        for e, i, ctx, code in cas:
            self.assertEqual(raison_incompatibilite(e, i, ctx), code)
        # Premiere regle violee : inactive avant langue
        self.assertEqual(raison_incompatibilite(
            replace(EQUIPE, active=False, langues_acceptees=frozenset()), EQUIPIER, CTX),
            "inactive")

    def test_categories(self):
        # Equipe sans categorie = toutes celles de la course ; equipier vise seulement 3
        e = replace(EQUIPE, categories=frozenset())
        i = replace(EQUIPIER, categories_visees=frozenset({3}))
        self.assertIsNone(raison_incompatibilite(e, i, CTX))
        # Equipier qui vise une categorie ou il n'est pas eligible : rien en commun
        i = replace(EQUIPIER, categories_visees=frozenset({1}))
        self.assertEqual(raison_incompatibilite(EQUIPE, i, CTX), "categories")

    def test_course_sans_categorie(self):
        ctx = replace(CTX, categories_course=frozenset())
        e = replace(EQUIPE, categories=frozenset())
        i = replace(EQUIPIER, categories_eligibles=frozenset())
        self.assertIsNone(raison_incompatibilite(e, i, ctx))

    def test_privee_non_filtree(self):
        self.assertIsNotNone(evaluer(replace(EQUIPE, publique=False), EQUIPIER, CTX))


class ScoreTests(SimpleTestCase):
    def test_identiques_100(self):
        resultat = score(EQUIPE, EQUIPIER, CTX)
        self.assertEqual(resultat.score, 100)
        self.assertEqual(resultat.details["categories_communes"], [2])
        self.assertEqual(resultat.details["langues_communes"], ["fr"])

    def test_ecarts_et_non_renseigne(self):
        i = replace(EQUIPIER, objectif="performance", niveau="competition",
                    experience_endurance=None)
        resultat = score(EQUIPE, i, CTX)
        # objectif proche 25, niveau ecart 2 -> 0, experience non renseignee 0 ; max 100
        self.assertEqual(resultat.score, 25)
        self.assertEqual([c["proximite"] for c in resultat.details["criteres"]],
                         ["proche", "eloigne", "non_renseigne"])

    def test_bareme_modifie_reste_sur_100(self):
        bareme = {"objectif": [10, 5, 0], "niveau": [10, 5, 0, 0], "experience": [0, 0, 0]}
        self.assertEqual(score(EQUIPE, EQUIPIER, CTX, bareme).score, 100)
        with override_settings(MATCHMAKING_BAREME=bareme):
            self.assertEqual(score(EQUIPE, replace(EQUIPIER, objectif="classement"),
                                   CTX).score, 50)

    def test_details_sans_donnee_sensible(self):
        details = score(EQUIPE, EQUIPIER, CTX).details
        self.assertEqual(set(details), {"criteres", "categories_communes", "langues_communes"})
        for critere in details["criteres"]:
            self.assertEqual(set(critere), {"critere", "proximite", "points"})

    def test_aucune_requete(self):
        # SimpleTestCase leve DatabaseOperationForbidden a la moindre requete.
        self.assertIsNotNone(evaluer(EQUIPE, EQUIPIER, CTX))
