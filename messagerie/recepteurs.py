"""Les messages en attente partent des que l'adresse est verifiee (fiches 3.1 et 2.9)."""
from allauth.account.signals import email_confirmed, user_logged_in
from django.db import transaction
from django.dispatch import receiver

from comptes.verification import email_verifie


def _convertir(user):
    from .models import MessageEnAttente
    from .services import convertir_messages_en_attente

    if user is not None and email_verifie(user) and \
            MessageEnAttente.objects.filter(expediteur=user).exists():
        # Apres le commit de la verification : un echec ne doit jamais la faire annuler.
        transaction.on_commit(lambda: convertir_messages_en_attente(user))


@receiver(email_confirmed)
def _email_confirme(sender, request=None, email_address=None, **kwargs):
    _convertir(getattr(email_address, "user", None))


@receiver(user_logged_in)
def _connexion(sender, request=None, user=None, **kwargs):
    # La connexion par code vaut verification de l'adresse.
    _convertir(user)
