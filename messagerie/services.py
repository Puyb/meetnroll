"""Services de la messagerie (fiche 3.1). Toute regle metier passe par ici : l'API, la reception
des e-mails (3.4) et la candidature en une etape (2.9) n'ecrivent jamais les modeles."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from annonces.choix import StatutAnnonce
from annonces.models import AnnonceEquipe, AnnonceEquipier
from comptes.activite import noter as noter_activite
from comptes.verification import email_verifie, est_banni
from moderation import limites

from . import signals
from .models import (
    Blocage,
    Conversation,
    Message,
    MessageEnAttente,
    ParticipantConversation,
    Role,
    Sens,
    Source,
    StatutConversation,
)

CODES = (
    "email_non_verifie", "profil_requis", "pas_proprietaire", "meme_compte", "course_fermee",
    "conversation_lecture_seule", "bloque", "annonce_suspendue", "compte_banni",
    "limite_atteinte", "conversation_refusee", "conversation_close", "annonce_close",
    "plus_de_place", "annonce_equipe_requise", "corps_vide", "pas_participant",
)


class ContactRefuse(Exception):
    """Refus metier avec un code stable (traduit par le frontend)."""

    def __init__(self, code):
        assert code in CODES, code
        self.code = code
        super().__init__(code)


def _aujourd_hui():
    return timezone.localdate()


def _responsables(profil_equipe, profil_equipier):
    return profil_equipe.responsable, profil_equipier.user


# --- Ouverture ---

def _controles_ouverture(expediteur, course, profil_equipe, profil_equipier, sens):
    """Controles communs a l'ouverture et au message en attente (sans l'e-mail verifie)."""
    if profil_equipe is None or profil_equipier is None:
        raise ContactRefuse("profil_requis")
    responsable, equipier = _responsables(profil_equipe, profil_equipier)
    emetteur = responsable if sens == Sens.EQUIPE_VERS_EQUIPIER else equipier
    if emetteur.pk != expediteur.pk:
        raise ContactRefuse("pas_proprietaire")
    if responsable.pk == equipier.pk:
        raise ContactRefuse("meme_compte")
    ouverte = course.active and course.publiee and course.inscriptions_ouvertes
    if not ouverte:
        raise ContactRefuse("course_fermee")
    if est_banni(responsable) or est_banni(equipier):
        raise ContactRefuse("compte_banni")
    if Blocage.entre(responsable, equipier):
        raise ContactRefuse("bloque")
    annonce_equipier = (AnnonceEquipier.objects.non_closes()
                        .filter(profil=profil_equipier, course=course).first())
    if annonce_equipier is None:
        raise ContactRefuse("profil_requis")
    annonce_equipe = (AnnonceEquipe.objects.non_closes()
                      .filter(profil=profil_equipe, course=course).first())
    for annonce in (annonce_equipier, annonce_equipe):
        if annonce is not None and annonce.statut == StatutAnnonce.SUSPENDUE:
            raise ContactRefuse("annonce_suspendue")
    return annonce_equipe, annonce_equipier


def _verifier_limite(user, action):
    """LimiteAtteinte remonte telle quelle : l'API repond 429 avec l'heure de reessai."""
    limites.verifier(user, action)


def _corps(corps):
    corps = (corps or "").strip()
    if not corps:
        raise ContactRefuse("corps_vide")
    return corps[: settings.MESSAGE_LONGUEUR_MAX]


@transaction.atomic
def ouvrir_conversation(expediteur, course, profil_equipe, profil_equipier, sens, corps):
    """Ouvre la conversation (ou ajoute le message a celle de ce triplet) et envoie le premier
    message. La creation de l'annonce d'equipier au besoin revient a l'appelant (2.9)."""
    if not email_verifie(expediteur):
        raise ContactRefuse("email_non_verifie")
    corps = _corps(corps)
    annonce_equipe, annonce_equipier = _controles_ouverture(
        expediteur, course, profil_equipe, profil_equipier, sens)
    existante = (Conversation.objects.select_for_update()
                 .filter(course=course, profil_equipe=profil_equipe,
                         profil_equipier=profil_equipier).first())
    if existante is not None:
        if existante.statut == StatutConversation.REFUSEE:
            raise ContactRefuse("conversation_refusee")
        envoyer_message(expediteur, existante, corps)
        return existante
    _verifier_limite(expediteur, "nouvelle_conversation")
    responsable, equipier = _responsables(profil_equipe, profil_equipier)
    conversation = Conversation.objects.create(
        course=course, profil_equipe=profil_equipe, profil_equipier=profil_equipier,
        annonce_equipe=annonce_equipe, annonce_equipier=annonce_equipier,
        initiateur=expediteur, sens_initial=sens,
    )
    ParticipantConversation.objects.create(conversation=conversation, user=responsable,
                                           role=Role.EQUIPE)
    ParticipantConversation.objects.create(conversation=conversation, user=equipier,
                                           role=Role.EQUIPIER)
    envoyer_message(expediteur, conversation, corps)
    from matchmaking.services import notifier_changement

    notifier_changement(conversation)  # regle 9 : la paire n'est plus suggeree
    return conversation


