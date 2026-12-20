"""Profils (permanents) et annonces (une par course), fiche 2.1.

Le profil d'equipier ne contient ni pays, ni ville, ni code postal (Q17) ; l'age n'est jamais
expose par une propriete (seulement ``age_a(date)``), pour ne pas finir dans un schema.
"""
import os
import uuid

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Exists, OuterRef, Q
from django.db.models.signals import m2m_changed
from django.dispatch import receiver
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_countries.fields import CountryField
from django_resized import ResizedImageField

from courses.eligibilite import age_a
from courses.models import aujourd_hui

from .choix import (
    STATUTS_CLOS,
    STATUTS_NON_CLOS,
    ExperienceEndurance,
    Niveau,
    Objectif,
    ParticipationsCourse,
    Patins,
    Pratique,
    Sexe,
    SexeRecherche,
    StatutAnnonce,
)
from .validateurs import (
    valider_langues,
    valider_majeur,
    valider_non_vide,
    valider_pseudo,
    valider_sans_doublon,
)


class TransitionInterdite(Exception):
    """Changement de statut non autorise (converti en 409 par l'API)."""

    def __init__(self, code="transition_interdite", message=""):
        self.code = code
        super().__init__(message or code)


def _nom_aleatoire(dossier):
    def chemin(instance, nom_fichier):
        extension = os.path.splitext(nom_fichier)[1].lower()[:5]
        return f"{dossier}/{uuid.uuid4().hex}{extension}"

    return chemin


# Fonctions nommees (et non des lambdas) : les migrations doivent pouvoir les importer.
def chemin_photo(instance, nom_fichier):
    return _nom_aleatoire("profils/photos")(instance, nom_fichier)


def chemin_logo(instance, nom_fichier):
    return _nom_aleatoire("equipes/logos")(instance, nom_fichier)


def _liste_pratiques():
    return ArrayField(
        models.CharField(max_length=20, choices=Pratique.choices),
        verbose_name=_("pratiques"), validators=[valider_non_vide, valider_sans_doublon],
    )


def _liste_langues(nom):
    return ArrayField(models.CharField(max_length=2), verbose_name=nom,
                      validators=[valider_langues])


