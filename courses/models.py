"""Course (un seul niveau, recreee chaque annee) et Categorie (regles declaratives). Fiche 1.1."""
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_countries.fields import CountryField

from meetnroll.images import ImageSansMetadonnees

from .constantes import (
    AGE_MAJORITE,
    LIEN_ORGANISATION_CHOICES,
    MIXITE_CHOICES,
    PATINS_CHOICES,
    UID_RESERVES,
)

FORMAT_UID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def valide_uid_course(valeur):
    if not FORMAT_UID.match(valeur or ""):
        raise ValidationError(
            _("Lettres minuscules, chiffres et tirets uniquement (par exemple 24h-du-mans-2027)."),
            code="format",
        )
    if valeur in UID_RESERVES:
        raise ValidationError(_("Cet identifiant est réservé."), code="reserve")
    if AliasCourse.objects.filter(slug=valeur).exists():  # espace de noms partage (8.3)
        raise ValidationError(_("Cet identifiant est déjà utilisé par une adresse courte."),
                              code="alias")


def valide_alias(valeur):
    from .constantes import ALIAS_RESERVES

    if not FORMAT_UID.match(valeur or ""):
        raise ValidationError(
            _("Lettres minuscules, chiffres et tirets uniquement (par exemple 24h-du-mans)."),
            code="format")
    if valeur in ALIAS_RESERVES:
        raise ValidationError(_("Cette adresse est réservée."), code="reserve")
    if Course.objects.filter(uid=valeur).exists():
        raise ValidationError(_("Cette adresse est déjà l'identifiant d'une course."),
                              code="uid")


def aujourd_hui():
    return timezone.localdate()


class CourseQuerySet(models.QuerySet):
    def visibles(self):
        return self.filter(active=True, publiee=True, date_course__gte=aujourd_hui()).order_by(
            "date_course", "nom"
        )

    def ouvertes(self):
        return self.visibles().filter(date_fermeture_inscriptions__gt=aujourd_hui())

    def de(self, user):
        if not getattr(user, "is_authenticated", False):
            return self.none()
        return self.filter(proprietaire=user)

    def non_terminees(self):
        return self.filter(date_course__gte=aujourd_hui())


