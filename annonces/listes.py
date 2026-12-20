"""Listes publiques des annonces d'une course, filtres et recherche (fiche 2.5).

Aucun filtre sur l'age : il n'existe ni parametre ni calcul qui permettrait de le deduire.
"""
from django.contrib.postgres.search import SearchQuery, SearchVector

from courses.eligibilite import date_reference, eligibilite

from .models import AnnonceEquipe, AnnonceEquipier

CONFIG_RECHERCHE = "mnr_simple"
PAR_PAGE = 20

CHAMPS_RECHERCHE = {
    AnnonceEquipier: ["profil__pseudo", "profil__presentation", "profil__courses_passees",
                      "profil__club", "message", "meilleur_temps"],
    AnnonceEquipe: ["profil__nom", "profil__presentation", "profil__courses_passees",
                    "message", "meilleur_temps"],
}


def _rechercher(queryset, modele, q):
    vecteur = SearchVector(*CHAMPS_RECHERCHE[modele], config=CONFIG_RECHERCHE)
    requete = SearchQuery(q, search_type="websearch", config=CONFIG_RECHERCHE)
    return queryset.annotate(recherche=vecteur).filter(recherche=requete)


def _par_categorie(queryset, course, ids, equipier):
    """Annonces qui visent une des categories, ou aucune (« sans preference ») ; pour un
    equipier sans preference, seulement s'il est eligible a l'une d'elles."""
    categories = list(course.categories.filter(pk__in=ids))
    if not categories:
        return queryset.none()
    visant = set(queryset.filter(categories__in=categories).values_list("pk", flat=True))
    sans = queryset.filter(categories__isnull=True)
    if equipier:
        reference = date_reference(course)
        sans_retenues = {
            annonce.pk for annonce in sans.select_related("profil")
            if any(eligibilite(c, date_naissance=annonce.profil.date_naissance,
                               sexe=annonce.profil.sexe, patins=annonce.profil.patins,
                               date_reference=reference).eligible for c in categories)
        }
    else:
        sans_retenues = set(sans.values_list("pk", flat=True))
    return queryset.filter(pk__in=visant | sans_retenues)


# Filtre -> champ (``__in`` sur une valeur, ``__overlap`` sur une liste du profil).
FILTRES_SIMPLES = {
    "niveau": "profil__niveau__in",
    "pratique": "profil__pratiques__overlap",
    "objectif": "objectif__in",
    "experience": "profil__experience_endurance__in",
    "participations": "participations_course__in",
}
FILTRES_EQUIPIER = {
    "langue": "profil__langues__overlap",
    "sexe": "profil__sexe__in",
    "patins": "profil__patins__in",
}
FILTRES_EQUIPE = {"langue": "profil__langues_acceptees__overlap"}


def filtrer(modele, course, filtres):
    equipier = modele is AnnonceEquipier
    qs = modele.objects.listables().filter(course=course)
    correspondance = {**FILTRES_SIMPLES, **(FILTRES_EQUIPIER if equipier else FILTRES_EQUIPE)}
    conditions = {champ: getattr(filtres, nom) for nom, champ in correspondance.items()
                  if getattr(filtres, nom, None)}
    qs = qs.filter(**conditions)
    if filtres.categorie:
        qs = _par_categorie(qs, course, filtres.categorie, equipier)
    if filtres.q and filtres.q.strip():
        qs = _rechercher(qs, modele, filtres.q.strip())
    return qs.order_by("-publiee_le", "-pk")


def page(queryset, numero):
    numero = max(numero or 1, 1)
    total = queryset.count()
    debut = (numero - 1) * PAR_PAGE
    pks = list(queryset.values_list("pk", flat=True)[debut:debut + PAR_PAGE])
    annonces = queryset.model.objects.select_related("course", "profil").prefetch_related(
        "categories", "course__categories").in_bulk(pks)
    return {"items": [annonces[pk] for pk in pks], "total": total, "page": numero}
