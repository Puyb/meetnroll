"""Messagerie relayee : conversations entre un profil d'equipe et un profil d'equipier pour une
course, avec double acceptation (fiche 3.1). Le corps des messages n'est jamais montre dans
l'admin Django."""
import os
import secrets
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Sens(models.TextChoices):
    EQUIPE_VERS_EQUIPIER = "equipe_vers_equipier", _("Proposition d'une équipe")
    EQUIPIER_VERS_EQUIPE = "equipier_vers_equipe", _("Candidature d'un équipier")


class Role(models.TextChoices):
    EQUIPE = "equipe", _("Équipe")
    EQUIPIER = "equipier", _("Équipier")


class StatutConversation(models.TextChoices):
    OUVERTE = "ouverte", _("Ouverte")
    CONCLUE = "conclue", _("Conclue")
    REFUSEE = "refusee", _("Refusée")


class Source(models.TextChoices):
    WEB = "web", _("Site")
    EMAIL = "email", _("E-mail")
    AUTO = "auto", _("Message automatique")  # transfert vers enduroller (fiche 7.5)


def nouveau_jeton():
    return secrets.token_hex(16)  # 128 bits (§4.7)


class ConversationQuerySet(models.QuerySet):
    def de(self, user):
        return self.filter(participants__user=user)

    def entre(self, user, annonce):
        """Conversations entre un profil de ``user`` et le profil d'une annonce, sur sa course
        (droit de lire une annonce privee, fiche 2.3 bis)."""
        from annonces.models import AnnonceEquipier

        if isinstance(annonce, AnnonceEquipier):
            filtre = Q(profil_equipier_id=annonce.profil_id, profil_equipe__responsable=user)
        else:
            filtre = Q(profil_equipe_id=annonce.profil_id, profil_equipier__user=user)
        return self.filter(filtre, course_id=annonce.course_id)


class Conversation(models.Model):
    course = models.ForeignKey("courses.Course", on_delete=models.CASCADE,
                               related_name="conversations")
    profil_equipe = models.ForeignKey("annonces.ProfilEquipe", on_delete=models.SET_NULL,
                                      null=True, related_name="conversations")
    profil_equipier = models.ForeignKey("annonces.ProfilEquipier", on_delete=models.SET_NULL,
                                        null=True, related_name="conversations")
    annonce_equipe = models.ForeignKey("annonces.AnnonceEquipe", on_delete=models.SET_NULL,
                                       null=True, blank=True, related_name="conversations")
    annonce_equipier = models.ForeignKey("annonces.AnnonceEquipier", on_delete=models.SET_NULL,
                                         null=True, blank=True, related_name="conversations")
    initiateur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                   null=True, related_name="conversations_initiees")
    sens_initial = models.CharField(max_length=20, choices=Sens.choices)
    creee_le = models.DateTimeField(auto_now_add=True)
    dernier_message_le = models.DateTimeField(default=timezone.now, db_index=True)
    statut = models.CharField(max_length=10, choices=StatutConversation.choices,
                              default=StatutConversation.OUVERTE, db_index=True)
    acceptee_equipe_le = models.DateTimeField(null=True, blank=True)
    acceptee_equipier_le = models.DateTimeField(null=True, blank=True)
    conclue_le = models.DateTimeField(null=True, blank=True)
    refusee_le = models.DateTimeField(null=True, blank=True)
    refusee_par = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name="+")

    objects = ConversationQuerySet.as_manager()

    class Meta:
        verbose_name = _("conversation")
        verbose_name_plural = _("conversations")
        ordering = ["-dernier_message_le"]
        constraints = [
            models.UniqueConstraint(
                fields=["course", "profil_equipe", "profil_equipier"],
                condition=Q(profil_equipe__isnull=False, profil_equipier__isnull=False),
                name="conversation_unique_par_paire_et_course",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(statut=StatutConversation.CONCLUE)
                    | Q(conclue_le__isnull=False, acceptee_equipe_le__isnull=False,
                        acceptee_equipier_le__isnull=False)
                ) & (
                    Q(statut=StatutConversation.CONCLUE) | Q(conclue_le__isnull=True)
                ),
                name="conversation_conclue_coherente",
            ),
            models.CheckConstraint(
                condition=(Q(statut=StatutConversation.REFUSEE) & Q(refusee_le__isnull=False))
                | (~Q(statut=StatutConversation.REFUSEE) & Q(refusee_le__isnull=True)),
                name="conversation_refusee_coherente",
            ),
        ]

    def __str__(self):
        return f"{self.profil_equipe} ↔ {self.profil_equipier} ({self.course})"

    def clean(self):
        super().clean()
        for annonce in (self.annonce_equipe, self.annonce_equipier):
            if annonce is not None and annonce.course_id != self.course_id:
                raise ValidationError(_("L'annonce doit être celle de la course."))

    def participant(self, user):
        return self.participants.filter(user=user).first()

    def autre_participant(self, user):
        return self.participants.exclude(user=user).first()