class Course(models.Model):
    class Periode(models.TextChoices):
        OUVERTE = "ouverte", _("Inscriptions ouvertes")
        CLOSE = "close", _("Inscriptions closes")
        TERMINEE = "terminee", _("Terminée")

    proprietaire = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("propriétaire"), null=True, blank=True,
        on_delete=models.SET_NULL, related_name="courses",
    )
    nom = models.CharField(_("nom"), max_length=200)
    uid = models.SlugField(
        _("identifiant"), max_length=100, unique=True, validators=[valide_uid_course],
        error_messages={"unique": _("Cet identifiant est déjà utilisé par une autre course.")},
        help_text=_("Utilisé dans l'adresse de la page, par exemple 24h-du-mans-2027."),
    )
    organisateur = models.CharField(_("organisateur"), max_length=200)
    ville = models.CharField(_("ville"), max_length=200)
    pays = CountryField(_("pays"), default="FR")
    url = models.URLField(_("site web de la course"))
    url_inscription = models.URLField(_("inscriptions officielles"), blank=True)
    logo = ImageSansMetadonnees(
        _("logo"), size=[600, 600], upload_to="courses/logos", blank=True, null=True
    )
    description = models.TextField(_("description"), blank=True)
    lien_organisation = models.CharField(
        _("lien avec l'organisation"), max_length=20, choices=LIEN_ORGANISATION_CHOICES,
        default="autre",
    )
    date_course = models.DateField(_("date de la course"))
    date_fermeture_inscriptions = models.DateField(
        _("fermeture des inscriptions"),
        help_text=_("Les inscriptions sont closes à partir de ce jour."),
    )
    date_age = models.DateField(
        _("date de calcul des âges"), null=True, blank=True,
        help_text=_("À défaut, la date de la course."),
    )
    active = models.BooleanField(_("activée"), default=False)
    publiee = models.BooleanField(_("publiée"), default=False)
    dupliquee_de = models.ForeignKey(
        "self", verbose_name=_("dupliquée de"), null=True, blank=True,
        on_delete=models.SET_NULL, related_name="duplications",
    )
    modele = models.BooleanField(_("proposée comme modèle"), default=False)
    enduroller_key = models.CharField(_("clé enduroller"), max_length=200, blank=True)
    # Fiche 7.2 : l'admin a desactive une course activee d'office depuis enduroller ; une mise a
    # jour venue d'enduroller ne la reactive plus.
    activation_office_refusee = models.BooleanField(default=False, editable=False)
    # Fiche 8.4 : participants de l'edition precedente prevenus (une seule fois)
    anciens_prevenus_le = models.DateTimeField(null=True, blank=True, editable=False)
    cree_le = models.DateTimeField(_("créée le"), auto_now_add=True)
    modifie_le = models.DateTimeField(_("modifiée le"), auto_now=True)

    objects = CourseQuerySet.as_manager()

    class Meta:
        verbose_name = _("course")
        verbose_name_plural = _("courses")
        ordering = ["date_course", "nom"]
        constraints = [
            models.CheckConstraint(
                condition=Q(date_fermeture_inscriptions__lte=F("date_course")),
                name="course_fermeture_avant_course",
            ),
            models.UniqueConstraint(
                fields=["enduroller_key"], condition=~Q(enduroller_key=""),
                name="course_enduroller_key_unique",
            ),
        ]

    def __str__(self):
        return self.nom

    def get_absolute_url(self):
        return f"/courses/{self.uid}"

    def save(self, *args, **kwargs):
        """Envoie les e-mails d'activation (fiches 1.2 et 1.4), comme dans enduroller.

        Toute mise a jour de ``active`` doit donc passer par save(), jamais par update().
        """
        from . import notifications

        creation = self._state.adding
        active_avant = None
        if not creation:
            active_avant = (
                type(self).objects.filter(pk=self.pk).values_list("active", flat=True).first()
            )
        if active_avant and not self.active and self.enduroller_key:
            self.activation_office_refusee = True
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "activation_office_refusee"}
        super().save(*args, **kwargs)
        activation_enduroller = getattr(self, "_activation_enduroller", False)
        if creation:
            if not self.active:
                notifications.course_nouvelle(self)
            elif self.dupliquee_de_id:
                # Activation d'office (fiche 1.4) : pas d'e-mail « course activee » au
                # proprietaire, puisqu'il n'y a pas de passage de False a True.
                notifications.course_activee_office(self)
            elif activation_enduroller:
                notifications.course_activee_enduroller(self)  # fiche 7.2
        elif active_avant is False and self.active:
            if activation_enduroller:
                notifications.course_activee_enduroller(self)
            else:
                notifications.course_activee(self)
        self._prevenir_anciens()

    def _prevenir_anciens(self):
        """Premiere fois visible (activee, publiee, inscriptions ouvertes) : les participants de
        l'edition precedente sont prevenus apres le commit (fiche 8.4), une seule fois."""
        if (self.anciens_prevenus_le or not self.dupliquee_de_id or not self.visible
                or not self.inscriptions_ouvertes):
            return
        from django.db import transaction
        from django.utils import timezone

        self.anciens_prevenus_le = timezone.now()
        type(self).objects.filter(pk=self.pk).update(anciens_prevenus_le=self.anciens_prevenus_le)
        from .anciens import prevenir

        course = self
        transaction.on_commit(lambda: prevenir(course))

    def clean(self):
        super().clean()
        # Seule exception : course creee depuis enduroller en attente d'invitation (fiche 7.2)
        if (self._state.adding and not self.proprietaire_id
                and not getattr(self, "_sans_proprietaire", False)):
            raise ValidationError({"proprietaire": _("Une course doit avoir un propriétaire.")})
        if (self.date_course and self.date_fermeture_inscriptions
                and self.date_fermeture_inscriptions > self.date_course):
            raise ValidationError({
                "date_fermeture_inscriptions": _(
                    "La fermeture des inscriptions doit précéder la course."
                )
            })

    @property
    def date_calcul_age(self):
        return self.date_age or self.date_course

    @property
    def inscriptions_ouvertes(self):
        return aujourd_hui() < self.date_fermeture_inscriptions

    @property
    def terminee(self):
        return aujourd_hui() > self.date_course

    @property
    def periode(self):
        if self.inscriptions_ouvertes:
            return self.Periode.OUVERTE
        if not self.terminee:
            return self.Periode.CLOSE
        return self.Periode.TERMINEE

    @property
    def visible(self):
        return self.active and self.publiee and not self.terminee


