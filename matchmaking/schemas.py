"""Schemas de l'onglet Suggestions (fiche 5.4). La cible n'utilise que les schemas publics
(fiche 2.3 bis) : ni age, ni date de naissance, ni e-mail."""
from ninja import Schema

from annonces.schemas import AnnonceEquipePublic, AnnonceEquipierPublic, CategorieResume


class CritereSuggestionOut(Schema):
    critere: str
    proximite: str
    points: int


class ExplicationSuggestionOut(Schema):
    criteres: list[CritereSuggestionOut]
    categories_communes: list[CategorieResume]
    langues_communes: list[str]


class CibleSuggestionOut(Schema):
    type: str  # « equipe » ou « equipier »
    equipe: AnnonceEquipePublic | None = None
    equipier: AnnonceEquipierPublic | None = None


class SuggestionOut(Schema):
    id: int
    score: int
    explication: ExplicationSuggestionOut
    cible: CibleSuggestionOut
    nouvelle: bool


class AnnonceSuggereeOut(Schema):
    type: str
    id: int
    libelle: str  # nom de l'equipe, ou vide pour l'annonce d'equipier
    course_uid: str
    course_nom: str
    publique: bool


class GroupeSuggestionsOut(Schema):
    annonce: AnnonceSuggereeOut
    suggestions: list[SuggestionOut]


class SuggestionsVuesIn(Schema):
    ids: list[int]


class SuggestionsNouvellesOut(Schema):
    total: int


class CompteurGroupeOut(Schema):
    """Agregats seulement : aucune liste de personnes (fiche 6.1)."""

    categorie: CategorieResume
    nb_equipiers: int
    langue_principale: str | None
    nb_langue_principale: int
