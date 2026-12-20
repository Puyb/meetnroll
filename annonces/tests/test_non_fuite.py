"""Tests de non-fuite (fiche 2.3 bis). Chaque tache qui expose un profil ou une annonce ajoute
ses endpoints a ENDPOINTS_PUBLICS."""
import importlib
import json

from django.contrib.auth.models import AnonymousUser
from django.test import TestCase
from ninja import ModelSchema

from annonces import schemas
from annonces.acces import peut_voir_annonce
from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory

CLES_INTERDITES = schemas.CHAMPS_INTERDITS

# Endpoints publics ou de conversation : (methode, chemin avec {uid} {annonce_equipier}
# {annonce_equipe} {profil_equipier} {profil_equipe}, corps).
ENDPOINTS_PUBLICS = [
    ("get", "/api/v1/referentiels", None),
    ("get", "/api/v1/courses", None),
    ("get", "/api/v1/courses/{uid}", None),
    ("get", "/api/v1/courses/{uid}/annonces-equipiers", None),
    ("get", "/api/v1/courses/{uid}/annonces-equipes", None),
    ("get", "/api/v1/courses/{uid}/annonces-equipiers?q=equipier", None),
    ("get", "/api/v1/annonces-equipiers/{annonce_equipier}", None),
    ("get", "/api/v1/annonces-equipes/{annonce_equipe}", None),
    ("post", "/api/v1/courses/{uid}/eligibilite",
     {"date_naissance": "1990-01-01", "sexe": "F", "patins": "quad"}),
]

# Schemas de sortie autorises a porter des donnees du proprietaire.
# MoiOut : l'adresse du compte connecte. PrefillEquipeOut (fiche 7.3) : l'e-mail du gerant que
# le lien signe d'enduroller contient deja (signe, pas chiffre), renvoye au porteur du lien pour
# preremplir son inscription.
SCHEMAS_OPENAPI_PROPRIETAIRE = {"MoiOut", "PrefillEquipeOut"}


def cles_et_valeurs(objet, cles=None, valeurs=None):
    cles = set() if cles is None else cles
    valeurs = [] if valeurs is None else valeurs
    if isinstance(objet, dict):
        for cle, valeur in objet.items():
            cles.add(cle)
            cles_et_valeurs(valeur, cles, valeurs)
    elif isinstance(objet, list):
        for valeur in objet:
            cles_et_valeurs(valeur, cles, valeurs)
    else:
        valeurs.append(str(objet))
    return cles, valeurs