class Categorie(models.Model):
    course = models.ForeignKey(
        Course, verbose_name=_("course"), on_delete=models.CASCADE, related_name="categories"
    )
    nom = models.CharField(_("nom"), max_length=200)
    code = models.CharField(_("code"), max_length=50)
    epreuve = models.CharField(
        _("épreuve"), max_length=100, blank=True,
        help_text=_("Regroupement à l'affichage, par exemple 24h, 12h ou 6h."),
    )
    ordre = models.PositiveIntegerField(_("ordre"), default=0)
    min_equipiers = models.PositiveSmallIntegerField(_("équipiers minimum"))
    max_equipiers = models.PositiveSmallIntegerField(_("équipiers maximum"))
    min_age = models.PositiveSmallIntegerField(_("âge minimum"), null=True, blank=True)
    max_age = models.PositiveSmallIntegerField(_("âge maximum"), null=True, blank=True)
    sexe = models.CharField(_("sexe"), max_length=2, choices=MIXITE_CHOICES, blank=True)
    patins = models.CharField(
        _("patins"), max_length=20, choices=PATINS_CHOICES, default="indifferent"
    )
    description = models.TextField(
        _("description"), blank=True,
        help_text=_("Règles complémentaires (âge moyen, etc.), non vérifiées par le site."),
    )

    class Meta:
        verbose_name = _("catégorie")
        verbose_name_plural = _("catégories")
        ordering = ["course", "epreuve", "ordre", "nom"]
        constraints = [
            models.UniqueConstraint(fields=["course", "code"], name="categorie_code_unique"),
            models.CheckConstraint(
                condition=Q(min_equipiers__gte=1) & Q(min_equipiers__lte=F("max_equipiers")),
                name="categorie_bornes_equipiers",
            ),
            models.CheckConstraint(
                condition=Q(min_age__isnull=True) | Q(max_age__isnull=True)
                | Q(min_age__lte=F("max_age")),
                name="categorie_bornes_age",
            ),
        ]

    def __str__(self):
        return f"{self.nom} ({self.code})"

    def clean(self):
        super().clean()
        erreurs = {}
        if self.min_equipiers is not None and self.min_equipiers < 1:
            erreurs["min_equipiers"] = _("Au moins un équipier.")
        elif (self.min_equipiers is not None and self.max_equipiers is not None
              and self.min_equipiers > self.max_equipiers):
            erreurs["max_equipiers"] = _("Le maximum doit être supérieur ou égal au minimum.")
        if (self.min_age is not None and self.max_age is not None
                and self.min_age > self.max_age):
            erreurs["max_age"] = _("L'âge maximum doit être supérieur ou égal à l'âge minimum.")
        if erreurs:
            raise ValidationError(erreurs)

    @property
    def aucun_membre_eligible(self):
        """Vrai si l'age maximum exclut tous les membres, reserves aux majeurs (§9.2)."""
        return self.max_age is not None and self.max_age < AGE_MAJORITE


class InvitationProprietaire(models.Model):
    """Course creee depuis enduroller pour une adresse sans compte (fiche 7.2) : elle reste sans
    proprietaire (et non publiee) jusqu'a la creation du compte avec cette adresse."""

    email = models.EmailField(_("e-mail"))
    course = models.OneToOneField(Course, on_delete=models.CASCADE,
                                  related_name="invitation_proprietaire")
    cree_le = models.DateTimeField(auto_now_add=True)
    expire_le = models.DateTimeField(_("expire le"))
    acceptee_le = models.DateTimeField(_("acceptée le"), null=True, blank=True)

    class Meta:
        verbose_name = _("invitation de propriétaire")
        verbose_name_plural = _("invitations de propriétaires")

    def __str__(self):
        return f"{self.email} → {self.course}"


class AliasCourse(models.Model):
    """Adresse stable a la racine (par exemple /24h-du-mans) vers la prochaine course de la
    lignee (fiche 8.3). Un seul alias par lignee."""

    slug = models.SlugField(_("adresse courte"), unique=True, validators=[valide_alias])
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="alias")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("adresse courte")
        verbose_name_plural = _("adresses courtes")

    def __str__(self):
        return f"/{self.slug}"
