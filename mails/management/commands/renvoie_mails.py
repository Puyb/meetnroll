"""Renvoie les e-mails restes en attente (revue de code du 22/12/2026, point 13).

Un MailLog reste « en attente » quand son message n'a pas atteint le worker (Redis indisponible,
file expiree ou pleine) ou apres une erreur SMTP passagere ; « en cours » quand le worker s'est
arrete pendant l'envoi. Passe ``DELAI_RENVOI``, le message garde dans ``contenu`` est confie de
nouveau au worker. Un e-mail recu deux fois ne part qu'une fois (voir mails.envoi.expedier).
"""
import datetime

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from mails.envoi import publier
from mails.models import MailLog

# Superieur a la duree de vie d'un message dans la file (CHANNEL_LAYERS, expiry) : la copie
# d'origine a disparu quand le renvoi part.
DELAI_RENVOI = datetime.timedelta(minutes=20)
# Un envoi « en cours » depuis plus longtemps a ete interrompu (worker arrete).
DELAI_EN_COURS = datetime.timedelta(hours=1)


class Command(BaseCommand):
    help = "Confie de nouveau au worker les e-mails restes en attente."

    def handle(self, *args, **options):
        maintenant = timezone.now()
        interrompus = MailLog.objects.filter(
            statut=MailLog.Statut.EN_COURS, contenu__isnull=False,
            publie_le__lt=maintenant - DELAI_EN_COURS)
        nb_interrompus = interrompus.update(statut=MailLog.Statut.EN_ATTENTE)
        a_renvoyer = MailLog.objects.filter(
            Q(publie_le__lt=maintenant - DELAI_RENVOI)
            | Q(publie_le__isnull=True, cree_le__lt=maintenant - DELAI_RENVOI),
            statut=MailLog.Statut.EN_ATTENTE, contenu__isnull=False,
        ).values_list("contenu", flat=True)
        nombre = 0
        for contenu in a_renvoyer.iterator():
            publier(contenu)
            nombre += 1
        self.stdout.write(f"E-mails renvoyes : {nombre} (dont {nb_interrompus} interrompus)")