def creer_message_en_attente(expediteur, course, profil_equipe, profil_equipier, sens, corps):
    """Meme controles qu'a l'ouverture, sauf l'e-mail verifie : le message partira a la
    verification (convertir_messages_en_attente)."""
    corps = _corps(corps)
    _controles_ouverture(expediteur, course, profil_equipe, profil_equipier, sens)
    _verifier_limite(expediteur, "nouvelle_conversation")
    return MessageEnAttente.objects.create(
        expediteur=expediteur, course=course, profil_equipe=profil_equipe,
        profil_equipier=profil_equipier, sens=sens, corps=corps)


def convertir_messages_en_attente(user, ids=None) -> list:
    """A la verification de l'adresse : chaque message en attente ouvre sa conversation.

    Sans ``ids`` : seulement les attentes d'un compte cree par la candidature (``donnees``
    vide). Avec ``ids`` (connexion par code ouverte par la candidature, dans la meme session) :
    ces attentes-la, profil et annonce etant crees au besoin a partir du formulaire garde.
    Un echec (inscriptions fermees entre-temps...) supprime l'attente et previent l'expediteur.
    """
    from annonces.candidature import materialiser

    from . import notifications

    attentes = MessageEnAttente.objects.filter(expediteur=user)
    attentes = attentes.filter(pk__in=ids) if ids is not None else attentes.filter(
        donnees__isnull=True)
    conversations = []
    for attente in attentes.select_related("course"):
        try:
            with transaction.atomic():
                if attente.donnees is not None:
                    materialiser(attente)
                # Supprimee avant l'ouverture : elle ne compte pas deux fois dans les limites.
                MessageEnAttente.objects.filter(pk=attente.pk).delete()
                conversations.append(ouvrir_conversation(
                    user, attente.course, attente.profil_equipe, attente.profil_equipier,
                    attente.sens, attente.corps))
        except (ContactRefuse, ValidationError, limites.LimiteAtteinte) as refus:
            notifications.message_en_attente_non_envoye(
                attente, getattr(refus, "code", "limite_atteinte"))
        MessageEnAttente.objects.filter(pk=attente.pk).delete()
    return conversations


# --- Messages ---

def _participant(user, conversation) -> ParticipantConversation:
    participant = conversation.participants.filter(user=user).first()
    if participant is None:
        raise ContactRefuse("pas_participant")
    return participant


def _controles_echange(conversation):
    if conversation.course.date_course < _aujourd_hui():
        raise ContactRefuse("conversation_lecture_seule")
    users = [p.user for p in conversation.participants.select_related("user")]
    if any(est_banni(u) for u in users):
        raise ContactRefuse("compte_banni")
    if len(users) == 2 and Blocage.entre(*users):
        raise ContactRefuse("bloque")


