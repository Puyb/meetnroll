"""Limites de debit par compte (fiche 4.1). Point d'accroche des services de messagerie (3.1) :
sans effet tant que la fiche 4.1 n'est pas livree."""


class LimiteAtteinte(Exception):
    def __init__(self, action, reessayer_apres=None):
        self.action, self.reessayer_apres = action, reessayer_apres
        super().__init__(action)


def verifier(user, action) -> None:
    """Leve LimiteAtteinte si ``user`` a depasse la limite de ``action``."""
    return None
