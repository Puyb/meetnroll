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
