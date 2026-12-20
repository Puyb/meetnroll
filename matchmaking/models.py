"""Suggestions de matchmaking (fiche 5.3). Une paire devenue incompatible garde sa ligne
(compatible=False) : ses « pas interesse » et dates de notification sont conserves."""
from django.db import models
from django.utils.translation import gettext_lazy as _


class Suggestion(models.Model):
    annonce_equipe = models.ForeignKey("annonces.AnnonceEquipe", on_delete=models.CASCADE,
                                       related_name="suggestions")
    annonce_equipier = models.ForeignKey("annonces.AnnonceEquipier", on_delete=models.CASCADE,
                                         related_name="suggestions")
    score = models.PositiveSmallIntegerField()
    details = models.JSONField(default=dict)  # codes seulement (moteur.score)
    compatible = models.BooleanField(default=True)
    creee_le = models.DateTimeField(auto_now_add=True)
    calculee_le = models.DateTimeField()
    notifiee_equipe_le = models.DateTimeField(null=True, blank=True)
    notifiee_equipier_le = models.DateTimeField(null=True, blank=True)
    vue_par_equipe_le = models.DateTimeField(null=True, blank=True)  # onglet (fiche 5.4)
    vue_par_equipier_le = models.DateTimeField(null=True, blank=True)
    ecartee_par_equipe = models.BooleanField(default=False)
    ecartee_par_equipier = models.BooleanField(default=False)

    class Meta:
        verbose_name = _("suggestion")
        verbose_name_plural = _("suggestions")
        constraints = [models.UniqueConstraint(fields=["annonce_equipe", "annonce_equipier"],
                                               name="suggestion_unique")]
        indexes = [models.Index(fields=["annonce_equipe", "compatible"]),
                   models.Index(fields=["annonce_equipier", "compatible"])]


class InvitationFormation(models.Model):
    """Invitation a lancer une equipe en formation envoyee dans un digest (fiche 6.3) : une
    seule par annonce et par categorie."""

    annonce_equipier = models.ForeignKey("annonces.AnnonceEquipier", on_delete=models.CASCADE,
                                         related_name="invitations_formation")
    categorie = models.ForeignKey("courses.Categorie", on_delete=models.CASCADE,
                                  related_name="+")
    langue = models.CharField(_("langue"), max_length=5)
    envoyee_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("invitation à lancer une équipe")
        verbose_name_plural = _("invitations à lancer une équipe")
        constraints = [models.UniqueConstraint(fields=["annonce_equipier", "categorie"],
                                               name="invitation_formation_unique")]
