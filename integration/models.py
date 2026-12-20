"""Journal des appels d'API d'enduroller (fiche 7.1), sans donnees personnelles."""
from django.db import models
from django.utils.translation import gettext_lazy as _


class AppelIntegration(models.Model):
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)
    methode = models.CharField(max_length=10)
    route = models.CharField(max_length=200)
    statut = models.PositiveSmallIntegerField()
    duree_ms = models.PositiveIntegerField()
    identifiant = models.CharField(_("identifiant métier"), max_length=100, blank=True)

    class Meta:
        verbose_name = _("appel d'intégration")
        verbose_name_plural = _("appels d'intégration")
        ordering = ["-cree_le"]

    def __str__(self):
        return f"{self.methode} {self.route} {self.statut}"


def nouvelle_reference():
    import secrets

    return secrets.token_hex(16)  # 128 bits


class TransfertEquipier(models.Model):
    """Informations transmises par un equipier pour son inscription sur enduroller (fiche
    7.5), avec son consentement. Nom et prenom ne sont collectes que pour ce transfert ; le sexe
    et la date de naissance sont lus dans le profil au moment de la lecture."""

    conversation = models.ForeignKey("messagerie.Conversation", on_delete=models.CASCADE,
                                     related_name="transferts")
    profil_equipier = models.ForeignKey("annonces.ProfilEquipier", on_delete=models.CASCADE,
                                        related_name="transferts")
    nom = models.CharField(_("nom"), max_length=100)
    prenom = models.CharField(_("prénom"), max_length=100)
    reference = models.CharField(max_length=32, unique=True, default=nouvelle_reference)
    consentement_le = models.DateTimeField()
    expire_le = models.DateTimeField()
    consomme_le = models.DateTimeField(null=True, blank=True)
    revoque_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("transfert d'équipier")
        verbose_name_plural = _("transferts d'équipiers")

    @property
    def etat(self):
        from django.utils import timezone

        if self.consomme_le:
            return "consomme"
        if self.revoque_le:
            return "revoque"
        if self.expire_le <= timezone.now():
            return "expire"
        return "actif"
