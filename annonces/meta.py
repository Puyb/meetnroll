"""Balises meta des fiches d'annonce (fiche 2.6), resolues avec les droits d'un anonyme."""
from dataclasses import replace

from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from courses.schemas import url_logo
from meetnroll.meta import Meta, enregistrer_meta

from .models import AnnonceEquipe, AnnonceEquipier


def _annonce(modele, uid, id):
    return (modele.objects.listables().filter(pk=id, course__uid=uid)
            .select_related("course", "profil").first())


def _meta_course_seule(uid):
    from courses.meta import meta_course

    return meta_course(None, uid)


@enregistrer_meta(r"^/courses/(?P<uid>[a-z0-9-]+)/equipes/(?P<id>\d+)/?$")
def meta_fiche_equipe(request, uid, id):
    annonce = _annonce(AnnonceEquipe, uid, id)
    if annonce is None:
        return _meta_course_seule(uid)
    titre = ngettext("%(nom)s cherche %(n)d équipier · %(course)s",
                     "%(nom)s cherche %(n)d équipiers · %(course)s", annonce.places) % {
        "nom": annonce.profil.nom, "n": annonce.places, "course": annonce.course.nom}
    texte = " ".join((annonce.message or annonce.profil.presentation).split())
    return Meta(
        titre=titre,
        description=texte[:200] or titre,
        image=annonce.profil.logo.url if annonce.profil.logo else url_logo(annonce.course),
    )


@enregistrer_meta(r"^/courses/(?P<uid>[a-z0-9-]+)/equipiers/(?P<id>\d+)/?$")
def meta_fiche_equipier(request, uid, id):
    """Fiche d'equipier : jamais indexee (balise et en-tete X-Robots-Tag)."""
    annonce = _annonce(AnnonceEquipier, uid, id)
    if annonce is None:
        meta = _meta_course_seule(uid) or Meta(titre="", description="")
        return replace(meta, robots="noindex")
    categories = ", ".join(c.nom for c in annonce.categories.order_by("ordre", "nom"))
    morceaux = [categories or _("sans préférence de catégorie"),
                annonce.get_objectif_display()]
    return Meta(
        titre=_("Un équipier cherche une équipe · %(course)s") % {"course": annonce.course.nom},
        description=" · ".join(morceaux),
        image=url_logo(annonce.course),
        robots="noindex",
    )
