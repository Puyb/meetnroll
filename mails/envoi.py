"""Envoi asynchrone des e-mails (fiche 0.5).

``envoyer`` rend les gabarits, journalise l'envoi dans MailLog (avec le message, garde jusqu'a
l'envoi), puis confie le message au worker Channels ``mail`` apres le commit de la transaction.
``expedier`` fait l'envoi SMTP proprement dit ; il est appele par le consommateur, ou directement
si MAILS_SYNCHRONES.

Rien ne se perd (revue de code du 22/12/2026, point 13) : un message perdu par la file (Redis
en panne, file expiree ou pleine, worker arrete pendant l'envoi) ou une erreur SMTP passagere
laisse le MailLog en attente, et ``renvoie_mails`` (cron) le confie de nouveau au worker.
"""
import logging
import smtplib
import socket
import uuid
from email.utils import formataddr

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import F
from django.template import TemplateDoesNotExist
from django.template.loader import render_to_string
from django.utils import timezone, translation

from .models import MailLog

logger = logging.getLogger(__name__)

CANAL = "mail"
# Nombre d'envois tentes avant d'abandonner sur une erreur passagere.
TENTATIVES_MAX = 5


# E-mails demandes par l'utilisateur pour prouver son adresse : partent meme si elle est
# suspendue (c'est la seule facon d'en sortir).
TYPES_AUTHENTIFICATION = {"compte", "reactivation_adresse", "bannissement"}


def adresse_bounce(maillog_id) -> str:
    return f"bounce+{maillog_id}@{settings.REPLY_DOMAIN}"


def nouveau_message_id():
    return f"{uuid.uuid4().hex}@{settings.SITE_DOMAIN}"


def _rendre(gabarit, contexte, langue):
    with translation.override(langue):
        texte = render_to_string(f"mails/{gabarit}.txt", contexte)
        try:
            html = render_to_string(f"mails/{gabarit}.html", contexte)
        except TemplateDoesNotExist:
            html = None
        try:
            sujet = render_to_string(f"mails/{gabarit}.subject.txt", contexte)
        except TemplateDoesNotExist:
            sujet = None
    return texte, html, sujet


def envoyer(*, destinataire: str, sujet: str, gabarit: str, contexte: dict, type: str,
            langue: str = "fr", utilisateur=None, nom_expediteur: str = "Meet and Roll",
            reply_to: list[str] | None = None, entetes: dict | None = None,
            message_id: str | None = None, enveloppe: str | None = None,
            automatique: bool = True) -> MailLog:
    """Prepare un e-mail et le confie au worker ``mail`` apres le commit.

    ``automatique`` ajoute ``Auto-Submitted: auto-generated`` (evite les reponses
    automatiques et aide l'anti-boucle cote destinataire).
    """
    contexte = {"SITE_URL": settings.SITE_URL, "SITE_DOMAIN": settings.SITE_DOMAIN, **contexte}
    texte, html, sujet_gabarit = _rendre(gabarit, contexte, langue)
    if sujet_gabarit:
        sujet = sujet_gabarit
    sujet = " ".join(str(sujet).split())  # jamais de retour a la ligne dans un sujet

    from .models import AdresseSuspendue

    suspendue = type not in TYPES_AUTHENTIFICATION and (
        AdresseSuspendue.est_suspendue(destinataire)
        # Compte banni (fiche 4.3) : plus aucun e-mail, sauf celui qui l'en informe.
        or (utilisateur is not None and getattr(utilisateur, "banni_le", None) is not None))
    maillog = MailLog.objects.create(
        destinataire=destinataire,
        utilisateur=utilisateur,
        type=type,
        sujet=sujet[:255],
        message_id=message_id or nouveau_message_id(),
        statut=MailLog.Statut.SUPPRIME if suspendue else MailLog.Statut.EN_ATTENTE,
    )
    if suspendue:
        return maillog  # adresse en echec durable (fiche 3.5) : rien ne part
    entetes = dict(entetes or {})
    if automatique:
        entetes.setdefault("Auto-Submitted", "auto-generated")
    message = {
        "type": "send.mail",
        "maillog_id": maillog.pk,
        "destinataire": destinataire,
        "sujet": sujet,
        "texte": texte,
        "html": html,
        "nom_expediteur": nom_expediteur,
        "reply_to": list(reply_to or []),
        "entetes": entetes,
        "message_id": maillog.message_id,
        # VERP (fiche 3.5) : un bounce revient a bounce+<id du MailLog>, ce qui le rattache.
        "enveloppe": enveloppe or adresse_bounce(maillog.pk),
    }
    MailLog.objects.filter(pk=maillog.pk).update(contenu=message)
    transaction.on_commit(lambda: publier(message))
    return maillog


