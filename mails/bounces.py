"""Bounces (fiche 3.5). Jusqu'a la livraison de 3.5, les bounces sont seulement journalises."""


def traiter_bounce(message, jeton):
    """-> (statut, raison) pour MailEntrant."""
    return "ignore", "bounce_non_traite"
