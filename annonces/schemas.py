"""Schemas de sortie des profils et annonces, par niveau de visibilite (fiche 2.3 bis).

Regle : listes blanches explicites (``fields = [...]``), jamais ``"__all__"`` ni ``exclude``,
pour qu'un champ ajoute plus tard au modele n'apparaisse pas par defaut (verifie par un test).

Champs interdits dans tout schema non proprietaire : date_naissance, age, email, user,
user_id, responsable, responsable_id, rappels_sans_reponse, dernier_rappel_le. Aucun e-mail
dans ce module, meme pour le proprietaire (l'adresse du compte se gere via allauth).

Seuls l'age (et la date de naissance) et l'e-mail d'un equipier sont masques : le sexe et
tous les champs sportifs sont publics (Q14). Le responsable d'une equipe n'est jamais expose.
"""
import datetime
from typing import Literal

from ninja import ModelSchema, Schema

from courses.eligibilite import categories_possibles
from courses.models import Categorie

from .models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier

CHAMPS_INTERDITS = frozenset({
    "date_naissance", "age", "email", "user", "user_id", "responsable", "responsable_id",
    "rappels_sans_reponse", "dernier_rappel_le",
})


def _url(fichier):
    return fichier.url if fichier else None


class CategorieResume(ModelSchema):
    id: int
    epreuve: str

    class Meta:
        model = Categorie
        fields = ["id", "code", "nom", "epreuve"]


class EquipierPublic(ModelSchema):
    # Types exacts (ModelSchema rend facultatifs la cle primaire et les champs blank=True).
    id: int
    langues: list[str]
    pratiques: list[str]
    club: str
    experience_endurance: str
    courses_passees: str
    presentation: str
    photo_url: str | None

    class Meta:
        model = ProfilEquipier
        fields = ["id", "pseudo", "sexe", "langues", "pratiques", "niveau", "patins", "club",
                  "experience_endurance", "courses_passees", "presentation"]

    @staticmethod
    def resolve_photo_url(profil):
        return _url(profil.photo)


class EquipierConversation(EquipierPublic):
    """Identique au public : la conversation donne seulement acces a l'annonce privee."""


class EquipierProprietaire(EquipierPublic):
    """Le membre lui-meme (/moi/...) : seule exception pour la date de naissance."""

    date_naissance: datetime.date


class EquipePublic(ModelSchema):
    id: int
    nom_capitaine_public: str
    ville: str
    region: str
    langues_acceptees: list[str]
    site_web: str
    pratiques: list[str]
    experience_endurance: str
    courses_passees: str
    presentation: str
    logo_url: str | None
    pays: str

    class Meta:
        model = ProfilEquipe
        fields = ["id", "nom", "nom_capitaine_public", "ville", "region", "langues_acceptees",
                  "site_web", "pratiques", "niveau", "experience_endurance", "courses_passees",
                  "presentation"]

    @staticmethod
    def resolve_logo_url(profil):
        return _url(profil.logo)

    @staticmethod
    def resolve_pays(profil):
        return profil.pays.code or ""


class EquipeProprietaire(EquipePublic):
    """Le responsable est le demandeur : inutile de l'exposer."""


class _AnnonceCommun(Schema):
    course_uid: str
    categories: list[CategorieResume]

    @staticmethod
    def resolve_course_uid(annonce):
        return annonce.course.uid

    @staticmethod
    def resolve_categories(annonce):
        return sorted(annonce.categories.all(), key=lambda c: (c.ordre, c.nom))


CHAMPS_ANNONCE = ["id", "objectif", "participations_course", "meilleur_temps", "message",
                  "publiee_le"]


class _SuiviProprietaire(Schema):
    """Champs de suivi reserves a l'auteur (/moi/annonces)."""

    publique: bool
    statut: str
    confirmee_le: datetime.datetime
    rappels_sans_reponse: int
    cree_le: datetime.datetime


class AnnonceEquipierPublic(_AnnonceCommun, ModelSchema):
    # Types exacts declares dans la classe meme : ModelSchema ecrase ceux des classes melangees.
    id: int
    participations_course: str
    meilleur_temps: str
    message: str
    publiee_le: datetime.datetime | None
    categories_possibles: list[CategorieResume]
    profil: EquipierPublic

    class Meta:
        model = AnnonceEquipier
        fields = CHAMPS_ANNONCE

    @staticmethod
    def resolve_categories_possibles(annonce):
        return categories_possibles(annonce.profil, annonce.course)


