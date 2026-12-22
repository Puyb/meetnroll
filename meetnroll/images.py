"""Images envoyees par les membres : logo de course, photo de profil, logo d'equipe.

JPEG, PNG ou WebP, ``TAILLE_MAX_IMAGE`` (5 Mo) avant redimensionnement et ``PIXELS_MAX_IMAGE``
(40 megapixels) : un petit PNG peut se decompresser en centaines de Mo de memoire. Le champ
``ImageSansMetadonnees`` redimensionne l'image et la re-encode sans aucune metadonnee (EXIF, XMP,
commentaires, chunks texte du PNG) : django-resized ne retire que l'EXIF, et l'XMP peut contenir
des coordonnees GPS. Seuls le profil de couleurs ICC et la transparence sont gardes.
"""
import logging
import os
from io import BytesIO

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models.signals import post_delete
from django.utils.translation import gettext as _
from django_resized import ResizedImageField
from django_resized.forms import ResizedImageFieldFile
from PIL import Image, ImageFile, ImageOps

logger = logging.getLogger(__name__)

FORMATS_ACCEPTES = {"JPEG", "PNG", "WEBP"}
# Informations de l'image source recopiees a l'enregistrement : tout le reste est retire.
INFOS_GARDEES = ("icc_profile", "transparency")


def verifier_pixels(image, champ="fichier"):
    """``image`` : image PIL ouverte. Seul l'en-tete est lu, l'image n'est pas decompressee."""
    largeur, hauteur = image.size
    if largeur * hauteur > settings.PIXELS_MAX_IMAGE:
        raise ValidationError({champ: _("Image trop grande (40 mégapixels au maximum).")})


class FichierImageSansMetadonnees(ResizedImageFieldFile):
    def save(self, name, content, save=True):
        content.seek(0)
        with Image.open(content) as source:
            verifier_pixels(source, self.field.name)  # aussi pour l'admin et l'integration
            format_ = source.format
            infos = {cle: source.info[cle] for cle in INFOS_GARDEES if cle in source.info}
            # Applique l'orientation EXIF aux pixels, puisque l'EXIF disparait.
            image = ImageOps.exif_transpose(source)
        image.info = {}
        image.thumbnail(self.field.size, Image.Resampling.LANCZOS)
        ImageFile.MAXBLOCK = max(ImageFile.MAXBLOCK, image.size[0] * image.size[1])
        if self.field.quality not in (None, -1):
            infos["quality"] = self.field.quality
        tampon = BytesIO()
        image.save(tampon, format=format_, **infos)
        super(ResizedImageFieldFile, self).save(
            self.get_name(name, format_), ContentFile(tampon.getvalue()), save)


def supprimer_fichier(fichier):
    """Supprime le fichier apres le commit. Un fichier introuvable est signale : le processus
    n'a peut-etre pas le volume ``media`` (le stockage ignore cette erreur sans rien dire)."""
    if not fichier:
        return
    nom, stockage = fichier.name, fichier.storage

    def supprimer():
        if not stockage.exists(nom):
            logger.warning("Image introuvable, non supprimee : %s (volume media monte ?)", nom)
            return
        stockage.delete(nom)

    transaction.on_commit(supprimer)


class ImageSansMetadonnees(ResizedImageField):
    """``ResizedImageField`` reduit a ``size`` et ``quality``, sans aucune metadonnee.

    Le fichier est supprime avec la ligne, quelle que soit la voie (suppression de compte,
    cascade, purge, admin) : revue de code du 22/12/2026, point 12."""

    attr_class = FichierImageSansMetadonnees

    def contribute_to_class(self, cls, name, *args, **kwargs):
        super().contribute_to_class(cls, name, *args, **kwargs)
        if not cls._meta.abstract:
            post_delete.connect(self._apres_suppression, sender=cls, weak=False,
                                dispatch_uid=f"image-{cls._meta.label_lower}-{name}")

    def _apres_suppression(self, sender, instance, **kwargs):
        supprimer_fichier(getattr(instance, self.attname))

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        for option in ("crop", "scale", "keep_meta", "force_format"):
            kwargs.pop(option, None)
        return name, path, args, kwargs


def valider_image(fichier, champ="fichier"):
    if fichier.size > settings.TAILLE_MAX_IMAGE:
        raise ValidationError({champ: _("Image trop lourde (5 Mo au maximum).")})
    try:
        with Image.open(fichier) as image:
            verifier_pixels(image, champ)
    except (OSError, ValueError):
        pass  # pas une image : refusee juste apres par forms.ImageField
    finally:
        fichier.seek(0)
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
