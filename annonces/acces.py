"""Droit de lire une annonce (fiche 2.3 bis). Refus : l'API repond 404, jamais 403."""


def est_auteur(user, annonce) -> bool:
    return getattr(user, "is_authenticated", False) and annonce.auteur.pk == user.pk


def _conversation_existe(user, annonce) -> bool:
    """Une conversation relie un profil de ``user`` et le profil de l'annonce sur cette course
    (fiche 3.1), quel que soit son statut."""
    from messagerie.models import Conversation

    return Conversation.objects.entre(user, annonce).exists()


def peut_voir_annonce(user, annonce) -> bool:
    if est_auteur(user, annonce):
        return True
    if type(annonce).objects.listables().filter(pk=annonce.pk).exists():
        return True
    return getattr(user, "is_authenticated", False) and _conversation_existe(user, annonce)