class AnnonceEquipierProprietaire(AnnonceEquipierPublic, _SuiviProprietaire):
    pass


class AnnonceEquipePublic(_AnnonceCommun, ModelSchema):
    # Types exacts declares dans la classe meme : ModelSchema ecrase ceux des classes melangees.
    id: int
    participations_course: str
    meilleur_temps: str
    message: str
    publiee_le: datetime.datetime | None
    profil: EquipePublic

    class Meta:
        model = AnnonceEquipe
        fields = CHAMPS_ANNONCE + ["places", "sexe_recherche", "composition_h",
                                   "composition_f", "en_formation"]


class AnnonceEquipeProprietaire(AnnonceEquipePublic, _SuiviProprietaire):
    pass


SCHEMAS_PROPRIETAIRE = (EquipierProprietaire, EquipeProprietaire, AnnonceEquipierProprietaire,
                        AnnonceEquipeProprietaire)


# --- Entrees (fiche 2.3) ---
# Types volontairement larges (chaines, date facultative) : les choix, listes vides et date
# manquante sont verifies par full_clean(), qui renvoie toutes les erreurs en une fois, avec
# des messages traduits (une erreur de type Pydantic masquerait les autres).


class ProfilEquipierIn(Schema):
    pseudo: str
    date_naissance: datetime.date | None = None
    sexe: str
    langues: list[str]
    pratiques: list[str]
    niveau: str
    patins: str
    club: str = ""
    experience_endurance: str = ""
    courses_passees: str = ""
    presentation: str = ""


class ProfilEquipeIn(Schema):
    nom: str
    nom_capitaine_public: str = ""
    pays: str
    ville: str = ""
    region: str = ""
    langues_acceptees: list[str]
    site_web: str = ""
    pratiques: list[str]
    niveau: str
    experience_endurance: str = ""
    courses_passees: str = ""
    presentation: str = ""


class ChoixOut(Schema):
    valeur: str
    libelle: str


class ReferentielsOut(Schema):
    langues: list[str]
    langues_frequentes: int
    sexes: list[ChoixOut]
    pratiques: list[ChoixOut]
    niveaux: list[ChoixOut]
    patins: list[ChoixOut]
    experiences: list[ChoixOut]
    objectifs: list[ChoixOut]
    participations: list[ChoixOut]
    sexes_recherches: list[ChoixOut]


# --- Annonces (fiche 2.4) : types larges, verifies par full_clean (comme les profils) ---

class AnnonceIn(Schema):
    categories: list[int] = []
    objectif: str
    participations_course: str = ""
    meilleur_temps: str = ""
    message: str = ""
    publique: bool = True
    # Point d'accroche de Turnstile (fiche 4.1) : ignore pour l'instant.
    turnstile_token: str | None = None


class AnnonceEquipeIn(AnnonceIn):
    places: int | None = None
    sexe_recherche: str = "indifferent"
    composition_h: int | None = None
    composition_f: int | None = None
    en_formation: bool = False


class AnnonceEquipeCreationIn(AnnonceEquipeIn):
    jeton_enduroller: str = ""  # lien d'enduroller apres inscription (fiche 7.3)
    profil_equipe_id: int


class LancerEquipeIn(Schema):
    """Formulaire de lancement d'une equipe en formation (fiche 6.2), en une etape."""

    nom: str = ""
    nom_capitaine_public: str = ""
    pays: str = ""
    ville: str = ""
    region: str = ""
    site_web: str = ""
    presentation: str = ""
    langues_acceptees: list[str] = []
    niveau: str = ""
    pratiques: list[str] = []
    experience_endurance: str = ""
    courses_passees: str = ""
    categories: list[int] = []
    places: int | None = None
    objectif: str = ""
    participations_course: str = ""
    meilleur_temps: str = ""
    message: str = ""
    publique: bool = True


class LancerEquipeOut(Schema):
    """Valeurs preremplies du formulaire et categories proposees (ou le membre est eligible)."""

    valeurs: LancerEquipeIn
    categories_possibles: list[CategorieResume]
    annonce_equipe_existante: int | None = None


