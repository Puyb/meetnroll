from django.test import TestCase
from django.utils import timezone

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from annonces.listes import PAR_PAGE
from annonces.services import compteurs
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory


def ans(n):
    jour = timezone.localdate()
    return jour.replace(year=jour.year - n)


def equipier(**profil):
    return ProfilEquipierFactory(**profil)


class Base(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.ouverte = CategorieFactory(course=self.course, code="OPN")
        self.veteran = CategorieFactory(course=self.course, code="VEX", min_age=40)

    def equipiers(self, **params):
        reponse = self.client.get("/api/v1/courses/roller/annonces-equipiers", params)
        self.assertEqual(reponse.status_code, 200, reponse.content)
        return reponse.json()

    def equipes(self, **params):
        reponse = self.client.get("/api/v1/courses/roller/annonces-equipes", params)
        self.assertEqual(reponse.status_code, 200, reponse.content)
        return reponse.json()

    def ids(self, donnees):
        return sorted(a["id"] for a in donnees["items"])


class ListesEquipiersTests(Base):
    def test_seulement_les_listables(self):
        visible = AnnonceEquipierFactory(course=self.course)
        AnnonceEquipierFactory(course=self.course, publique=False)
        AnnonceEquipierFactory(course=self.course, statut="desactivee")
        AnnonceEquipierFactory(course=self.course, statut="suspendue")
        AnnonceEquipierFactory(course=self.course,
                               profil=ProfilEquipierFactory(user=UserFactory()))
        AnnonceEquipierFactory()  # autre course
        self.assertEqual(self.ids(self.equipiers()), [visible.pk])

    def test_filtres_du_profil(self):
        a = AnnonceEquipierFactory(course=self.course, objectif="fun", profil=equipier(
            sexe="F", patins="quad", niveau="confirme", langues=["fr", "it"],
            pratiques=["vitesse"], experience_endurance="plusieurs"),
            participations_course="1_2")
        b = AnnonceEquipierFactory(course=self.course, objectif="classement", profil=equipier(
            sexe="H", patins="en_ligne", niveau="debutant", langues=["en"],
            pratiques=["endurance", "loisir"]))
        cas = {
            "sexe": ("F", a), "patins": ("en_ligne", b), "niveau": ("confirme", a),
            "langue": ("it", a), "pratique": ("loisir", b), "objectif": ("classement", b),
            "experience": ("plusieurs", a), "participations": ("1_2", a),
        }
        for param, (valeur, attendue) in cas.items():
            self.assertEqual(self.ids(self.equipiers(**{param: valeur})), [attendue.pk], param)
        self.assertEqual(self.ids(self.equipiers(langue=["it", "en"])), sorted([a.pk, b.pk]))
        self.assertEqual(self.ids(self.equipiers(sexe="F", niveau="debutant")), [])

    def test_categorie_et_sans_preference_eligible(self):
        visant = AnnonceEquipierFactory(course=self.course)
        visant.categories.set([self.veteran])
        jeune_sans = AnnonceEquipierFactory(course=self.course,
                                            profil=equipier(date_naissance=ans(30)))
        vieux_sans = AnnonceEquipierFactory(course=self.course,
                                            profil=equipier(date_naissance=ans(45)))
        autre = AnnonceEquipierFactory(course=self.course)
        autre.categories.set([self.ouverte])
        self.assertEqual(self.ids(self.equipiers(categorie=self.veteran.pk)),
                         sorted([visant.pk, vieux_sans.pk]))
        self.assertEqual(self.ids(self.equipiers(categorie=self.ouverte.pk)),
                         sorted([autre.pk, jeune_sans.pk, vieux_sans.pk]))

    def test_aucun_filtre_d_age(self):
        AnnonceEquipierFactory(course=self.course, profil=equipier(date_naissance=ans(30)))
        self.assertEqual(self.equipiers(age_min=50, age=50, date_naissance="1950-01-01")["total"],
                         1)
        schema = self.client.get("/api/v1/openapi.json").json()
        for chemin in ("/api/v1/courses/{uid}/annonces-equipiers",
                       "/api/v1/courses/{uid}/annonces-equipes"):
            noms = {p["name"] for p in schema["paths"][chemin]["get"]["parameters"]}
            interdits = {n for n in noms if n.startswith("age") or n.endswith("_age")
                         or "naissance" in n}
            self.assertFalse(interdits, noms)

    def test_recherche_sans_accents_et_multilingue(self):
        a = AnnonceEquipierFactory(course=self.course, message="Je cherche une équipe motivée",
                                   profil=equipier(pseudo="Zoé"))
        b = AnnonceEquipierFactory(course=self.course, message="Looking for a fast team",
                                   profil=equipier(club="Roller Club Nantes"))
        self.assertEqual(self.ids(self.equipiers(q="equipe")), [a.pk])
        self.assertEqual(self.ids(self.equipiers(q="ÉQUIPE motivee")), [a.pk])
        self.assertEqual(self.ids(self.equipiers(q="zoe")), [a.pk])
        self.assertEqual(self.ids(self.equipiers(q="fast team")), [b.pk])
        self.assertEqual(self.ids(self.equipiers(q="nantes")), [b.pk])
        self.assertEqual(self.ids(self.equipiers(q="inexistant")), [])

    def test_pagination_et_tri(self):
        annonces = [AnnonceEquipierFactory(course=self.course) for _ in range(PAR_PAGE + 3)]
        premiere = self.equipiers()
        self.assertEqual((premiere["total"], premiere["page"], len(premiere["items"])),
                         (PAR_PAGE + 3, 1, PAR_PAGE))
        self.assertEqual(premiere["items"][0]["id"], annonces[-1].pk)  # plus recente d'abord
        self.assertEqual(len(self.equipiers(page=2)["items"]), 3)

    def test_course_non_visible(self):
        CourseFactory(uid="brouillon", publiee=False)
        self.assertEqual(self.client.get("/api/v1/courses/brouillon/annonces-equipiers")
                         .status_code, 404)

    def test_nombre_de_requetes_borne(self):
        for _ in range(5):
            AnnonceEquipierFactory(course=self.course).categories.set([self.ouverte])
        with self.assertNumQueries(6):  # independant du nombre d'annonces
            self.equipiers()
        AnnonceEquipierFactory.create_batch(5, course=self.course)
        with self.assertNumQueries(6):
            self.equipiers()


class ListesEquipesTests(Base):
    def test_filtres_et_categorie(self):
        a = AnnonceEquipeFactory(course=self.course, profil=ProfilEquipeFactory(
            langues_acceptees=["de"], niveau="competition"))
        a.categories.set([self.veteran])
        b = AnnonceEquipeFactory(course=self.course)  # sans preference
        c = AnnonceEquipeFactory(course=self.course)
        c.categories.set([self.ouverte])
        self.assertEqual(self.ids(self.equipes(langue="de")), [a.pk])
        self.assertEqual(self.ids(self.equipes(niveau="competition")), [a.pk])
        self.assertEqual(self.ids(self.equipes(categorie=self.veteran.pk)),
                         sorted([a.pk, b.pk]))
        self.assertEqual(self.equipes()["items"][0]["profil"]["nom"], c.profil.nom)

    def test_recherche_nom_d_equipe(self):
        a = AnnonceEquipeFactory(course=self.course, profil=ProfilEquipeFactory(nom="Les Éclairs"))
        AnnonceEquipeFactory(course=self.course)
        self.assertEqual(self.ids(self.equipes(q="eclairs")), [a.pk])

    def test_compteurs(self):
        AnnonceEquipeFactory(course=self.course)
        AnnonceEquipeFactory(course=self.course, publique=False)
        AnnonceEquipierFactory.create_batch(2, course=self.course)
        self.assertEqual(compteurs(self.course), {"equipiers": 2, "equipes": 1})
