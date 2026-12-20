"""Compatibilite de composition d'equipe (fiche 5.2, §5.2)."""

REGLES = {
    "": lambda h, f: True,
    "H": lambda h, f: f == 0,
    "F": lambda h, f: h == 0,
    "X": lambda h, f: h >= 1 and f >= 1,
    "HX": lambda h, f: h >= 1,
    "FX": lambda h, f: f >= 1,
}


def composition_compatible(regle_sexe, max_equipiers, composition_h, composition_f, places,
                           sexe_candidat) -> bool:
    """Vrai s'il existe une facon de pourvoir les places restantes, candidat compris, qui
    respecte la regle de sexe et le maximum de la categorie."""
    if composition_h is None and composition_f is None:
        return True  # sans composition, seul sexe_recherche s'applique
    h, f = composition_h or 0, composition_f or 0
    if max_equipiers is not None and h + f + places > max_equipiers:
        return False
    if sexe_candidat == "H":
        h += 1
    else:
        f += 1
    restantes = max(places - 1, 0)
    regle = REGLES.get(regle_sexe or "", REGLES[""])
    return any(regle(h + x, f + restantes - x) for x in range(restantes + 1))


def categories_compatibles(e, i, ctx, categories) -> frozenset:
    """Categories communes pour lesquelles la composition reste possible."""
    gardees = set()
    for categorie in categories:
        regle = ctx.regles_categories.get(categorie, {})
        if composition_compatible(regle.get("sexe", ""), regle.get("max_equipiers"),
                                  e.composition_h, e.composition_f, e.places, i.sexe):
            gardees.add(categorie)
    return frozenset(gardees)


def compatible(e, i, ctx, categories) -> bool:
    if not ctx.categories_course:
        return True  # course sans categorie : rien a verifier
    return bool(categories_compatibles(e, i, ctx, categories))