class ProfilEquipier(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="profil_equipier")
    pseudo = models.CharField(_("pseudo"), max_length=30, validators=[valider_pseudo])
    date_naissance = models.DateField(_("date de naissance"), validators=[valider_majeur])
    sexe = models.CharField(_("sexe (au sens du règlement sportif)"), max_length=1,
                            choices=Sexe.choices)
    langues = _liste_langues(_("langues parlées"))
    pratiques = _liste_pratiques()
    niveau = models.CharField(_("niveau"), max_length=20, choices=Niveau.choices)
    patins = models.CharField(_("patins"), max_length=10, choices=Patins.choices)
    club = models.CharField(_("club"), max_length=200, blank=True)
    experience_endurance = models.CharField(_("expérience de l'endurance"), max_length=10,
                                            choices=ExperienceEndurance.choices, blank=True)
    courses_passees = models.TextField(_("courses passées"), blank=True)
    presentation = models.TextField(_("présentation"), blank=True)
    photo = ResizedImageField(_("photo"), size=[800, 800], keep_meta=False, quality=85,
                              upload_to=chemin_photo, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("profil d'équipier")
        verbose_name_plural = _("profils d'équipiers")

    def __str__(self):
        return self.pseudo

    def clean(self):
        super().clean()
        self.pseudo = (self.pseudo or "").strip()

    def age_a(self, date_reference):
        return age_a(self.date_naissance, date_reference)


class ProfilEquipe(models.Model):
    responsable = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name="profils_equipe")
    nom = models.CharField(_("nom de l'équipe"), max_length=200)
    nom_capitaine_public = models.CharField(_("nom du capitaine (public)"), max_length=100,
                                            blank=True)
    pays = CountryField(_("pays"))
    ville = models.CharField(_("ville"), max_length=200, blank=True)
    region = models.CharField(_("région"), max_length=200, blank=True)
    langues_acceptees = _liste_langues(_("langues acceptées"))
    site_web = models.URLField(_("site web"), blank=True)
    logo = ResizedImageField(_("logo"), size=[800, 800], keep_meta=False,
                             upload_to=chemin_logo, blank=True)
    pratiques = _liste_pratiques()
    niveau = models.CharField(_("niveau"), max_length=20, choices=Niveau.choices)
    experience_endurance = models.CharField(_("expérience de l'endurance"), max_length=10,
                                            choices=ExperienceEndurance.choices, blank=True)
    courses_passees = models.TextField(_("courses passées"), blank=True)
    presentation = models.TextField(_("présentation"), blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("profil d'équipe")
        verbose_name_plural = _("profils d'équipes")

    def __str__(self):
        return self.nom


class AnnonceQuerySet(models.QuerySet):
    def non_closes(self):
        return self.filter(statut__in=STATUTS_NON_CLOS)

    def listables(self):
        """Annonces affichees publiquement : actives, publiques, course visible, e-mail du
        compte verifie (pas de publication avant verification, §8.3)."""
        from allauth.account.models import EmailAddress

        chemin = self.model.CHEMIN_UTILISATEUR
        verifiee = EmailAddress.objects.filter(
            user=OuterRef(chemin), email__iexact=OuterRef(f"{chemin}__email"), verified=True
        )
        return self.filter(
            statut=StatutAnnonce.ACTIVE, publique=True, course__active=True,
            course__publiee=True, course__date_course__gte=aujourd_hui(),
        ).filter(Exists(verifiee))

    def de_l_utilisateur(self, user):
        if not getattr(user, "is_authenticated", False):
            return self.none()
        return self.filter(**{self.model.CHEMIN_UTILISATEUR: user})


class AnnonceBase(models.Model):
    course = models.ForeignKey("courses.Course", on_delete=models.CASCADE, related_name="+")
    categories = models.ManyToManyField("courses.Categorie", blank=True,
                                        verbose_name=_("catégories"))
    objectif = models.CharField(_("objectif"), max_length=20, choices=Objectif.choices)
    participations_course = models.CharField(_("participations à cette course"), max_length=10,
                                             choices=ParticipationsCourse.choices, blank=True)
    meilleur_temps = models.CharField(_("meilleur temps ou résultat"), max_length=200,
                                      blank=True)
    message = models.TextField(_("message"), blank=True)
    publique = models.BooleanField(_("publique"), default=False)
    statut = models.CharField(_("statut"), max_length=10, choices=StatutAnnonce.choices,
                              default=StatutAnnonce.ACTIVE)
    publiee_le = models.DateTimeField(null=True, blank=True)
    confirmee_le = models.DateTimeField(default=timezone.now)
    rappels_sans_reponse = models.PositiveSmallIntegerField(default=0)
    dernier_rappel_le = models.DateTimeField(null=True, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    objects = AnnonceQuerySet.as_manager()

    # Chemin vers le compte de l'auteur (requetes de AnnonceQuerySet).
    CHEMIN_UTILISATEUR = ""

    class Meta:
        abstract = True

    @property
    def auteur(self):
        raise NotImplementedError

    @property
    def close(self):
        return self.statut in STATUTS_CLOS

    def save(self, *args, **kwargs):
        if self.publique and self.publiee_le is None:
            self.publiee_le = timezone.now()
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "publiee_le"}
        super().save(*args, **kwargs)

    # --- Cycle de vie : chaque transition relit le statut en base, sous verrou ---

    @transaction.atomic
    def _changer(self, depuis, vers, **champs):
        actuel = type(self).objects.select_for_update().values_list("statut", flat=True).get(
            pk=self.pk
        )
        if actuel not in depuis:
            raise TransitionInterdite(message=f"{actuel} -> {vers}")
        self.statut = vers
        for nom, valeur in champs.items():
            setattr(self, nom, valeur)
        self.save(update_fields=["statut", "modifie_le", *champs])
        self._recalculer_suggestions()

    def _recalculer_suggestions(self):
        """Recalcul cible des suggestions apres le commit (fiche 5.3)."""
        from matchmaking.services import notifier_changement

        notifier_changement(self)

    def _exiger_inscriptions_ouvertes(self):
        if not self.course.inscriptions_ouvertes:
            raise TransitionInterdite("inscriptions_closes")

    def _remise_a_zero(self):
        return {"rappels_sans_reponse": 0, "confirmee_le": timezone.now()}

    def desactiver(self, par="auteur"):
        """``par`` : « auteur » ou « rappels » (fiche 2.8, e-mail distinct)."""
        self._changer([StatutAnnonce.ACTIVE], StatutAnnonce.DESACTIVEE)

    def reactiver(self):
        self._exiger_inscriptions_ouvertes()
        self._changer([StatutAnnonce.DESACTIVEE], StatutAnnonce.ACTIVE, **self._remise_a_zero())

    def marquer_pourvue(self):
        self._changer([StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE], StatutAnnonce.POURVUE)

    def _autre_annonce_non_close(self):
        return (type(self).objects.non_closes()
                .filter(profil_id=self.profil_id, course_id=self.course_id)
                .exclude(pk=self.pk).exists())

    def rouvrir(self, **champs):
        """Correction manuelle d'une annonce passee « pourvue » par erreur."""
        self._exiger_inscriptions_ouvertes()
        if self._autre_annonce_non_close():
            raise TransitionInterdite("annonce_existante")
        self._changer([StatutAnnonce.POURVUE], StatutAnnonce.ACTIVE,
                      **self._remise_a_zero(), **champs)

    def expirer(self):
        self._changer([StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE], StatutAnnonce.EXPIREE)

    def suspendre(self, par=None, motif=""):
        """La trace (qui, pourquoi) est geree par la moderation (fiche 4.3)."""
        self._changer([StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE], StatutAnnonce.SUSPENDUE)

    def lever_suspension(self):
        self._changer([StatutAnnonce.SUSPENDUE], StatutAnnonce.ACTIVE)

    def confirmer_actualite(self):
        self._changer([StatutAnnonce.ACTIVE], StatutAnnonce.ACTIVE, **self._remise_a_zero())

    @transaction.atomic
    def _visibilite(self, publique):
        statut = type(self).objects.select_for_update().values_list("statut", flat=True).get(
            pk=self.pk
        )
        if statut in STATUTS_CLOS:
            raise TransitionInterdite(message=f"{statut} : visibilite")
        self.publique = publique
        self.save(update_fields=["publique", "modifie_le"])

    def publier(self):
        self._visibilite(True)

    def rendre_privee(self):
        self._visibilite(False)


class AnnonceEquipier(AnnonceBase):
    profil = models.ForeignKey(ProfilEquipier, on_delete=models.CASCADE, related_name="annonces")
    course = models.ForeignKey("courses.Course", on_delete=models.CASCADE,
                               related_name="annonces_equipiers")

    CHEMIN_UTILISATEUR = "profil__user"

    class Meta:
        verbose_name = _("annonce d'équipier")
        verbose_name_plural = _("annonces d'équipiers")
        constraints = [
            models.UniqueConstraint(
                fields=["profil", "course"], condition=Q(statut__in=STATUTS_NON_CLOS),
                name="annonce_equipier_unique_non_close",
            ),
        ]

    def __str__(self):
        return f"{self.profil} — {self.course}"

    @property
    def auteur(self):
        return self.profil.user


class AnnonceEquipe(AnnonceBase):
    profil = models.ForeignKey(ProfilEquipe, on_delete=models.CASCADE, related_name="annonces")
    course = models.ForeignKey("courses.Course", on_delete=models.CASCADE,
                               related_name="annonces_equipes")
    places = models.PositiveSmallIntegerField(_("places à pourvoir"))
    sexe_recherche = models.CharField(_("sexe recherché"), max_length=12,
                                      choices=SexeRecherche.choices,
                                      default=SexeRecherche.INDIFFERENT)
    composition_h = models.PositiveSmallIntegerField(_("hommes déjà dans l'équipe"), null=True,
                                                     blank=True)
    composition_f = models.PositiveSmallIntegerField(_("femmes déjà dans l'équipe"), null=True,
                                                     blank=True)
    # Lancee par un equipier sans equipe (fiche 6.2)
    en_formation = models.BooleanField(_("équipe en formation"), default=False)
    # Numero de l'equipe inscrite sur enduroller (fiche 7.3), pour 7.5 et 7.6
    enduroller_equipe = models.CharField(max_length=50, blank=True, editable=False)
    # Fiche 7.6 : nombre d'equipiers enduroller et places au moment du lien
    enduroller_nombre_au_lien = models.PositiveSmallIntegerField(null=True, blank=True,
                                                                 editable=False)
    enduroller_places_au_lien = models.PositiveSmallIntegerField(null=True, blank=True,
                                                                 editable=False)

    CHEMIN_UTILISATEUR = "profil__responsable"

    class Meta:
        verbose_name = _("annonce d'équipe")
        verbose_name_plural = _("annonces d'équipes")
        constraints = [
            models.UniqueConstraint(
                fields=["profil", "course"], condition=Q(statut__in=STATUTS_NON_CLOS),
                name="annonce_equipe_unique_non_close",
            ),
            models.CheckConstraint(
                condition=Q(places__gte=1) | ~Q(statut=StatutAnnonce.ACTIVE),
                name="annonce_equipe_places_si_active",
            ),
        ]

    def __str__(self):
        return f"{self.profil} — {self.course}"

    @property
    def auteur(self):
        return self.profil.responsable

    def rouvrir(self, places=None):
        """Le responsable remonte ses places dans le meme appel (au moins une)."""
        places = self.places if places is None else places
        if places < 1:
            raise TransitionInterdite("places_requises")
        super().rouvrir(places=places)

    @transaction.atomic
    def retirer_une_place(self):
        """Double acceptation (fiche 3.1) : une place de moins, « pourvue » a zero."""
        annonce = type(self).objects.select_for_update().get(pk=self.pk)
        annonce.places = max(annonce.places - 1, 0)
        champs = ["places", "modifie_le"]
        if annonce.places == 0 and annonce.statut in (StatutAnnonce.ACTIVE,
                                                      StatutAnnonce.DESACTIVEE):
            annonce.statut = StatutAnnonce.POURVUE
            champs.append("statut")
        annonce.save(update_fields=champs)
        self.places, self.statut = annonce.places, annonce.statut
        self._recalculer_suggestions()


@receiver(m2m_changed, sender=AnnonceEquipier.categories.through)
@receiver(m2m_changed, sender=AnnonceEquipe.categories.through)
def _categories_de_la_course(sender, instance, action, pk_set, model, **kwargs):
    """Une annonce ne vise que des categories de sa propre course."""
    if action != "pre_add" or not pk_set or not isinstance(instance, AnnonceBase):
        return
    if model.objects.filter(pk__in=pk_set).exclude(course_id=instance.course_id).exists():
        raise ValidationError({"categories": _("Catégorie d'une autre course.")})