class Donnees(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        CategorieFactory(course=self.course, min_age=40)
        self.equipier = ProfilEquipierFactory(user=UserFactory(email="secret-equipier@example.com",
                                                               verifie=True))
        self.equipe = ProfilEquipeFactory(responsable=UserFactory(
            email="secret-responsable@example.com", verifie=True))
        self.annonce_equipier = AnnonceEquipierFactory(profil=self.equipier, course=self.course)
        self.annonce_equipe = AnnonceEquipeFactory(profil=self.equipe, course=self.course)

    def chemin(self, gabarit):
        return gabarit.format(uid=self.course.uid, annonce_equipier=self.annonce_equipier.pk,
                              annonce_equipe=self.annonce_equipe.pk,
                              profil_equipier=self.equipier.pk, profil_equipe=self.equipe.pk)


class ParcoursTests(Donnees):
    def verifier(self, reponse, chemin):
        self.assertEqual(reponse.status_code, 200, chemin)
        cles, valeurs = cles_et_valeurs(reponse.json())
        self.assertFalse(cles & CLES_INTERDITES, chemin)
        texte = json.dumps(valeurs)
        naissance = self.equipier.date_naissance
        for secret in ("secret-equipier@example.com", "secret-responsable@example.com",
                       naissance.isoformat(), naissance.strftime("%d/%m/%Y")):
            self.assertNotIn(secret, texte, chemin)

    def test_anonyme_et_tiers(self):
        for client in ("anonyme", "tiers"):
            if client == "tiers":
                self.client.force_login(UserFactory(verifie=True))
            for methode, gabarit, corps in ENDPOINTS_PUBLICS:
                chemin = self.chemin(gabarit)
                if methode == "get":
                    reponse = self.client.get(chemin)
                else:
                    reponse = self.client.post(chemin, corps or {},
                                               content_type="application/json")
                self.verifier(reponse, f"{client} {methode} {chemin}")


class OpenApiTests(TestCase):
    def test_aucun_schema_public_ne_declare_de_champ_interdit(self):
        composants = self.client.get("/api/v1/openapi.json").json()["components"]["schemas"]
        for nom, schema in composants.items():
            # Entrees (…In) : donnees envoyees par le demandeur lui-meme.
            if (nom.endswith(("Proprietaire", "In"))
                    or nom in SCHEMAS_OPENAPI_PROPRIETAIRE):
                continue
            proprietes = set(schema.get("properties", {}))
            self.assertFalse(proprietes & CLES_INTERDITES, nom)


class ListeBlancheTests(TestCase):
    MODULES = ["annonces.schemas", "messagerie.schemas"]

    def schemas_des_modules(self):
        for nom in self.MODULES:
            try:
                module = importlib.import_module(nom)
            except ModuleNotFoundError:
                continue
            for objet in vars(module).values():
                if (isinstance(objet, type) and issubclass(objet, ModelSchema)
                        and objet is not ModelSchema and objet.__module__ == nom):
                    yield objet

    def test_ni_all_ni_exclude(self):
        trouves = list(self.schemas_des_modules())
        self.assertTrue(trouves)
        for schema in trouves:
            meta = getattr(schema, "Meta", None)
            self.assertIsNotNone(meta, schema)
            self.assertNotEqual(getattr(meta, "fields", None), "__all__", schema)
            self.assertIsNone(getattr(meta, "exclude", None), schema)

    def test_champs_exacts_d_un_equipier_public(self):
        """Regression : un champ ajoute au modele n'apparait pas sans modifier la liste."""
        self.assertEqual(set(schemas.EquipierPublic.model_fields), {
            "id", "pseudo", "sexe", "langues", "pratiques", "niveau", "patins", "club",
            "experience_endurance", "courses_passees", "presentation", "photo_url"})
        self.assertEqual(set(schemas.EquipierConversation.model_fields),
                         set(schemas.EquipierPublic.model_fields))
        self.assertEqual(set(schemas.EquipierProprietaire.model_fields),
                         set(schemas.EquipierPublic.model_fields) | {"date_naissance"})

    def test_schemas_publics_sans_champ_interdit(self):
        for schema in (schemas.EquipierPublic, schemas.EquipePublic,
                       schemas.AnnonceEquipierPublic, schemas.AnnonceEquipePublic,
                       schemas.CategorieResume):
            self.assertFalse(set(schema.model_fields) & CLES_INTERDITES, schema)


class SerialisationTests(Donnees):
    def test_annonce_equipier_publique(self):
        donnees = schemas.AnnonceEquipierPublic.from_orm(self.annonce_equipier).model_dump()
        self.assertEqual(donnees["course_uid"], "roller")
        self.assertEqual(donnees["categories_possibles"], [])  # 30 ans, categorie 40+
        self.assertEqual(donnees["profil"]["sexe"], "F")
        self.assertNotIn("date_naissance", donnees["profil"])

    def test_annonce_equipe_et_proprietaire(self):
        donnees = schemas.AnnonceEquipePublic.from_orm(self.annonce_equipe).model_dump()
        self.assertEqual(donnees["profil"]["pays"], "FR")
        self.assertEqual(donnees["places"], 2)
        proprio = schemas.AnnonceEquipeProprietaire.from_orm(self.annonce_equipe).model_dump()
        self.assertEqual(proprio["statut"], "active")
        self.assertEqual(set(schemas.AnnonceEquipeProprietaire.model_fields)
                         - set(schemas.AnnonceEquipePublic.model_fields),
                         {"publique", "statut", "confirmee_le", "rappels_sans_reponse",
                          "cree_le"})
        moi = schemas.EquipierProprietaire.from_orm(self.equipier).model_dump()
        self.assertEqual(moi["date_naissance"], self.equipier.date_naissance)


class AccesTests(Donnees):
    def test_quatre_cas(self):
        privee = AnnonceEquipierFactory(publique=False)
        tiers = UserFactory(verifie=True)
        self.assertTrue(peut_voir_annonce(privee.profil.user, privee))  # auteur
        self.assertFalse(peut_voir_annonce(tiers, privee))  # tiers
        self.assertFalse(peut_voir_annonce(AnonymousUser(), privee))  # anonyme
        self.assertTrue(peut_voir_annonce(tiers, self.annonce_equipier))  # listable
        self.assertTrue(peut_voir_annonce(tiers, self.annonce_equipe))
        # Participant a une conversation (fiche 3.1) : il lit l'annonce privee.
        from messagerie.factories import ConversationFactory
        conversation = ConversationFactory(course=privee.course, profil_equipier=privee.profil,
                                           annonce_equipier=privee)
        self.assertTrue(peut_voir_annonce(conversation.profil_equipe.responsable, privee))

    def test_annonce_non_listable_invisible_meme_publique(self):
        self.annonce_equipier.statut = "desactivee"
        self.annonce_equipier.save()
        self.assertFalse(peut_voir_annonce(UserFactory(), self.annonce_equipier))
