"""Une course creee depuis enduroller revient au compte cree avec l'adresse invitee (7.2)."""
from allauth.account.signals import email_confirmed
from django.dispatch import receiver


@receiver(email_confirmed)
def _attribuer(sender, request=None, email_address=None, **kwargs):
    user = getattr(email_address, "user", None)
    if user is not None:
        from .courses import attribuer_invitations

        attribuer_invitations(user)
