from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class MailLog(models.Model):
    """Journal des e-mails sortants. Le corps n'est jamais stocke (spec §4.9) :
    le contenu des messages entre membres n'existe que dans messagerie.Message."""

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", _("En attente")
        ENVOYE = "envoye", _("Envoyé")
        ERREUR = "erreur", _("Erreur")
        BOUNCE = "bounce", _("Bounce")

    destinataire = models.EmailField(_("destinataire"))
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="mails", verbose_name=_("utilisateur"),
    )
    type = models.CharField(_("type"), max_length=50)
    sujet = models.CharField(_("sujet"), max_length=255)
    message_id = models.CharField(_("Message-ID"), max_length=255, unique=True)
    statut = models.CharField(
        _("statut"), max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE
    )
    erreur = models.TextField(_("erreur"), blank=True)
    cree_le = models.DateTimeField(_("créé le"), auto_now_add=True)
    envoye_le = models.DateTimeField(_("envoyé le"), null=True, blank=True)
    bounce_le = models.DateTimeField(_("bounce le"), null=True, blank=True)

    class Meta:
        verbose_name = _("e-mail envoyé")
        verbose_name_plural = _("e-mails envoyés")
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["destinataire", "statut"])]

    def __str__(self):
        return f"{self.type} → {self.destinataire}"
