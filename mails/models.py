from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class MailLog(models.Model):
    """Journal des e-mails sortants. Le corps n'est garde (``contenu``) que le temps de l'envoi,
    pour pouvoir le renvoyer, puis efface (spec §4.9) : le contenu des messages entre membres
    n'existe durablement que dans messagerie.Message."""

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", _("En attente")
        EN_COURS = "en_cours", _("En cours d'envoi")
        ENVOYE = "envoye", _("Envoyé")
        ERREUR = "erreur", _("Erreur")
        BOUNCE = "bounce", _("Bounce")
        SUPPRIME = "supprime", _("Non envoyé (adresse suspendue)")

    class TypeBounce(models.TextChoices):
        DEFINITIF = "definitif", _("Définitif")
        TEMPORAIRE = "temporaire", _("Temporaire")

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
    # Message a envoyer (format du canal ``mail``), efface des que l'envoi aboutit ou echoue
    # definitivement : il permet de renvoyer un e-mail perdu (renvoie_mails).
    contenu = models.JSONField(null=True, blank=True, editable=False)
    tentatives = models.PositiveSmallIntegerField(_("tentatives"), default=0)
    publie_le = models.DateTimeField(_("confié au worker le"), null=True, blank=True)
    cree_le = models.DateTimeField(_("créé le"), auto_now_add=True)
    envoye_le = models.DateTimeField(_("envoyé le"), null=True, blank=True)
    bounce_le = models.DateTimeField(_("bounce le"), null=True, blank=True)
    bounce_type = models.CharField(_("type de bounce"), max_length=10,
                                   choices=TypeBounce.choices, blank=True)
    bounce_diagnostic = models.CharField(_("diagnostic"), max_length=500, blank=True)

    class Meta:
        verbose_name = _("e-mail envoyé")
        verbose_name_plural = _("e-mails envoyés")
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["destinataire", "statut"])]

    def __str__(self):
        return f"{self.type} → {self.destinataire}"


class AdresseSuspendue(models.Model):
    """Adresse vers laquelle plus rien ne part, sauf l'authentification (fiche 3.5)."""

    class Raison(models.TextChoices):
        BOUNCE_DEFINITIF = "bounce_definitif", _("Bounce définitif")
        BOUNCES_TEMPORAIRES = "bounces_temporaires_repetes", _("Bounces temporaires répétés")

    email = models.CharField(_("adresse (normalisée)"), max_length=320, unique=True)
    raison = models.CharField(_("raison"), max_length=30, choices=Raison.choices)
    depuis = models.DateTimeField(_("depuis"), auto_now_add=True)
    nb_bounces = models.PositiveIntegerField(default=0)
    dernier_diagnostic = models.CharField(max_length=500, blank=True)

    class Meta:
        verbose_name = _("adresse suspendue")
        verbose_name_plural = _("adresses suspendues")

    def __str__(self):
        return self.email

    @classmethod
    def est_suspendue(cls, adresse) -> bool:
        from comptes.emails import normaliser_email

        return cls.objects.filter(email=normaliser_email(adresse)).exists()

    @classmethod
    def lever(cls, adresse):
        from comptes.emails import normaliser_email

        cls.objects.filter(email=normaliser_email(adresse)).delete()
