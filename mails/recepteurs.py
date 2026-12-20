"""L'adresse fonctionne de nouveau des que l'utilisateur recoit un code (fiche 3.5)."""
from allauth.account.signals import email_confirmed, user_logged_in
from django.dispatch import receiver

from .models import AdresseSuspendue


@receiver(email_confirmed)
def _adresse_confirmee(sender, request=None, email_address=None, **kwargs):
    if email_address is not None:
        AdresseSuspendue.lever(email_address.email)


@receiver(user_logged_in)
def _connexion(sender, request=None, user=None, **kwargs):
    # Connexion par code : le code a ete recu, donc l'adresse fonctionne.
    if user is not None:
        AdresseSuspendue.lever(user.email)
        from comptes.activite import noter

        noter(user)  # derniere activite (fiche 4.5)
