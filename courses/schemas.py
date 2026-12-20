"""Schemas de l'API des courses. Un schema par niveau de visibilite (docs/api.md).

Jamais dans un schema public : ``lien_organisation``, ``proprietaire``, ``active``,
``publiee``, ``modele``, ``enduroller_key`` (fiche 1.5).
"""
import datetime
from typing import Literal

from ninja import Schema

Periode = Literal["ouverte", "close", "terminee"]


def url_logo(course) -> str | None:
    return course.logo.url if course.logo else None


class CategoriePublicOut(Schema):
    id: int
    nom: str
    code: str
    min_equipiers: int
    max_equipiers: int
    min_age: int | None
    max_age: int | None
    sexe: str
    patins: str
    description: str


class EpreuveOut(Schema):
    nom: str
    categories: list[CategoriePublicOut]


class CourseCarteOut(Schema):
    uid: str
    nom: str
    logo: str | None
    date_course: datetime.date
    ville: str
    pays: str
    periode: Periode
    nb_equipiers: int
    nb_equipes: int

    @staticmethod
    def resolve_logo(course):
        return url_logo(course)

    @staticmethod
    def resolve_pays(course):
        return course.pays.code or ""


class CoursePublicOut(CourseCarteOut):
    organisateur: str
    url: str
    url_inscription: str
    description: str
    date_fermeture_inscriptions: datetime.date
    epreuves: list[EpreuveOut]


class CourseTermineeOut(Schema):
    uid: str
    nom: str
    date_course: datetime.date
    periode: Periode


# --- Gestion par le proprietaire (fiche 1.3) ---

LienOrganisation = Literal["officiel", "benevole", "autre"]
Mixite = Literal["", "H", "F", "HX", "FX", "X"]
Patins = Literal["indifferent", "en_ligne", "quad"]
EtatAffiche = Literal["en_attente_activation", "activee_non_publiee", "publiee", "close",
                      "terminee"]


def etat_affiche(course) -> str:
    if course.terminee:
        return "terminee"
    if not course.active:
        return "en_attente_activation"
    if not course.publiee:
        return "activee_non_publiee"
    if course.periode == course.Periode.CLOSE:
        return "close"
    return "publiee"


class CategorieIn(Schema):
    nom: str
    code: str
    epreuve: str = ""
    ordre: int | None = None
    min_equipiers: int
    max_equipiers: int
    min_age: int | None = None
    max_age: int | None = None
    sexe: Mixite = ""
    patins: Patins = "indifferent"
    description: str = ""


class CategorieModifIn(Schema):
    nom: str | None = None
    code: str | None = None
    epreuve: str | None = None
    ordre: int | None = None
    min_equipiers: int | None = None
    max_equipiers: int | None = None
    min_age: int | None = None
    max_age: int | None = None
    sexe: Mixite | None = None
    patins: Patins | None = None
    description: str | None = None


class CategorieOut(Schema):
    id: int
    nom: str
    code: str
    epreuve: str
    ordre: int
    min_equipiers: int
    max_equipiers: int
    min_age: int | None
    max_age: int | None
    sexe: Mixite
    patins: Patins
    description: str
    aucun_membre_eligible: bool


class OrdreIn(Schema):
    ids: list[int]


class CourseIn(Schema):
    nom: str
    uid: str
    organisateur: str
    ville: str
    pays: str = "FR"
    url: str
    url_inscription: str = ""
    description: str = ""
    lien_organisation: LienOrganisation
    date_course: datetime.date
    date_fermeture_inscriptions: datetime.date
    date_age: datetime.date | None = None
    depuis_modele: str = ""  # uid d'une course modele (fiche 8.3)


class CourseModifIn(Schema):
    """Tous les champs sont facultatifs. ``active``, ``proprietaire``, ``modele``,
    ``dupliquee_de`` et ``enduroller_key`` ne sont pas modifiables (ignores s'ils sont envoyes)."""

    nom: str | None = None
    uid: str | None = None
    organisateur: str | None = None
    ville: str | None = None
    pays: str | None = None
    url: str | None = None
    url_inscription: str | None = None
    description: str | None = None
    lien_organisation: LienOrganisation | None = None
    date_course: datetime.date | None = None
    date_fermeture_inscriptions: datetime.date | None = None
    date_age: datetime.date | None = None


