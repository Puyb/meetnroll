import logging

from channels.consumer import SyncConsumer

from .envoi import expedier

logger = logging.getLogger(__name__)


class MailConsumer(SyncConsumer):
    """Consommateur du canal ``mail``, execute par le service ``worker`` (runworker mail)."""

    def send_mail(self, message):
        try:
            expedier(message)
        except Exception:  # filet de securite : expedier ne doit deja jamais lever
            logger.exception("Erreur inattendue dans MailConsumer")
