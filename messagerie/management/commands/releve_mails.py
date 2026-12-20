"""Releve IMAP de la boite des reponses et des bounces (fiche 3.4, deploy/mail.md)."""
import logging
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from messagerie.reception import traiter

logger = logging.getLogger(__name__)
IDLE_SECONDES = 25 * 60  # sous la limite de 29 minutes de la RFC 2177


class Command(BaseCommand):
    help = "Releve les reponses par e-mail (IMAP), ou traite un fichier .eml (--fichier)."

    def add_arguments(self, parser):
        parser.add_argument("--une-fois", action="store_true", help="Une seule passe")
        parser.add_argument("--dossier", help="Dossier a traiter (par defaut MAIL_IN_DOSSIER)")
        parser.add_argument("--fichier", help="Traiter un fichier .eml local, sans IMAP")

    def handle(self, *args, une_fois=False, dossier=None, fichier=None, **options):
        if fichier:
            with open(fichier, "rb") as f:
                resultat = traiter(f.read())
            self.stdout.write(f"{resultat.statut} {resultat.raison}".strip())
            return
        if not settings.MAIL_IN_HOST:
            raise CommandError("MAIL_IN_HOST n'est pas configure (voir deploy/mail.md).")
        dossier = dossier or settings.MAIL_IN_DOSSIER
        attente = 5
        while True:
            try:
                self._session(dossier, une_fois)
                if une_fois:
                    return
                attente = 5
            except (OSError, EOFError) as erreur:
                if une_fois:
                    raise
                logger.warning("Releve IMAP interrompue (%s), nouvel essai dans %ss", erreur,
                               attente)
                time.sleep(attente)
                attente = min(attente * 2, 300)

    def _connexion(self):
        from imapclient import IMAPClient

        client = IMAPClient(settings.MAIL_IN_HOST, port=settings.MAIL_IN_PORT, ssl=True,
                            timeout=60)
        client.login(settings.MAIL_IN_USER, settings.MAIL_IN_PASSWORD)
        for nom in (settings.MAIL_IN_DOSSIER_TRAITES, settings.MAIL_IN_DOSSIER_REJETES):
            if not client.folder_exists(nom):
                client.create_folder(nom)
        return client

    def _deplacer(self, client, uid, vers):
        if client.has_capability("MOVE"):
            client.move([uid], vers)
        else:
            client.copy([uid], vers)
            client.delete_messages([uid])
            client.expunge()

    def _passe(self, client, dossier):
        client.select_folder(dossier)
        # Tous les messages, pas seulement UNSEEN : reprise apres un plantage.
        for uid in client.search("ALL"):
            donnees = client.fetch([uid], ["RFC822"]).get(uid, {})
            octets = donnees.get(b"RFC822")
            if octets is None:
                continue
            resultat = traiter(octets)
            rejete = resultat.statut in ("rejete", "erreur")
            self._deplacer(client, uid, settings.MAIL_IN_DOSSIER_REJETES if rejete
                           else settings.MAIL_IN_DOSSIER_TRAITES)

    def _session(self, dossier, une_fois):
        client = self._connexion()
        try:
            while True:
                self._passe(client, dossier)
                if une_fois:
                    return
                if client.has_capability("IDLE"):
                    client.idle()
                    client.idle_check(timeout=IDLE_SECONDES)
                    client.idle_done()
                else:
                    time.sleep(settings.MAIL_IN_INTERVALLE)
        finally:
            try:
                client.logout()
            except Exception:  # deconnexion de courtoisie
                pass