class DuplicationIn(Schema):
    nom: str
    uid: str
    date_course: datetime.date
    date_fermeture_inscriptions: datetime.date
    date_age: datetime.date | None = None


class CourseResumeOut(Schema):
    uid: str
    nom: str


class CourseProprietaireOut(Schema):
    nom: str
    uid: str
    organisateur: str
    ville: str
    pays: str
    url: str
    url_inscription: str
    description: str
    lien_organisation: LienOrganisation
    date_course: datetime.date
    date_fermeture_inscriptions: datetime.date
    date_age: datetime.date | None
    logo: str | None
    active: bool
    publiee: bool
    periode: Periode
    visible: bool
    dupliquee_de: CourseResumeOut | None
    categories: list[CategorieOut]
    etat_affiche: EtatAffiche
    moderation_a_traiter: int = 0
    origine_enduroller: bool = False

    @staticmethod
    def resolve_origine_enduroller(course):
        """Course creee depuis enduroller (fiche 7.2) : ses champs y sont mis a jour."""
        return bool(course.enduroller_key)

    @staticmethod
    def resolve_moderation_a_traiter(course):
        """Annonces signalees ou suspensions a examiner (fiche 4.3)."""
        from moderation.models import Signalement, Suspension

        signalees = (Signalement.objects.filter(course=course, statut__in=Signalement.ACTIFS)
                     .values("cible_type", "cible_id").distinct().count())
        return signalees + Suspension.objects.filter(course=course).a_examiner().count()

    @staticmethod
    def resolve_logo(course):
        return url_logo(course)

    @staticmethod
    def resolve_pays(course):
        return course.pays.code or ""

    @staticmethod
    def resolve_categories(course):
        return sorted(course.categories.all(), key=lambda c: (c.ordre, c.nom))

    @staticmethod
    def resolve_etat_affiche(course):
        return etat_affiche(course)


# --- Eligibilite individuelle (fiche 2.2) : jamais l'age calcule ---

class EligibiliteIn(Schema):
    date_naissance: datetime.date
    sexe: Literal["H", "F"]
    patins: Literal["en_ligne", "quad", "les_deux"]


class RaisonOut(Schema):
    code: Literal["age_min", "age_max", "sexe", "patins"]
    valeur: int | str


class EligibiliteCategorieOut(Schema):
    categorie_id: int
    code: str
    nom: str
    epreuve: str
    eligible: bool
    raisons: list[RaisonOut]


# --- Tableau de bord (fiche 8.1) : des nombres et des libelles de categories ---

class VisibiliteOut(Schema):
    publiques: int
    privees: int


class StatCategorieOut(Schema):
    nom: str
    epreuve: str
    equipiers: int
    equipes: int
    places: int


class StatSemaineOut(Schema):
    semaine: datetime.date
    annonces_equipiers: int
    annonces_equipes: int
    conversations: int
    conclues: int


class StatistiquesOut(Schema):
    annonces_equipiers: VisibiliteOut
    annonces_equipes: int
    places_offertes: int
    equipes_en_formation: int
    conversations_ouvertes: int
    conversations_avec_reponse: int
    conversations_conclues: int
    conversations_refusees: int
    categories: list[StatCategorieOut]
    statuts_equipiers: dict[str, int]
    statuts_equipes: dict[str, int]
    evolution: list[StatSemaineOut]


# --- Modeles et adresses courtes (fiche 8.3) ---

class ModeleOut(Schema):
    uid: str
    nom: str
    description: str
    ville: str
    pays: str
    epreuves: list[str]
    nb_categories: int


class AliasIn(Schema):
    slug: str


class AliasOut(Schema):
    slug: str | None
    url: str | None


class ResolutionAliasOut(Schema):
    uid: str | None
    derniere: str
