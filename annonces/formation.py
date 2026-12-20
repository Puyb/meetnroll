"""Equipe en formation (fiche 6.2) : un equipier sans equipe lance la sienne a partir de son
annonce. Le profil d'equipe, l'annonce d'equipe et le passage « pourvue » de l'annonce
d'equipier se font dans une seule transaction."""
from django.db import transaction
from django.utils.translation import gettext as _

from courses.eligibilite import date_reference, eligibilite
from meetnroll.api_outils import Conflit

from .choix import StatutAnnonce
from .models import AnnonceEquipe, ProfilEquipe
from .services import _enregistrer, _verifier_creation, valider_categories


def categories_eligibles(annonce):
    profil, course = annonce.profil, annonce.course
    reference = date_reference(course)
    return [c for c in course.categories.order_by("ordre", "nom") if eligibilite(
        c, date_naissance=profil.date_naissance, sexe=profil.sexe, patins=profil.patins,
        date_reference=reference).eligible]


def annonce_equipe_existante(user, course):
    return (AnnonceEquipe.objects.filter(profil__responsable=user, course=course,
                                         statut=StatutAnnonce.ACTIVE).first())


def preremplissage(annonce, categorie=None) -> dict:
    profil = annonce.profil
    eligibles = categories_eligibles(annonce)
    ids_eligibles = {c.pk for c in eligibles}
    visees = {c.pk for c in annonce.categories.all()}
    communes = [c for c in eligibles if c.pk in (visees & ids_eligibles or ids_eligibles)]
    if categorie and categorie in ids_eligibles:
        communes = [c for c in eligibles if c.pk == categorie]
    maximum = max((c.max_equipiers for c in communes), default=None)
    return {
        "valeurs": {
            "nom": "", "nom_capitaine_public": profil.pseudo,
            "pays": annonce.course.pays.code or "FR", "ville": "", "region": "",
            "site_web": "", "presentation": "",
            "langues_acceptees": list(profil.langues), "niveau": profil.niveau,
            "pratiques": list(profil.pratiques),
            "experience_endurance": profil.experience_endurance,
            "courses_passees": profil.courses_passees,
            "categories": [c.pk for c in communes],
            "places": max(maximum - 1, 1) if maximum else None,
            "objectif": annonce.objectif,
            "participations_course": annonce.participations_course,
            "meilleur_temps": annonce.meilleur_temps, "message": annonce.message,
            "publique": True,
        },
        "categories_possibles": eligibles,
        "annonce_equipe_existante": getattr(
            annonce_equipe_existante(profil.user, annonce.course), "pk", None),
    }


def _verifier(user, annonce):
    if annonce.statut != StatutAnnonce.ACTIVE:
        raise Conflit("annonce_non_active", _("Seule une annonce active peut lancer une équipe."))
    existante = annonce_equipe_existante(user, annonce.course)
    if existante:
        raise Conflit("annonce_equipe_existante",
                      _("Vous avez déjà une annonce d'équipe pour cette course."),
                      id=existante.pk)


CHAMPS_PROFIL = ("nom", "nom_capitaine_public", "pays", "ville", "region", "site_web",
                 "presentation", "langues_acceptees", "niveau", "pratiques",
                 "experience_endurance", "courses_passees")


@transaction.atomic
def lancer_equipe(user, annonce, categories=(), **champs) -> AnnonceEquipe:
    """Profil d'equipe + annonce d'equipe en formation ; l'annonce d'equipier passe
    « pourvue » (son auteur a desormais une equipe, la sienne)."""
    annonce = type(annonce).objects.select_for_update().select_related(
        "course", "profil").get(pk=annonce.pk)
    _verifier(user, annonce)
    course = annonce.course
    profil = ProfilEquipe(responsable=user)
    _enregistrer(profil, {k: champs.pop(k) for k in CHAMPS_PROFIL if k in champs})
    _verifier_creation(course, AnnonceEquipe, profil, user)
    eligibles = {c.pk for c in categories_eligibles(annonce)}
    if any(pk not in eligibles for pk in categories):
        from django.core.exceptions import ValidationError

        raise ValidationError({"categories": _(
            "Choisissez des catégories où vous êtes éligible.")})
    sexe = annonce.profil.sexe
    composition = (1, 0) if sexe == "H" else (0, 1)
    valides = valider_categories(course, categories, places=champs.get("places"),
                                 composition=composition)
    from .services import _enregistrer_annonce

    nouvelle = _enregistrer_annonce(
        AnnonceEquipe(profil=profil, course=course), valides,
        {**champs, "composition_h": composition[0], "composition_f": composition[1],
         "en_formation": True})
    annonce.marquer_pourvue()
    from . import notifications

    notifications.annonce_creee(nouvelle)
    return nouvelle
