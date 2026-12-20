"""Limites de debit par compte (fiche 4.1, §9.1), en fenetre glissante de 24 h calculee en base.
Les superutilisateurs sont exemptes ; les messages d'une conversation existante ne sont jamais
limites."""
import datetime

from django.conf import settings
from django.utils import timezone

FENETRE = datetime.timedelta(hours=24)


class LimiteAtteinte(Exception):
    def __init__(self, action, reessayer_apres=None, limite=None):
        self.action, self.reessayer_apres, self.limite = action, reessayer_apres, limite
        super().__init__(action)


def _limites():
    return settings.MEETNROLL_LIMITES


def _dates_annonces(user, depuis):
    from annonces.models import AnnonceEquipe, AnnonceEquipier

    dates = list(AnnonceEquipier.objects.filter(profil__user=user, cree_le__gte=depuis)
                 .values_list("cree_le", flat=True))
    dates += list(AnnonceEquipe.objects.filter(profil__responsable=user, cree_le__gte=depuis)
                  .values_list("cree_le", flat=True))
    return dates


def _dates_conversations(user, depuis):
    from messagerie.models import Conversation, MessageEnAttente

    dates = list(Conversation.objects.filter(initiateur=user, creee_le__gte=depuis)
                 .values_list("creee_le", flat=True))
    dates += list(MessageEnAttente.objects.filter(expediteur=user, cree_le__gte=depuis)
                  .values_list("cree_le", flat=True))
    return dates


def limite(user, action) -> int:
    regle = _limites()[action]
    if action == "nouvelle_conversation":
        recent = timezone.now() - user.date_joined < datetime.timedelta(
            hours=regle["compte_recent_heures"])
        if recent:
            return regle["par_jour_compte_recent"]
    return regle["par_jour"]


def verifier(user, action) -> None:
    """Leve LimiteAtteinte si ``user`` a atteint la limite de ``action`` sur 24 h glissantes."""
    if user is None or getattr(user, "is_superuser", False) or action not in _limites():
        return
    maintenant = timezone.now()
    depuis = maintenant - FENETRE
    dates = (_dates_annonces if action == "annonce" else _dates_conversations)(user, depuis)
    maximum = limite(user, action)
    if len(dates) >= maximum:
        raise LimiteAtteinte(action, reessayer_apres=min(dates) + FENETRE, limite=maximum)
