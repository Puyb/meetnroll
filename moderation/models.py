"""Moderation : signalements (fiche 4.2), suspensions d'annonces (4.2 et 4.3), adresses bannies
(4.3)."""
from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

# Cibles signalables : type de l'API -> (app, modele)
CIBLES = {
    "annonce_equipier": ("annonces", "annonceequipier"),
    "annonce_equipe": ("annonces", "annonceequipe"),
    "profil_equipier": ("annonces", "profilequipier"),
    "profil_equipe": ("annonces", "profilequipe"),
    "message": ("messagerie", "message"),
}


def _limiter(*modeles):
    filtre = Q()
    for app, modele in modeles:
        filtre |= Q(app_label=app, model=modele)
    return filtre


class Signalement(models.Model):
    class Motif(models.TextChoices):
        SPAM = "spam", _("Spam")
        CONTENU = "contenu_inapproprie", _("Contenu inapproprié")
        FAUX_PROFIL = "faux_profil", _("Faux profil")
        MINEUR = "mineur", _("Personne mineure")
        AUTRE = "autre", _("Autre")

    class Statut(models.TextChoices):
        NOUVEAU = "nouveau", _("Nouveau")
        EN_COURS = "en_cours", _("En cours")
        FONDE = "fonde", _("Fondé")
        NON_FONDE = "non_fonde", _("Non fondé")

    ACTIFS = [Statut.NOUVEAU, Statut.EN_COURS, Statut.FONDE]

    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                               related_name="signalements")
    cible_type = models.ForeignKey(ContentType, on_delete=models.CASCADE,
                                   limit_choices_to=_limiter(*CIBLES.values()))
    cible_id = models.PositiveBigIntegerField()
    cible = GenericForeignKey("cible_type", "cible_id")
    course = models.ForeignKey("courses.Course", on_delete=models.SET_NULL, null=True,
                               blank=True, related_name="signalements")
    motif = models.CharField(_("motif"), max_length=30, choices=Motif.choices)
    commentaire = models.TextField(_("commentaire"), max_length=1000, blank=True)
    statut = models.CharField(_("statut"), max_length=10, choices=Statut.choices,
                              default=Statut.NOUVEAU)
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    traite_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, blank=True, related_name="+")
    traite_le = models.DateTimeField(null=True, blank=True)
    note_traitement = models.TextField(blank=True)

    class Meta:
        verbose_name = _("signalement")
        verbose_name_plural = _("signalements")
        ordering = ["-cree_le"]
        constraints = [
            models.UniqueConstraint(fields=["auteur", "cible_type", "cible_id"],
                                    name="signalement_unique_par_auteur"),
        ]
        indexes = [models.Index(fields=["cible_type", "cible_id"])]

    def __str__(self):
        return f"{self.get_motif_display()} — {self.cible_type.model} {self.cible_id}"


class SuspensionQuerySet(models.QuerySet):
    def actives(self):
        return self.filter(levee_le__isnull=True)

    def a_examiner(self):
        return self.actives().filter(origine=Suspension.Origine.AUTO, maintenue_le__isnull=True)

    def de(self, annonce):
        return self.filter(annonce_type=ContentType.objects.get_for_model(annonce),
                           annonce_id=annonce.pk)


class Suspension(models.Model):
    class Origine(models.TextChoices):
        AUTO = "auto_signalements", _("Automatique (signalements)")
        PROPRIETAIRE = "proprietaire_course", _("Propriétaire de la course")
        ADMIN = "admin", _("Admin")

    annonce_type = models.ForeignKey(ContentType, on_delete=models.CASCADE,
                                     limit_choices_to=_limiter(CIBLES["annonce_equipier"],
                                                               CIBLES["annonce_equipe"]))
    annonce_id = models.PositiveBigIntegerField()
    annonce = GenericForeignKey("annonce_type", "annonce_id")
    course = models.ForeignKey("courses.Course", on_delete=models.CASCADE,
                               related_name="suspensions")
    origine = models.CharField(max_length=20, choices=Origine.choices)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                               blank=True, related_name="+")
    motif = models.TextField(blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    levee_le = models.DateTimeField(null=True, blank=True)
    levee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                  null=True, blank=True, related_name="+")
    note_levee = models.TextField(blank=True)
    maintenue_le = models.DateTimeField(null=True, blank=True)
    maintenue_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                      null=True, blank=True, related_name="+")
    note_maintien = models.TextField(blank=True)

    objects = SuspensionQuerySet.as_manager()

    class Meta:
        verbose_name = _("suspension")
        verbose_name_plural = _("suspensions")
        ordering = ["-cree_le"]
        constraints = [
            models.UniqueConstraint(fields=["annonce_type", "annonce_id"],
                                    condition=Q(levee_le__isnull=True),
                                    name="une_suspension_active_par_annonce"),
        ]

    @property
    def a_examiner(self):
        return (self.origine == self.Origine.AUTO and self.levee_le is None
                and self.maintenue_le is None)


class AdresseBannie(models.Model):
    """Empreinte HMAC d'une adresse bannie (jamais l'adresse en clair), fiche 4.3. Conservee
    apres la suppression du compte : un banni ne peut pas se reinscrire."""

    empreinte = models.CharField(max_length=64, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    banni_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                  null=True, blank=True, related_name="+")
    motif = models.TextField(blank=True)

    class Meta:
        verbose_name = _("adresse bannie")
        verbose_name_plural = _("adresses bannies")
