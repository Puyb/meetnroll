"""Requetes de lecture partagees (fiche 1.5)."""
from django.db.models import IntegerField, Value


def avec_compteurs(queryset):
    """Annote ``nb_equipiers`` et ``nb_equipes`` : annonces actives et publiques de la course.

    Valent 0 tant que les annonces (fiche 2.1) n'existent pas ; 2.1 remplace ces valeurs par
    des sous-requetes (pas de N+1 sur la liste des courses).
    """
    return queryset.annotate(
        nb_equipiers=Value(0, output_field=IntegerField()),
        nb_equipes=Value(0, output_field=IntegerField()),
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
