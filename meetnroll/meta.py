"""Balises meta par route, injectees cote serveur dans le gabarit de la SPA (fiche 0.4).

Les robots de Facebook et des messageries n'executent pas le JavaScript : la vue ``spa``
remplit titre, description et balises Open Graph selon le chemin demande. Chaque app
enregistre ses routes dans un module ``<app>/meta.py`` :

    @enregistrer_meta(r"^/courses/(?P<uid>[\\w-]+)/?$")
    def meta_course(request, uid):
        return Meta(titre=..., description=...)   # ou None : valeurs par defaut du site
"""
import re
from dataclasses import dataclass, replace

from django.utils.module_loading import autodiscover_modules
from django.utils.translation import gettext as _


@dataclass(frozen=True)
class Meta:
    titre: str
    description: str
    image: str | None = None
    robots: str | None = None
    type: str = "website"


_registre: list[tuple[re.Pattern, callable]] = []
_decouvert = False


def enregistrer_meta(motif: str):
    expression = re.compile(motif)

    def decorateur(fonction):
        _registre.append((expression, fonction))
        return fonction

    return decorateur


def meta_par_defaut() -> Meta:
    return Meta(
        titre="Meet and Roll",
        description=_(
            "La bourse aux équipiers des courses de roller en équipe : "
            "trouve ton équipe, trouvez vos équipiers."
        ),
    )


def resoudre_meta(request) -> Meta:
    global _decouvert
    if not _decouvert:
        autodiscover_modules("meta")
        _decouvert = True
    defaut = meta_par_defaut()
    for expression, fonction in _registre:
        correspondance = expression.match(request.path)
        if correspondance:
            meta = fonction(request, **correspondance.groupdict())
            if meta is not None:
                return replace(
                    meta,
                    titre=meta.titre or defaut.titre,
                    description=meta.description or defaut.description,
                )
    return defaut