class ParticipantConversation(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE,
                                     related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="participations")
    role = models.CharField(max_length=10, choices=Role.choices)
    jeton_reponse = models.CharField(max_length=32, unique=True, default=nouveau_jeton)
    jeton_revoque_le = models.DateTimeField(null=True, blank=True)
    lu_jusqua = models.DateTimeField(null=True, blank=True)
    archivee = models.BooleanField(default=False)
    notifie_jusqua = models.DateTimeField(null=True, blank=True)
    derniere_notification_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("participant")
        constraints = [
            models.UniqueConstraint(fields=["conversation", "role"],
                                    name="participant_unique_par_role"),
        ]

    def __str__(self):
        return f"{self.user} ({self.role})"

    def revoquer_jeton(self):
        """Invalide l'adresse de reponse actuelle (bannissement, fuite) et en cree une autre."""
        self.jeton_revoque_le = timezone.now()
        self.jeton_reponse = nouveau_jeton()
        self.save(update_fields=["jeton_revoque_le", "jeton_reponse"])

    @property
    def adresse_reponse(self):
        return f"r+{self.jeton_reponse}@{settings.REPLY_DOMAIN}"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE,
                                     related_name="messages")
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                               related_name="messages")
    role_auteur = models.CharField(max_length=10, choices=Role.choices)
    corps = models.TextField()
    source = models.CharField(max_length=5, choices=Source.choices, default=Source.WEB)
    piece_jointe_ignoree = models.BooleanField(default=False)
    message_id_entrant = models.CharField(max_length=998, null=True, blank=True, unique=True)
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("message")
        ordering = ["cree_le", "pk"]


def chemin_image_en_attente(instance, nom_fichier):
    extension = os.path.splitext(nom_fichier)[1].lower()[:5]
    return f"candidatures/{uuid.uuid4().hex}{extension}"


class MessageEnAttente(models.Model):
    """Premier message en attente de la verification de l'adresse (fiche 2.9).

    Deux cas :
    - compte cree par la candidature (adresse jamais verifiee) : profils deja crees, ``donnees``
      vide ; converti a la verification ;
    - adresse deja inscrite : rien n'est cree, le formulaire est garde dans ``donnees`` ; converti
      seulement a la connexion par code ouverte dans la meme session (jamais a une connexion
      ulterieure : sinon un tiers ferait partir un message au nom du titulaire).
    """

    expediteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name="messages_en_attente")
    course = models.ForeignKey("courses.Course", on_delete=models.CASCADE, related_name="+")
    profil_equipe = models.ForeignKey("annonces.ProfilEquipe", on_delete=models.CASCADE,
                                      null=True, related_name="+")
    profil_equipier = models.ForeignKey("annonces.ProfilEquipier", on_delete=models.CASCADE,
                                        null=True, related_name="+")
    sens = models.CharField(max_length=20, choices=Sens.choices)
    corps = models.TextField()
    donnees = models.JSONField(null=True, blank=True)
    # Adresse deja inscrite : photo ou logo du profil a creer, gardee jusqu'au code (fiche 2.9).
    # Le fichier est supprime avec l'attente (recepteurs._supprimer_image_en_attente).
    image = models.FileField(_("image"), upload_to=chemin_image_en_attente, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("message en attente")
        verbose_name_plural = _("messages en attente")


class Blocage(models.Model):
    """Porte sur le compte : bloquer un responsable bloque tous ses profils (§9.1)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="blocages")
    bloque = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name="bloque_par")
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("blocage")
        constraints = [
            models.UniqueConstraint(fields=["user", "bloque"], name="blocage_unique"),
            models.CheckConstraint(condition=~Q(user=models.F("bloque")),
                                   name="blocage_pas_soi_meme"),
        ]

    @classmethod
    def entre(cls, a, b) -> bool:
        return cls.objects.filter(Q(user=a, bloque=b) | Q(user=b, bloque=a)).exists()


class MailEntrant(models.Model):
    """Journal des e-mails recus (reponses r+… et bounces bounce+…), sans leur corps (3.4)."""

    class Statut(models.TextChoices):
        ACCEPTE = "accepte", _("Accepté")
        IGNORE = "ignore", _("Ignoré")
        REJETE = "rejete", _("Rejeté")
        ERREUR = "erreur", _("Erreur")

    recu_le = models.DateTimeField(auto_now_add=True, db_index=True)
    message_id = models.CharField(max_length=998, blank=True, db_index=True)
    destinataire = models.CharField(max_length=320, blank=True)
    statut = models.CharField(max_length=10, choices=Statut.choices)
    raison = models.CharField(max_length=40, blank=True)
    participant = models.ForeignKey(ParticipantConversation, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name="mails_entrants")
    message_cree = models.ForeignKey(Message, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+")
    explication_envoyee = models.BooleanField(default=False)
    details = models.TextField(blank=True)

    class Meta:
        verbose_name = _("e-mail reçu")
        verbose_name_plural = _("e-mails reçus")
        ordering = ["-recu_le"]
