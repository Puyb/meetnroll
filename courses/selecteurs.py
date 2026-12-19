"""Requetes de lecture partagees (fiche 1.5)."""
from django.db.models import Count, IntegerField, OuterRef, Subquery
from django.db.models.functions import Coalesce


def _nombre_listables(modele):
    sous_requete = (
        modele.objects.listables().filter(course=OuterRef("pk")).order_by()
        .values("course").annotate(n=Count("pk")).values("n")[:1]
    )
    return Coalesce(Subquery(sous_requete, output_field=IntegerField()), 0)


def avec_compteurs(queryset):
    """Annote ``nb_equipiers`` et ``nb_equipes`` : annonces listees publiquement (actives,
    publiques, compte verifie ; fiche 2.5), en sous-requetes pour eviter les N+1."""
    from annonces.models import AnnonceEquipe, AnnonceEquipier

    return queryset.annotate(
        nb_equipiers=_nombre_listables(AnnonceEquipier),
        nb_equipes=_nombre_listables(AnnonceEquipe),
    )


def epreuves(categories):
    """Regroupe les categories par epreuve, dans l'ordre defini par le proprietaire.

    Les groupes suivent l'ordre de leur premiere categorie ; les categories sans epreuve
    forment un groupe de nom vide.
    """
    groupes: dict[str, list] = {}
    for categorie in sorted(categories, key=lambda c: (c.ordre, c.nom)):
        groupes.setdefault(categorie.epreuve, []).append(categorie)
    return [{"nom": nom, "categories": liste} for nom, liste in groupes.items()]
