"""Signaux de la messagerie (fiche 3.1), consommes par les notifications (3.3) et l'integration
enduroller (7.5)."""
from django.dispatch import Signal

message_cree = Signal()  # message
acceptation_proposee = Signal()  # conversation, role (celui qui a accepte)
acceptation_annulee = Signal()  # conversation, role (dont l'acceptation tombe), motif
conversation_conclue = Signal()  # conversation
conversation_refusee = Signal()  # conversation, par (user)
