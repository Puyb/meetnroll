from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from courses.constantes import AGE_MAJORITE
from courses.eligibilite import age_a


def valider_langues(liste):
    if not liste:
        raise ValidationError(_("Choisissez au moins une langue."), code="vide")
    inconnues = [code for code in liste if code not in settings.LANGUES_PROPOSEES]
    if inconnues:
        raise ValidationError(_("Langue inconnue : %(codes)s."), code="inconnue",
                              params={"codes": ", ".join(inconnues)})
    valider_sans_doublon(liste)


def valider_non_vide(liste):
    if not liste:
        raise ValidationError(_("Choisissez au moins une valeur."), code="vide")


def valider_sans_doublon(liste):
    if len(set(liste)) != len(liste):
        raise ValidationError(_("Une même valeur est choisie deux fois."), code="doublon")


def valider_majeur(date_naissance):
    """18 ans revolus a la date de saisie (Meet and Roll est reserve aux majeurs)."""
    if date_naissance and age_a(date_naissance, timezone.localdate()) < AGE_MAJORITE:
        raise ValidationError(_("Meet and Roll est réservé aux personnes majeures."),
                              code="mineur")


def valider_pseudo(valeur):
    if len((valeur or "").strip()) < 2:
        raise ValidationError(_("Au moins 2 caractères."), code="trop_court")