class PreremplissageOut(Schema):
    composition_h: int | None = None
    composition_f: int | None = None
    categories: list[int] = []
    objectif: str | None = None
    participations_course: str | None = None
    meilleur_temps: str | None = None
    message: str | None = None
    places: int | None = None
    sexe_recherche: str | None = None


# --- Listes publiques (fiche 2.5) : aucun parametre d'age ---

class FiltresEquipes(Schema):
    categorie: list[int] = []
    langue: list[str] = []
    niveau: list[str] = []
    pratique: list[str] = []
    objectif: list[str] = []
    experience: list[str] = []
    participations: list[str] = []
    q: str = ""
    page: int = 1


class FiltresEquipiers(FiltresEquipes):
    sexe: list[str] = []
    patins: list[str] = []


class PageAnnoncesEquipes(Schema):
    items: list[AnnonceEquipePublic]
    total: int
    page: int


class PageAnnoncesEquipiers(Schema):
    items: list[AnnonceEquipierPublic]
    total: int
    page: int


# --- Fiches (fiche 2.6) ---

class _Fiche(Schema):
    est_auteur: bool = False
    # Proprietaire de la course : peut suspendre l'annonce (fiche 4.3).
    est_proprietaire_course: bool = False
    # Pour l'auteur : faux si l'annonce n'apparait pas dans les listes (privee, desactivee,
    # suspendue, compte non verifie) -> bandeau d'apercu.
    listee: bool = True


class AnnonceEquipierFiche(AnnonceEquipierPublic, _Fiche):
    pass


class AnnonceEquipeFiche(AnnonceEquipePublic, _Fiche):
    pass


# --- Mon espace (fiche 2.7) ---

class CourseDeMesAnnonces(Schema):
    uid: str
    nom: str
    date_course: datetime.date
    periode: str
    visible: bool


class MesAnnoncesParCourse(Schema):
    course: CourseDeMesAnnonces
    equipiers: list[AnnonceEquipierProprietaire]
    equipes: list[AnnonceEquipeProprietaire]


class RouvrirEquipeIn(Schema):
    places: int


# --- Liens « toujours d'actualite ? » (fiche 2.8) ---

class JetonIn(Schema):
    jeton: str


class ActualiteOut(Schema):
    action: str
    type: str
    annonce_id: int
    course_uid: str
    course_nom: str
    statut: str
    publique: bool
    inscriptions_ouvertes: bool


# --- Candidature en une etape (fiche 2.9) ---

class CibleIn(Schema):
    type: Literal["annonce_equipe", "annonce_equipier"]
    id: int


class CompteIn(Schema):
    email: str = ""
    certifie_majeur: bool = False
    accepte_cgu: bool = False


class AnnonceCandidatureIn(Schema):
    categories: list[int] = []
    objectif: str = ""
    participations_course: str = ""
    meilleur_temps: str = ""
    message: str = ""
    publique: bool = False  # decochee par defaut dans ce parcours
    places: int | None = None
    sexe_recherche: str = "indifferent"
    composition_h: int | None = None
    composition_f: int | None = None


class CandidatureIn(Schema):
    cible: CibleIn
    compte: CompteIn | None = None
    profil_equipier: ProfilEquipierIn | None = None
    profil_equipe: ProfilEquipeIn | None = None
    profil_equipe_id: int | None = None
    annonce: AnnonceCandidatureIn | None = None
    message: str = ""
    turnstile_token: str | None = None  # fiche 4.1


class CibleOut(Schema):
    type: str
    id: int
    course_uid: str
    course_nom: str
    nom: str
    places: int | None = None
    categories: list[str]


class EtatCandidatureOut(Schema):
    etat: Literal["anonyme", "sans_profil", "sans_annonce", "pret"]
    cote: Literal["equipier", "equipe"]
    conversation_id: int | None = None
    raison_refus: str | None = None
    preremplissage: PreremplissageOut
    profils_equipe: list[EquipeProprietaire]
    cible: CibleOut


class CandidatureOut(Schema):
    conversation_id: int | None = None
    verification_requise: bool = False


class CodeIn(Schema):
    code: str


class CodeOut(Schema):
    ok: bool
