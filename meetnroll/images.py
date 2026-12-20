"""Images envoyees par les membres : logo de course, photo de profil, logo d'equipe.

JPEG, PNG ou WebP, ``TAILLE_MAX_IMAGE`` (5 Mo) avant redimensionnement. Le redimensionnement
et la suppression des metadonnees EXIF sont faits par django-resized (``keep_meta=False``).
"""
import os

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

FORMATS_ACCEPTES = {"JPEG", "PNG", "WEBP"}


def valider_image(fichier, champ="fichier"):
    if fichier.size > settings.TAILLE_MAX_IMAGE:
        raise ValidationError({champ: _("Image trop lourde (5 Mo au maximum).")})
    try:
        forms.ImageField().clean(fichier)
    except ValidationError as erreur:
        raise ValidationError({champ: erreur.messages}) from erreur
    if getattr(getattr(fichier, "image", None), "format", None) not in FORMATS_ACCEPTES:
        raise ValidationError({champ: _("Format accepté : JPEG, PNG ou WebP.")})
    fichier.seek(0)


def remplacer_image(objet, nom_champ, fichier, champ_erreur="fichier"):
    """Valide, enregistre la nouvelle image puis supprime l'ancien fichier."""
    valider_image(fichier, champ_erreur)
    champ = getattr(objet, nom_champ)
    ancien = champ.name if champ else None
    champ.save(os.path.basename(fichier.name), fichier, save=False)
    objet.save(update_fields=[nom_champ, "modifie_le"])
    if ancien and ancien != champ.name:
        champ.storage.delete(ancien)
    return objet


def supprimer_image(objet, nom_champ):
    champ = getattr(objet, nom_champ)
    if champ:
        champ.delete(save=False)
        setattr(objet, nom_champ, None if objet._meta.get_field(nom_champ).null else "")
        objet.save(update_fields=[nom_champ, "modifie_le"])
    return objet
