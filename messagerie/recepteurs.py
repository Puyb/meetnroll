"""Les messages en attente partent des que l'adresse est verifiee (fiches 3.1 et 2.9)."""
from allauth.account.signals import email_confirmed, user_logged_in
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from comptes.verification import email_verifie

# Attentes creees par la candidature pour une adresse deja inscrite (fiche 2.9) : leurs ids
# sont gardes en session et convertis seulement a la connexion par code de cette session.
CLE_SESSION = "mnr_candidatures_en_attente"


def _planifier(user, ids=None):
    from .services import convertir_messages_en_attente

    transaction.on_commit(lambda: convertir_messages_en_attente(user, ids))


@receiver(email_confirmed)
def _email_confirme(sender, request=None, email_address=None, **kwargs):
    user = getattr(email_address, "user", None)
    if user is not None:
        _planifier(user)


@receiver(user_logged_in)
def _connexion(sender, request=None, user=None, **kwargs):
    if user is None or not email_verifie(user):
        return
    ids = request.session.pop(CLE_SESSION, None) if request is not None else None
    if ids:
        _planifier(user, ids)
    _planifier(user)


# --- Evenements de la double acceptation : e-mails immediats (fiche 3.3) ---

from . import signals  # noqa: E402


@receiver(signals.acceptation_proposee)
def _acceptation_proposee(sender, conversation, role, **kwargs):
    from .notifications import acceptation_proposee

    acceptation_proposee(conversation, role)


@receiver(signals.conversation_conclue)
def _conversation_conclue(sender, conversation, **kwargs):
    from .notifications import conversation_conclue

    conversation_conclue(conversation)


@receiver(signals.conversation_refusee)
def _conversation_refusee(sender, conversation, par=None, **kwargs):
    from .notifications import conversation_refusee

    conversation_refusee(conversation, par)


@receiver(signals.acceptation_annulee)
def _acceptation_annulee(sender, conversation, role, motif, **kwargs):
    from .notifications import acceptation_annulee

    acceptation_annulee(conversation, role, motif)


@receiver(post_delete, sender="messagerie.MessageEnAttente")
def _supprimer_image_en_attente(sender, instance, **kwargs):
    """Toute suppression (conversion, purge, compte supprime) emporte le fichier de l'image."""
    if instance.image:
        nom, stockage = instance.image.name, instance.image.storage
        transaction.on_commit(lambda: stockage.delete(nom))
