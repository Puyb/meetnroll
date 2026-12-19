"""Balises meta et Open Graph des pages publiques des courses (fiche 1.5, registre de 0.4)."""
from django.utils import formats
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from meetnroll.meta import Meta, enregistrer_meta

from .models import Course
from .schemas import url_logo
from .selecteurs import avec_compteurs


@enregistrer_meta(r"^/$")
def meta_accueil(request):
    return Meta(
        titre=_("Meet and Roll — la bourse aux équipiers"),
        description=_(
            "Équipiers sans équipe et équipes qui ont des places : trouvez-vous pour les "
            "courses de roller en équipe."
        ),
    )


@enregistrer_meta(r"^/courses/(?P<uid>[a-z0-9-]+)/?$")
def meta_course(request, uid):
    course = avec_compteurs(Course.objects.filter(active=True, publiee=True, uid=uid)).first()
    if course is None:
        return None
    if course.terminee:
        return Meta(titre="", description="", robots="noindex")
    lieu = course.ville
    if course.pays:
        lieu = f"{lieu} ({course.pays.name})"
    morceaux = [formats.date_format(course.date_course, "DATE_FORMAT"), lieu]
    morceaux.append(ngettext("%(n)d équipier cherche une équipe",
                             "%(n)d équipiers cherchent une équipe",
                             course.nb_equipiers) % {"n": course.nb_equipiers})
    morceaux.append(ngettext("%(n)d équipe a des places", "%(n)d équipes ont des places",
                             course.nb_equipes) % {"n": course.nb_equipes})
    return Meta(
        titre=_("%(nom)s — Meet and Roll") % {"nom": course.nom},
        description=" · ".join(morceaux),
        image=url_logo(course),
    )
