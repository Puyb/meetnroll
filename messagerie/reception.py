"""Reception des reponses par e-mail (fiche 3.4). ``traiter(octets)`` est la chaine complete,
la meme pour l'IMAP et pour un fichier local (--fichier) ; elle ne leve jamais d'exception."""
import datetime
import email
import email.policy
import logging
import re
import traceback
from dataclasses import dataclass
from html.parser import HTMLParser

from django.conf import settings
from django.db import transaction
from django.utils import timezone, translation

import mails
from comptes.emails import masquer_email, normaliser_email
from comptes.verification import est_banni

from . import services
from .constantes import LIGNE_COUPURE
from .models import MailEntrant, Message, ParticipantConversation, Source

logger = logging.getLogger(__name__)

SUJETS_AUTOMATIQUES = re.compile(
    r"^\s*(r[ée]ponse automatique|absence|absent|out of office|automatic reply|auto[- ]?reply|"
    r"abwesenheit|automatische antwort|risposta automatica|fuori sede)", re.I)
PRECEDENCES_AUTOMATIQUES = {"bulk", "junk", "list", "auto_reply"}
# Ligne d'introduction d'une citation (« Le 12 mai, X a écrit : », « On …, X wrote: »…).
INTRO_CITATION = re.compile(
    r"^\s*(le .{3,200} a [ée]crit|on .{3,200} wrote|am .{3,200} schrieb.{0,200}|"
    r"il .{3,200} ha scritto)\s*:?\s*$", re.I)
SEPARATEURS = re.compile(r"^\s*(-{2,}\s*(original message|message d'origine|"
                         r"ursprüngliche nachricht|messaggio originale)\s*-{2,}|"
                         r"_{10,})\s*$", re.I)


@dataclass
class Resultat:
    statut: str
    raison: str = ""
    participant: ParticipantConversation | None = None
    message: Message | None = None


def _motif_adresse():
    domaine = re.escape(settings.REPLY_DOMAIN)
    return re.compile(rf"^(r|bounce)\+([0-9a-z]+)@{domaine}$", re.I)


def _adresses(message, entete):
    from email.utils import getaddresses

    valeurs = message.get_all(entete) or []
    return [adresse for _nom, adresse in getaddresses([str(v) for v in valeurs])]


def destinataire(message):
    """-> (type « r » ou « bounce », jeton, adresse) ou None."""
    motif = _motif_adresse()
    for entete in ("Delivered-To", "X-Original-To", "To", "Cc"):
        for adresse in _adresses(message, entete):
            trouve = motif.match(adresse.strip())
            if trouve:
                return trouve.group(1).lower(), trouve.group(2).lower(), adresse.strip()
    return None


def est_automatique(message) -> bool:
    auto = str(message.get("Auto-Submitted", "")).strip().lower()
    if auto and auto != "no":
        return True
    if any(message.get(e) is not None for e in ("X-Autoreply", "X-Autorespond",
                                                 "X-Auto-Response-Suppress")):
        return True
    if str(message.get("Precedence", "")).strip().lower() in PRECEDENCES_AUTOMATIQUES:
        return True
    if str(message.get("Return-Path", "x")).strip() in ("<>", ""):
        return True
    return bool(SUJETS_AUTOMATIQUES.match(str(message.get("Subject", ""))))


class _Texte(HTMLParser):
    BLOCS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "blockquote"}

    def __init__(self):
        super().__init__()
        self.morceaux, self.ignore = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head"):
            self.ignore += 1
        elif tag in self.BLOCS:
            self.morceaux.append("\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head") and self.ignore:
            self.ignore -= 1
        elif tag in self.BLOCS:
            self.morceaux.append("\n")

    def handle_data(self, data):
        if not self.ignore:
            self.morceaux.append(data)


def html_en_texte(html: str) -> str:
    analyseur = _Texte()
    analyseur.feed(html)
    texte = "".join(analyseur.morceaux)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(ligne.rstrip() for ligne in texte.splitlines()))


def extraire(message):
    """-> (texte, piece_jointe_ignoree)."""
    piece_jointe = any(
        part.get_content_disposition() == "attachment"
        or (part.get_content_disposition() == "inline"
            and part.get_content_maintype() not in ("text", "multipart"))
        or part.get_content_maintype() in ("image", "audio", "video", "application")
        for part in message.walk() if not part.is_multipart()
    )
    corps = message.get_body(preferencelist=("plain", "html"))
    if corps is None:
        return "", piece_jointe
    try:
        texte = corps.get_content()
    except (LookupError, UnicodeDecodeError):
        texte = (corps.get_payload(decode=True) or b"").decode("utf-8", errors="replace")
    if corps.get_content_subtype() == "html":
        texte = html_en_texte(texte)
    return texte, piece_jointe


def nettoyer(texte: str) -> str:
    """Coupe a la ligne de coupure, puis retire les citations restantes."""
    lignes = texte.replace("\r\n", "\n").split("\n")
    coupures = [c.strip("— ").strip() for c in LIGNE_COUPURE.values()]
    gardees = []
    for ligne in lignes:
        sans_citation = ligne.lstrip("> ").strip()
        if any(c in sans_citation for c in coupures):
            break
        if SEPARATEURS.match(ligne):
            break
        gardees.append(ligne)
    # Secours : intro de citation (« Le … a écrit : ») suivie de lignes citees.
    for i, ligne in enumerate(gardees):
        if INTRO_CITATION.match(ligne):
            gardees = gardees[:i]
            break
    gardees = [ligne for ligne in gardees if not ligne.lstrip().startswith(">")]
    return "\n".join(gardees).strip()


