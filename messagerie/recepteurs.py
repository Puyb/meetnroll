"""Les messages en attente partent des que l'adresse est verifiee (fiches 3.1 et 2.9)."""
from allauth.account.signals import email_confirmed, user_logged_in
from django.db import transaction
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
