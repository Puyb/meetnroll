"""Envoi des e-mails. Point d'entree unique : ``mails.envoyer(...)``."""


def envoyer(**kwargs):
    from .envoi import envoyer as _envoyer

    return _envoyer(**kwargs)