def _adresses_du_compte(user):
    from allauth.account.models import EmailAddress

    adresses = {normaliser_email(user.email)}
    adresses |= {normaliser_email(a) for a in EmailAddress.objects.filter(
        user=user, verified=True).values_list("email", flat=True)}
    return adresses


def _expliquer(participant, raison, gabarit):
    """E-mail explicatif a l'adresse du compte (jamais a l'expediteur), 1 par 24 h."""
    if est_banni(participant.user):
        return False
    depuis = timezone.now() - datetime.timedelta(hours=24)
    if MailEntrant.objects.filter(participant=participant, explication_envoyee=True,
                                  recu_le__gte=depuis).exists():
        return False
    from .models import Role
    from .notifications import nom_de

    conversation = participant.conversation
    autre = Role.EQUIPIER if participant.role == Role.EQUIPE else Role.EQUIPE
    user = participant.user
    with translation.override(user.langue):
        nom = nom_de(conversation, autre) or translation.gettext("membre supprimé")
    mails.envoyer(
        destinataire=user.email, sujet=f"Meet and Roll : {conversation.course.nom}",
        gabarit=f"messagerie/{gabarit}", type=f"reponse_mail_{raison}", langue=user.langue,
        utilisateur=user,
        contexte={"nom": nom, "course": conversation.course,
                  "adresse_masquee": masquer_email(user.email),
                  "lien": f"{settings.SITE_URL}/moi/messages/{conversation.pk}"},
    )
    return True


def _rejet_explique(participant, raison, gabarit):
    resultat = Resultat("rejete", raison, participant)
    resultat.explication = _expliquer(participant, raison, gabarit)
    return resultat


def _filtrer(message, message_id):
    """Doublon (Message-ID deja recu) ou message automatique : ignore, sans reponse."""
    if message_id and (Message.objects.filter(message_id_entrant=message_id).exists()
                       or MailEntrant.objects.filter(message_id=message_id,
                                                     statut="accepte").exists()):
        return Resultat("ignore", "doublon")
    if est_automatique(message):
        return Resultat("ignore", "automatique")
    return None


def _chaine(octets: bytes, message_id_vu: list) -> Resultat:
    if len(octets) > settings.MAIL_IN_TAILLE_MAX:
        return Resultat("rejete", "trop_gros")
    message = email.message_from_bytes(octets, policy=email.policy.default)
    message_id = str(message.get("Message-ID", "")).strip()
    message_id_vu.append(message_id)
    cible = destinataire(message)
    if cible is None:
        return Resultat("ignore", "destinataire_inconnu")
    type_, jeton, _adresse = cible
    if type_ == "bounce":
        from mails.bounces import traiter_bounce

        statut, raison = traiter_bounce(message, jeton)
        return Resultat(statut, raison)
    filtrage = _filtrer(message, message_id)
    if filtrage is not None:
        return filtrage
    participant = (ParticipantConversation.objects.select_related("user", "conversation__course")
                   .filter(jeton_reponse=jeton, jeton_revoque_le__isnull=True).first())
    if participant is None:
        return Resultat("rejete", "jeton_inconnu")
    expediteurs = {normaliser_email(a) for a in _adresses(message, "From")}
    if not expediteurs & _adresses_du_compte(participant.user):
        return _rejet_explique(participant, "expediteur_different", "reponse_autre_adresse")
    texte, piece_jointe = extraire(message)
    corps = nettoyer(texte)
    if not corps:
        return Resultat("rejete", "vide", participant)
    return _creer(participant, corps, message_id, piece_jointe)


# Refus de envoyer_message -> gabarit de l'e-mail explicatif envoye au compte.
EXPLICATIONS = {
    "conversation_lecture_seule": "reponse_conversation_close",
    "conversation_refusee": "reponse_conversation_close",
    "bloque": "reponse_non_transmise",
    "compte_banni": "reponse_non_transmise",
}


def _creer(participant, corps, message_id, piece_jointe):
    try:
        with transaction.atomic():
            envoye = services.envoyer_message(
                participant.user, participant.conversation, corps, source=Source.EMAIL,
                message_id_entrant=message_id or None, piece_jointe_ignoree=piece_jointe)
    except services.ContactRefuse as refus:
        if refus.code in EXPLICATIONS:
            return _rejet_explique(participant, refus.code, EXPLICATIONS[refus.code])
        return Resultat("rejete", refus.code, participant)
    return Resultat("accepte", "", participant, envoye)


def traiter(octets: bytes) -> Resultat:
    """Traite un e-mail brut et l'enregistre dans MailEntrant. Ne leve jamais d'exception."""
    vu = []
    try:
        resultat = _chaine(octets, vu)
        details = ""
    except Exception:  # le releveur ne doit jamais s'arreter
        logger.exception("Erreur de traitement d'un e-mail entrant")
        resultat, details = Resultat("erreur", "exception"), traceback.format_exc()[-4000:]
    MailEntrant.objects.create(
        message_id=(vu[0] if vu else "")[:998], statut=resultat.statut,
        raison=resultat.raison, participant=resultat.participant, message_cree=resultat.message,
        explication_envoyee=getattr(resultat, "explication", False), details=details,
    )
    return resultat
