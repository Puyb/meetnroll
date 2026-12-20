"""Purge quotidienne des donnees (fiche 4.5, §9.3), selon MEETNROLL_RETENTION."""
import datetime

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

import mails


class Command(BaseCommand):
    help = "Purge les annonces, conversations, comptes inactifs et journaux trop anciens."

    def add_arguments(self, parser):
        parser.add_argument("--simulation", action="store_true",
                            help="Affiche ce qui serait supprime, sans rien supprimer")
        parser.add_argument("--verbeux", action="store_true")

    def handle(self, *args, simulation=False, verbeux=False, **options):
        self.simulation, self.verbeux = simulation, verbeux
        r = settings.MEETNROLL_RETENTION
        self._courses_passees(r["annonces_conversations_apres_course"])
        self._inactifs(r["compte_inactif"], r["delai_apres_avertissement"])
        self._journaux(r["journaux_mails"], r["mails_entrants"])
        self._integration(r["transferts_apres_expiration"], r["journal_integration"])

    def _rapport(self, texte):
        self.stdout.write(("[simulation] " if self.simulation else "") + texte)

    def _courses_passees(self, jours):
        """Annonces, conversations, attentes et suspensions ; la course reste (dupliquee_de)."""
        from annonces.models import AnnonceEquipe, AnnonceEquipier
        from messagerie.models import Conversation, MessageEnAttente
        from moderation.models import Suspension

        limite = timezone.localdate() - datetime.timedelta(days=jours)
        objets = {
            "annonces d'equipiers": AnnonceEquipier.objects.filter(course__date_course__lt=limite),
            "annonces d'equipes": AnnonceEquipe.objects.filter(course__date_course__lt=limite),
            "conversations": Conversation.objects.filter(course__date_course__lt=limite),
            "messages en attente": MessageEnAttente.objects.filter(
                course__date_course__lt=limite),
            "suspensions": Suspension.objects.filter(course__date_course__lt=limite),
        }
        for nom, qs in objets.items():
            self._rapport(f"{nom} de courses passees : {qs.count()}")
            if not self.simulation:
                qs.delete()

    def _inactifs(self, jours, delai):
        from comptes.donnees import courses_bloquantes, supprimer_compte

        User = get_user_model()
        maintenant = timezone.now()
        limite = maintenant - datetime.timedelta(days=jours)
        inactifs = User.objects.filter(is_superuser=False, is_staff=False).filter(
            Q(derniere_activite_le__lt=limite)
            | Q(derniere_activite_le__isnull=True, date_joined__lt=limite))
        a_avertir = inactifs.filter(avertissement_inactivite_le__isnull=True)
        self._rapport(f"comptes inactifs a avertir : {a_avertir.count()}")
        if not self.simulation:
            for user in a_avertir:
                mails.envoyer(destinataire=user.email, sujet="Meet and Roll",
                              gabarit="compte/avertissement_inactivite",
                              contexte={"date_suppression": maintenant + datetime.timedelta(
                                  days=delai)},
                              type="avertissement_inactivite", langue=user.langue,
                              utilisateur=user)
                User.objects.filter(pk=user.pk).update(avertissement_inactivite_le=maintenant)
        a_supprimer = inactifs.filter(
            avertissement_inactivite_le__lt=maintenant - datetime.timedelta(days=delai))
        supprimes = signales = 0
        for user in a_supprimer:
            if courses_bloquantes(user):
                signales += 1  # jamais supprime automatiquement : a reaffecter par l'admin
                continue
            supprimes += 1
            if not self.simulation:
                supprimer_compte(user, motif="inactivite")
        self._rapport(f"comptes inactifs supprimes : {supprimes} ; "
                      f"proprietaires d'une course a reaffecter : {signales}")

    def _journaux(self, jours_mails, jours_entrants):
        from mails.models import MailLog
        from messagerie.models import MailEntrant

        maintenant = timezone.now()
        logs = MailLog.objects.filter(cree_le__lt=maintenant - datetime.timedelta(
            days=jours_mails))
        entrants = MailEntrant.objects.filter(recu_le__lt=maintenant - datetime.timedelta(
            days=jours_entrants))
        self._rapport(f"journaux d'e-mails : {logs.count()} ; e-mails recus : {entrants.count()}")
        if not self.simulation:
            logs.delete()
            entrants.delete()
        self._dossiers_imap(jours_entrants)

    def _integration(self, jours_transferts, jours_journal):
        """Transferts vers enduroller (nom, prenom) et journal des appels (fiches 7.1, 7.5)."""
        from integration.models import AppelIntegration, TransfertEquipier

        maintenant = timezone.now()
        transferts = TransfertEquipier.objects.filter(
            expire_le__lt=maintenant - datetime.timedelta(days=jours_transferts))
        appels = AppelIntegration.objects.filter(
            cree_le__lt=maintenant - datetime.timedelta(days=jours_journal))
        self._rapport(f"transferts vers enduroller : {transferts.count()} ; "
                      f"appels d'integration : {appels.count()}")
        if not self.simulation:
            transferts.delete()
            appels.delete()

    def _dossiers_imap(self, jours):
        """Dossiers traites et rejetes de la boite de reception (fiche 3.4)."""
        if not settings.MAIL_IN_HOST:
            return
        from imapclient import IMAPClient

        avant = timezone.localdate() - datetime.timedelta(days=jours)
        with IMAPClient(settings.MAIL_IN_HOST, port=settings.MAIL_IN_PORT, ssl=True,
                        timeout=60) as client:
            client.login(settings.MAIL_IN_USER, settings.MAIL_IN_PASSWORD)
            for dossier in (settings.MAIL_IN_DOSSIER_TRAITES, settings.MAIL_IN_DOSSIER_REJETES):
                if not client.folder_exists(dossier):
                    continue
                client.select_folder(dossier)
                uids = client.search(["BEFORE", avant])
                self._rapport(f"dossier IMAP {dossier} : {len(uids)} message(s)")
                if uids and not self.simulation:
                    client.delete_messages(uids)
                    client.expunge()
