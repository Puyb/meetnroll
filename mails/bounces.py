"""Bounces (fiche 3.5) : rapport rattache a son MailLog par l'adresse d'enveloppe VERP
``bounce+<maillog_id>@REPLY_DOMAIN`` ; adresses suspendues apres echecs durables."""
import datetime
import re

from django.utils import timezone

from comptes.emails import normaliser_email

from .models import AdresseSuspendue, MailLog

SEUIL_TEMPORAIRES = 3
FENETRE_TEMPORAIRES = datetime.timedelta(days=7)


def analyser(message):
    """-> (type « definitif » ou « temporaire », diagnostic). RFC 3464 si possible ; sinon
    (rapport non normalise) temporaire, par prudence."""
    if message.get_content_type() == "multipart/report":
        for partie in message.walk():
            if partie.get_content_type() != "message/delivery-status":
                continue
            champs = {}
            for bloc in partie.get_payload():
                for nom, valeur in bloc.items():
                    champs.setdefault(nom.lower(), str(valeur))
            action = champs.get("action", "").strip().lower()
            statut = champs.get("status", "").strip()
            diagnostic = (champs.get("diagnostic-code") or statut)[:500]
            if action == "failed" and statut.startswith("5"):
                return MailLog.TypeBounce.DEFINITIF, diagnostic
            return MailLog.TypeBounce.TEMPORAIRE, diagnostic
    sujet = str(message.get("Subject", ""))
    return MailLog.TypeBounce.TEMPORAIRE, sujet[:500]


def _mettre_a_jour_suspension(maillog, type_, diagnostic):
    email = normaliser_email(maillog.destinataire)
    if type_ == MailLog.TypeBounce.DEFINITIF:
        raison = AdresseSuspendue.Raison.BOUNCE_DEFINITIF
    else:
        depuis = timezone.now() - FENETRE_TEMPORAIRES
        recents = [m for m in MailLog.objects.filter(
            bounce_type=MailLog.TypeBounce.TEMPORAIRE, bounce_le__gte=depuis)
            if normaliser_email(m.destinataire) == email]
        if len(recents) < SEUIL_TEMPORAIRES:
            return
        raison = AdresseSuspendue.Raison.BOUNCES_TEMPORAIRES
    suspension, _cree = AdresseSuspendue.objects.get_or_create(
        email=email, defaults={"raison": raison})
    suspension.nb_bounces += 1
    suspension.dernier_diagnostic = diagnostic
    suspension.save(update_fields=["nb_bounces", "dernier_diagnostic"])


def traiter_bounce(message, jeton):
    """Appele par la reception (3.4). -> (statut, raison) pour MailEntrant."""
    if not re.fullmatch(r"\d+", jeton or ""):
        return "ignore", "bounce_inconnu"
    maillog = MailLog.objects.filter(pk=int(jeton)).first()
    if maillog is None:
        return "ignore", "bounce_inconnu"
    type_, diagnostic = analyser(message)
    maillog.statut = MailLog.Statut.BOUNCE
    maillog.bounce_le = timezone.now()
    maillog.bounce_type = type_
    maillog.bounce_diagnostic = diagnostic
    maillog.save(update_fields=["statut", "bounce_le", "bounce_type", "bounce_diagnostic"])
    _mettre_a_jour_suspension(maillog, type_, diagnostic)
    return "accepte", "bounce"