def publier(message):
    """Confie le message au worker. Ne leve jamais : si Redis est indisponible, l'action de
    l'utilisateur a deja abouti, et le MailLog reste en attente pour ``renvoie_mails``."""
    MailLog.objects.filter(pk=message.get("maillog_id")).update(publie_le=timezone.now())
    if getattr(settings, "MAILS_SYNCHRONES", False):
        expedier(message)
        return
    try:
        async_to_sync(get_channel_layer().send)(CANAL, message)
    except Exception:
        logger.exception("File des e-mails indisponible (MailLog %s), renvoi par renvoie_mails",
                         message.get("maillog_id"))


def construire(message) -> EmailMultiAlternatives:
    expediteur = formataddr((message["nom_expediteur"], settings.DEFAULT_FROM_EMAIL))
    entetes = {
        **message.get("entetes", {}),
        "From": expediteur,
        "Message-ID": f"<{message['message_id']}>",
    }
    mail = EmailMultiAlternatives(
        subject=message["sujet"],
        body=message["texte"],
        # Avec Django, from_email sert d'adresse d'enveloppe (VERP en 3.5) ;
        # l'en-tete From affiche est passe dans headers.
        from_email=message.get("enveloppe") or settings.DEFAULT_FROM_EMAIL,
        to=[message["destinataire"]],
        reply_to=message.get("reply_to") or None,
        headers=entetes,
    )
    if message.get("html"):
        mail.attach_alternative(message["html"], "text/html")
    return mail


def _passagere(erreur) -> bool:
    """Erreur qui vaut d'etre retentee : reseau, serveur SMTP indisponible, code 4xx."""
    if isinstance(erreur, smtplib.SMTPRecipientsRefused):
        return bool(erreur.recipients) and all(
            400 <= code < 500 for code, _texte in erreur.recipients.values())
    if isinstance(erreur, smtplib.SMTPResponseException):
        return 400 <= erreur.smtp_code < 500
    return isinstance(erreur, (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError,
                               ConnectionError, TimeoutError, socket.timeout, socket.gaierror))


def expedier(message):
    """Envoie le message et met a jour son MailLog. Ne leve jamais d'exception.

    Le MailLog passe d'abord de « en attente » a « en cours » : un message recu deux fois (file
    et renvoi) ne part qu'une fois. Une erreur passagere le remet en attente, jusqu'a
    TENTATIVES_MAX ; le contenu est efface des que l'envoi aboutit ou echoue definitivement."""
    maillog_id = message.get("maillog_id")
    pris = MailLog.objects.filter(pk=maillog_id, statut=MailLog.Statut.EN_ATTENTE).update(
        statut=MailLog.Statut.EN_COURS, tentatives=F("tentatives") + 1)
    if not pris:
        return  # deja envoye, en cours ailleurs, ou abandonne
    try:
        construire(message).send()
    except Exception as erreur:  # le worker ne doit jamais s'arreter
        if isinstance(erreur, smtplib.SMTPRecipientsRefused):
            texte = "; ".join(f"{adresse}: {code} {detail!r}"
                              for adresse, (code, detail) in erreur.recipients.items())
        else:
            texte = f"{type(erreur).__name__}: {erreur}"
        tentatives = MailLog.objects.values_list("tentatives", flat=True).get(pk=maillog_id)
        if _passagere(erreur) and tentatives < TENTATIVES_MAX:
            logger.warning("Erreur passagere (MailLog %s, tentative %s) : %s", maillog_id,
                           tentatives, texte)
            MailLog.objects.filter(pk=maillog_id).update(
                statut=MailLog.Statut.EN_ATTENTE, erreur=texte)
        else:
            logger.exception("Erreur d'envoi (MailLog %s)", maillog_id)
            MailLog.objects.filter(pk=maillog_id).update(
                statut=MailLog.Statut.ERREUR, erreur=texte, contenu=None)
    else:
        MailLog.objects.filter(pk=maillog_id).update(
            statut=MailLog.Statut.ENVOYE, envoye_le=timezone.now(), contenu=None)
