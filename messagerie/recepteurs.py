"""Evenements de la double acceptation : e-mails immediats (fiche 3.3)."""
from django.dispatch import receiver

from . import signals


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
