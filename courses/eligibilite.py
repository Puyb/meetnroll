"""Eligibilite individuelle aux categories (fiche 2.2). Calcul de l'age partage avec 2.1."""
import calendar
import datetime
from dataclasses import dataclass
from typing import Literal


def age_a(date_naissance: datetime.date, date_reference: datetime.date) -> int:
    """Age en annees revolues. Ne le 29/02 : anniversaire le 28/02 les annees non bissextiles."""
    anniversaire = (date_naissance.month, date_naissance.day)
    if anniversaire == (2, 29) and not calendar.isleap(date_reference.year):
        anniversaire = (2, 28)
    age = date_reference.year - date_naissance.year
    if (date_reference.month, date_reference.day) < anniversaire:
        age -= 1
    return age


@dataclass(frozen=True)
class Raison:
    code: Literal["age_min", "age_max", "sexe", "patins"]
    valeur: int | str  # seuil ou exigence de la categorie, jamais l'age de la personne


@dataclass(frozen=True)
class Resultat:
    eligible: bool
    raisons: tuple[Raison, ...] = ()


# Patins de l'equipier acceptes par une categorie qui exige un type de patins.
PATINS_ACCEPTES = {"quad": {"quad", "les_deux"}, "en_ligne": {"en_ligne", "les_deux"}}


def eligibilite(categorie, *, date_naissance, sexe, patins, date_reference) -> Resultat:
    """Eligibilite d'un individu, sans acces a la base (§5.1).

    HX, FX, X et « sans critere » sont des regles d'equipe (fiche 5.2) : elles ne rendent
    jamais un individu ineligible. Toutes les raisons sont renvoyees, pas seulement la premiere.
    """
    raisons = []
    age = age_a(date_naissance, date_reference)
    if categorie.min_age is not None and age < categorie.min_age:
        raisons.append(Raison("age_min", categorie.min_age))
    if categorie.max_age is not None and age > categorie.max_age:
        raisons.append(Raison("age_max", categorie.max_age))
    if categorie.sexe in ("H", "F") and sexe != categorie.sexe:
        raisons.append(Raison("sexe", categorie.sexe))
    acceptes = PATINS_ACCEPTES.get(categorie.patins)
    if acceptes is not None and patins not in acceptes:
        raisons.append(Raison("patins", categorie.patins))
    return Resultat(eligible=not raisons, raisons=tuple(raisons))


def date_reference(course) -> datetime.date:
    return course.date_age or course.date_course


def categories_avec_eligibilite(course, *, date_naissance, sexe, patins):
    reference = date_reference(course)
    # Ordre du proprietaire (comme la page publique, qui groupe par epreuve dans cet ordre).
    # Tri en Python : profite d'un prefetch_related("course__categories") dans les listes.
    categories = sorted(course.categories.all(), key=lambda c: (c.ordre, c.nom))
    return [
        (categorie, eligibilite(categorie, date_naissance=date_naissance, sexe=sexe,
                                patins=patins, date_reference=reference))
        for categorie in categories
    ]


def categories_possibles(profil, course):
    """Categories auxquelles le profil est individuellement eligible."""
    return [
        categorie for categorie, resultat in categories_avec_eligibilite(
            course, date_naissance=profil.date_naissance, sexe=profil.sexe, patins=profil.patins
        ) if resultat.eligible
    ]
