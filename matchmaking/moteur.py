"""Moteur de matchmaking (fiche 5.1) : filtres eliminatoires et score, sans acces a la base et
sans aucun critere geographique (Q18). L'explication ne contient que des codes."""
from dataclasses import dataclass
from typing import Literal, Optional

from django.conf import settings

Objectif = Literal["fun", "performance", "classement"]
Niveau = Literal["debutant", "intermediaire", "confirme", "competition"]
Experience = Literal["aucune", "1_2", "plusieurs"]
Sexe = Literal["H", "F"]

ORDRES = {
    "objectif": ["fun", "performance", "classement"],
    "niveau": ["debutant", "intermediaire", "confirme", "competition"],
    "experience": ["aucune", "1_2", "plusieurs"],
}
BAREME_PAR_DEFAUT = {
    "objectif": [50, 25, 0],
    "niveau": [35, 15, 0, 0],
    "experience": [15, 7, 0],
}


@dataclass(frozen=True)
class AnnonceEquipierData:
    annonce_id: int
    user_id: int
    profil_id: int
    active: bool
    publique: bool
    categories_visees: frozenset
    categories_eligibles: frozenset
    langues: frozenset
    sexe: Sexe
    objectif: Objectif
    niveau: Niveau
    experience_endurance: Optional[Experience]


@dataclass(frozen=True)
class AnnonceEquipeData:
    annonce_id: int
    user_id: int
    profil_id: int
    active: bool
    publique: bool
    categories: frozenset
    langues_acceptees: frozenset
    places: int
    sexe_recherche: Literal["indifferent", "H", "F"]
    composition_h: Optional[int]
    composition_f: Optional[int]
    objectif: Objectif
    niveau: Niveau
    experience_endurance: Optional[Experience]


@dataclass(frozen=True)
class ContexteCourse:
    categories_course: frozenset
    regles_categories: dict
    blocages: frozenset
    conversations: frozenset


@dataclass(frozen=True)
class ResultatScore:
    score: int
    details: dict


def categories_communes(e, i, ctx) -> frozenset:
    cat_e = e.categories or ctx.categories_course
    cat_i = i.categories_visees or i.categories_eligibles
    return frozenset(cat_e & cat_i & i.categories_eligibles)


def composition_compatible(e, i, ctx, categories) -> bool:
    """Compatibilite de composition (fiche 5.2)."""
    from .composition import compatible

    return compatible(e, i, ctx, categories)


def raison_incompatibilite(e, i, ctx) -> Optional[str]:
    """None si la paire est compatible, sinon le code de la premiere regle violee (logs et
    tests seulement, jamais affiche)."""
    if not (e.active and i.active):
        return "inactive"
    if e.places < 1:
        return "plus_de_place"
    if e.user_id == i.user_id:
        return "meme_compte"
    communes = categories_communes(e, i, ctx)
    if ctx.categories_course and not communes:
        return "categories"
    if not composition_compatible(e, i, ctx, communes):
        return "composition"
    if not (e.langues_acceptees & i.langues):
        return "langue"
    if e.sexe_recherche not in ("indifferent", i.sexe):
        return "sexe_recherche"
    if (e.user_id, i.user_id) in ctx.blocages or (i.user_id, e.user_id) in ctx.blocages:
        return "blocage"
    if (e.profil_id, i.profil_id) in ctx.conversations:
        return "conversation"
    return None


def _categories_affichees(e, i, ctx):
    from .composition import categories_compatibles

    return categories_compatibles(e, i, ctx, categories_communes(e, i, ctx))


def _proximite(ecart):
    return {0: "identique", 1: "proche"}.get(ecart, "eloigne")


def score(e, i, ctx, bareme=None) -> ResultatScore:
    bareme = bareme or getattr(settings, "MATCHMAKING_BAREME", BAREME_PAR_DEFAUT)
    valeurs = {
        "objectif": (e.objectif, i.objectif),
        "niveau": (e.niveau, i.niveau),
        "experience": (e.experience_endurance, i.experience_endurance),
    }
    total = maximum = 0
    criteres = []
    for critere in ("objectif", "niveau", "experience"):
        points_possibles = bareme[critere]
        maximum += points_possibles[0]
        a, b = valeurs[critere]
        if not a or not b:
            criteres.append({"critere": critere, "proximite": "non_renseigne", "points": 0})
            continue
        ordre = ORDRES[critere]
        ecart = abs(ordre.index(a) - ordre.index(b))
        points = points_possibles[min(ecart, len(points_possibles) - 1)]
        total += points
        criteres.append({"critere": critere, "proximite": _proximite(ecart), "points": points})
    return ResultatScore(
        score=round(100 * total / maximum) if maximum else 0,
        details={
            "criteres": criteres,
            "categories_communes": sorted(_categories_affichees(e, i, ctx)),
            "langues_communes": sorted(e.langues_acceptees & i.langues),
        },
    )


def evaluer(e, i, ctx, bareme=None) -> Optional[ResultatScore]:
    """None si incompatible, sinon le score."""
    if raison_incompatibilite(e, i, ctx) is not None:
        return None
    return score(e, i, ctx, bareme)
