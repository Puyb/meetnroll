"""Compteurs et groupes d'equipiers par categorie (fiche 6.1). Seules les annonces actives et
publiques des courses ouvertes comptent ; une meme personne peut compter dans plusieurs
categories et plusieurs langues. Aucune liste de personnes n'est exposee : des chiffres."""
from collections import Counter
from dataclasses import dataclass

from django.conf import settings

from annonces.choix import StatutAnnonce
from annonces.models import AnnonceEquipier
from courses.eligibilite import date_reference, eligibilite

SEUIL_AFFICHAGE = 2
MINIMUM_GROUPE = 2


@dataclass(frozen=True)
class CompteurCategorie:
    categorie_id: int
    nb_equipiers: int
    langue_principale: str | None
    nb_langue_principale: int


@dataclass(frozen=True)
class GroupeCompatible:
    categorie_id: int
    langue: str
    annonces_equipier_ids: frozenset


def _rang_langue(code):
    try:
        return settings.LANGUES_PROPOSEES.index(code)
    except ValueError:
        return len(settings.LANGUES_PROPOSEES)


def _membres_par_categorie(course):
    """{categorie: [(annonce_id, langues)]} pour les equipiers qui comptent."""
    if not course.inscriptions_ouvertes or not course.visible:
        return {}, {}
    categories = {c.pk: c for c in course.categories.all()}
    if not categories:
        return {}, {}
    reference = date_reference(course)
    membres = {pk: [] for pk in categories}
    annonces = (AnnonceEquipier.objects
                .filter(course=course, statut=StatutAnnonce.ACTIVE, publique=True)
                .select_related("profil").prefetch_related("categories"))
    for annonce in annonces:
        profil = annonce.profil
        eligibles = {pk for pk, c in categories.items() if eligibilite(
            c, date_naissance=profil.date_naissance, sexe=profil.sexe, patins=profil.patins,
            date_reference=reference).eligible}
        visees = {c.pk for c in annonce.categories.all()}
        for pk in (visees or eligibles) & eligibles:
            membres[pk].append((annonce.pk, set(profil.langues)))
    return categories, membres


def groupes_par_categorie(course) -> list[CompteurCategorie]:
    categories, membres = _membres_par_categorie(course)
    compteurs = []
    for pk, liste in membres.items():
        langues = Counter(code for _id, codes in liste for code in codes)
        principale = min(langues, key=lambda c: (-langues[c], _rang_langue(c))) if langues \
            else None
        compteurs.append(CompteurCategorie(
            categorie_id=pk, nb_equipiers=len(liste), langue_principale=principale,
            nb_langue_principale=langues[principale] if principale else 0))
    ordre = {pk: (c.ordre, c.nom) for pk, c in categories.items()}
    return sorted(compteurs, key=lambda c: ordre[c.categorie_id])


def groupes_compatibles(course) -> list[GroupeCompatible]:
    """Pour chaque (categorie, langue), les equipiers qui comptent et parlent la langue ;
    seuls les groupes d'au moins min_equipiers (2 au minimum) sont gardes."""
    categories, membres = _membres_par_categorie(course)
    groupes = []
    for pk, liste in membres.items():
        minimum = max(categories[pk].min_equipiers or 0, MINIMUM_GROUPE)
        par_langue = {}
        for annonce_id, codes in liste:
            for code in codes:
                par_langue.setdefault(code, set()).add(annonce_id)
        for code, ids in par_langue.items():
            if len(ids) >= minimum:
                groupes.append(GroupeCompatible(categorie_id=pk, langue=code,
                                                annonces_equipier_ids=frozenset(ids)))
    return sorted(groupes, key=lambda g: (-len(g.annonces_equipier_ids), g.categorie_id,
                                          _rang_langue(g.langue)))


def compteurs_affiches(course):
    """Compteurs d'au moins SEUIL_AFFICHAGE equipiers, avec leur categorie."""
    categories = {c.pk: c for c in course.categories.all()}
    return [(categories[c.categorie_id], c) for c in groupes_par_categorie(course)
            if c.nb_equipiers >= SEUIL_AFFICHAGE]