@transaction.atomic
def envoyer_message(auteur, conversation, corps, source=Source.WEB, message_id_entrant=None,
                    piece_jointe_ignoree=False) -> Message:
    participant = _participant(auteur, conversation)
    if conversation.statut == StatutConversation.REFUSEE:
        raise ContactRefuse("conversation_refusee")
    _controles_echange(conversation)
    message = Message.objects.create(
        conversation=conversation, auteur=auteur, role_auteur=participant.role,
        corps=_corps(corps), source=source, message_id_entrant=message_id_entrant,
        piece_jointe_ignoree=piece_jointe_ignoree)
    Conversation.objects.filter(pk=conversation.pk).update(dernier_message_le=message.cree_le)
    conversation.dernier_message_le = message.cree_le
    participant.lu_jusqua = message.cree_le
    participant.save(update_fields=["lu_jusqua"])
    conversation.participants.exclude(pk=participant.pk).update(archivee=False)
    transaction.on_commit(lambda: signals.message_cree.send(sender=Message, message=message))
    noter_activite(auteur)
    return message


def marquer_lu(user, conversation, jusqua=None):
    participant = _participant(user, conversation)
    participant.lu_jusqua = jusqua or timezone.now()
    participant.save(update_fields=["lu_jusqua"])


def archiver(user, conversation, archivee=True):
    participant = _participant(user, conversation)
    participant.archivee = archivee
    participant.save(update_fields=["archivee"])


# --- Blocage ---

@transaction.atomic
def bloquer(user, conversation) -> Blocage:
    """Depuis une conversation : aucun identifiant de compte n'est expose a l'interface."""
    participant = _participant(user, conversation)
    autre = conversation.participants.exclude(pk=participant.pk).select_related("user").first()
    blocage, _cree = Blocage.objects.get_or_create(user=user, bloque=autre.user)
    from matchmaking.services import notifier_changement

    notifier_changement(blocage)
    participant.archivee = True
    participant.save(update_fields=["archivee"])
    return blocage


def debloquer(user, blocage):
    if blocage.user_id == user.pk:
        blocage.delete()


# --- Double acceptation ---

def _verrouiller(conversation):
    """Toujours dans le meme ordre : conversation, annonce d'equipe, annonce d'equipier."""
    conversation = Conversation.objects.select_for_update().select_related("course").get(
        pk=conversation.pk)
    annonce_equipe = annonce_equipier = None
    if conversation.annonce_equipe_id is None and conversation.profil_equipe_id:
        # Annonce d'equipe publiee apres l'ouverture : rattachee maintenant.
        nouvelle = (AnnonceEquipe.objects.non_closes()
                    .filter(profil_id=conversation.profil_equipe_id,
                            course_id=conversation.course_id).first())
        if nouvelle is not None:
            conversation.annonce_equipe = nouvelle
            conversation.save(update_fields=["annonce_equipe"])
    if conversation.annonce_equipe_id:
        annonce_equipe = AnnonceEquipe.objects.select_for_update().get(
            pk=conversation.annonce_equipe_id)
    if conversation.annonce_equipier_id:
        annonce_equipier = AnnonceEquipier.objects.select_for_update().get(
            pk=conversation.annonce_equipier_id)
    return conversation, annonce_equipe, annonce_equipier


def _controles_decision(user, conversation):
    participant = _participant(user, conversation)
    if conversation.statut != StatutConversation.OUVERTE:
        raise ContactRefuse("conversation_close")
    _controles_echange(conversation)
    return participant


def _champ(role):
    return "acceptee_equipe_le" if role == Role.EQUIPE else "acceptee_equipier_le"


def _peut_accepter_equipe(annonce):
    if annonce is None:
        raise ContactRefuse("annonce_equipe_requise")
    if annonce.statut == StatutAnnonce.SUSPENDUE:
        raise ContactRefuse("annonce_suspendue")
    if annonce.statut != StatutAnnonce.ACTIVE:
        raise ContactRefuse("annonce_close")
    if annonce.places < 1:
        raise ContactRefuse("plus_de_place")


def _peut_accepter_equipier(annonce):
    if annonce is None:
        raise ContactRefuse("annonce_close")
    if annonce.statut == StatutAnnonce.SUSPENDUE:
        raise ContactRefuse("annonce_suspendue")
    if annonce.statut not in (StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE):
        raise ContactRefuse("annonce_close")


@transaction.atomic
def accepter(user, conversation) -> Conversation:
    conversation, annonce_equipe, annonce_equipier = _verrouiller(conversation)
    participant = _controles_decision(user, conversation)
    role = participant.role
    if role == Role.EQUIPE:
        _peut_accepter_equipe(annonce_equipe)
    else:
        _peut_accepter_equipier(annonce_equipier)

    champ, autre = _champ(role), _champ(Role.EQUIPIER if role == Role.EQUIPE else Role.EQUIPE)
    if getattr(conversation, champ) is not None:
        return conversation  # idempotent
    maintenant = timezone.now()
    setattr(conversation, champ, maintenant)
    if getattr(conversation, autre) is None:
        conversation.save(update_fields=[champ])
        transaction.on_commit(lambda: signals.acceptation_proposee.send(
            sender=Conversation, conversation=conversation, role=role))
        return conversation
    return _conclure(conversation, champ, annonce_equipe, annonce_equipier, maintenant)


def _conclure(conversation, champ, annonce_equipe, annonce_equipier, maintenant):
    conversation.statut = StatutConversation.CONCLUE
    conversation.conclue_le = maintenant
    conversation.save(update_fields=[champ, "statut", "conclue_le"])
    annonce_equipe.retirer_une_place()
    if annonce_equipier.statut in (StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE):
        annonce_equipier.marquer_pourvue()

    annulees = []
    autres = Conversation.objects.select_for_update().filter(
        course_id=conversation.course_id, statut=StatutConversation.OUVERTE,
    ).exclude(pk=conversation.pk)
    # L'equipier est engage : ses acceptations en attente ailleurs tombent.
    for autre in autres.filter(profil_equipier_id=conversation.profil_equipier_id,
                               acceptee_equipier_le__isnull=False):
        autre.acceptee_equipier_le = None
        autre.save(update_fields=["acceptee_equipier_le"])
        annulees.append((autre, Role.EQUIPIER, "equipier_engage"))
    # L'equipe est complete : ses acceptations en attente ailleurs tombent.
    if annonce_equipe.statut == StatutAnnonce.POURVUE:
        for autre in autres.filter(profil_equipe_id=conversation.profil_equipe_id,
                                   acceptee_equipe_le__isnull=False):
            autre.acceptee_equipe_le = None
            autre.save(update_fields=["acceptee_equipe_le"])
            annulees.append((autre, Role.EQUIPE, "equipe_complete"))

    def apres_commit():
        for autre, role, motif in annulees:
            signals.acceptation_annulee.send(sender=Conversation, conversation=autre,
                                             role=role, motif=motif)
        signals.conversation_conclue.send(sender=Conversation, conversation=conversation)

    transaction.on_commit(apres_commit)
    return conversation


@transaction.atomic
def annuler_acceptation(user, conversation) -> Conversation:
    conversation, _equipe, _equipier = _verrouiller(conversation)
    participant = _controles_decision(user, conversation)
    champ = _champ(participant.role)
    setattr(conversation, champ, None)
    conversation.save(update_fields=[champ])
    return conversation


@transaction.atomic
def refuser(user, conversation) -> Conversation:
    """Definitif pour ce triplet : plus de message, pas de reouverture ; lisible et archivable."""
    conversation, _equipe, _equipier = _verrouiller(conversation)
    participant = _participant(user, conversation)
    if conversation.statut != StatutConversation.OUVERTE:
        raise ContactRefuse("conversation_close")
    conversation.statut = StatutConversation.REFUSEE
    conversation.refusee_le = timezone.now()
    conversation.refusee_par = participant.user
    conversation.acceptee_equipe_le = conversation.acceptee_equipier_le = None
    conversation.save(update_fields=["statut", "refusee_le", "refusee_par",
                                     "acceptee_equipe_le", "acceptee_equipier_le"])
    transaction.on_commit(lambda: signals.conversation_refusee.send(
        sender=Conversation, conversation=conversation, par=user))
    return conversation
