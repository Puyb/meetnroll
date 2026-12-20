"""Lectures pour l'interface de messagerie (fiche 3.2) : resumes, droits, non-lus."""
from django.db.models import OuterRef, Q, Subquery
from django.utils import timezone

from annonces.choix import StatutAnnonce
from comptes.verification import est_banni

from . import services
from .models import Blocage, Conversation, Message, ParticipantConversation, Role


def conversations_de(user, archivees=False, course_id=None):
    moi = ParticipantConversation.objects.filter(conversation=OuterRef("pk"), user=user)
    qs = (Conversation.objects.filter(participants__user=user,
                                      participants__archivee=archivees)
          .select_related("course", "profil_equipe", "profil_equipier",
                          "annonce_equipe", "annonce_equipier")
          .annotate(lu_jusqua=Subquery(moi.values("lu_jusqua")[:1]),
                    mon_role=Subquery(moi.values("role")[:1]))
          .order_by("-dernier_message_le", "-pk"))
    if course_id:
        qs = qs.filter(course_id=course_id)
    return qs


def _filtre_non_lus(user, lu_jusqua):
    filtre = ~Q(auteur=user) | Q(auteur__isnull=True)
    if lu_jusqua:
        filtre &= Q(cree_le__gt=lu_jusqua)
    return filtre


def non_lus(user) -> int:
    return sum(non_lus_par_conversation(user).values())


def non_lus_par_conversation(user, ids=None) -> dict:
    participants = ParticipantConversation.objects.filter(user=user)
    if ids is not None:
        participants = participants.filter(conversation_id__in=ids)
    return {
        p.conversation_id: Message.objects.filter(
            _filtre_non_lus(user, p.lu_jusqua), conversation_id=p.conversation_id).count()
        for p in participants
    }


def autre_role(role):
    return Role.EQUIPIER if role == Role.EQUIPE else Role.EQUIPE


def resume_autre(conversation, mon_role):
    if mon_role == Role.EQUIPE:
        profil = conversation.profil_equipier
        if profil is None:
            return {"nom": "", "image": None, "membre_supprime": True}
        return {"nom": profil.pseudo, "image": profil.photo.url if profil.photo else None,
                "membre_supprime": False}
    profil = conversation.profil_equipe
    if profil is None:
        return {"nom": "", "image": None, "membre_supprime": True}
    return {"nom": profil.nom, "image": profil.logo.url if profil.logo else None,
            "membre_supprime": False}


def lecture_seule(conversation):
    return conversation.course.date_course < timezone.localdate()


def en_attente_de_moi(conversation, mon_role):
    if conversation.statut != "ouverte":
        return False
    moi = conversation.acceptee_equipe_le if mon_role == Role.EQUIPE else \
        conversation.acceptee_equipier_le
    autre = conversation.acceptee_equipier_le if mon_role == Role.EQUIPE else \
        conversation.acceptee_equipe_le
    return autre is not None and moi is None


def _droit(fonction):
    try:
        fonction()
    except services.ContactRefuse as refus:
        return {"possible": False, "code": refus.code}
    return {"possible": True, "code": None}


class Droits:
    """Ce qu'un participant peut faire, avec le code de refus de 3.1 sinon (fiche 3.2)."""

    def __init__(self, conversation, user, mon_role):
        self.conversation, self.user, self.role = conversation, user, mon_role
        self.autre = conversation.participants.exclude(user=user).select_related("user").first()
        champ = "acceptee_equipe_le" if mon_role == Role.EQUIPE else "acceptee_equipier_le"
        self.deja = getattr(conversation, champ) is not None

    def ecrire(self):
        c = self.conversation
        if c.statut == "refusee":
            raise services.ContactRefuse("conversation_refusee")
        if c.profil_equipe_id is None or c.profil_equipier_id is None or lecture_seule(c):
            raise services.ContactRefuse("conversation_lecture_seule")
        if self.autre is None or est_banni(self.autre.user) or est_banni(self.user):
            raise services.ContactRefuse("compte_banni")
        if Blocage.entre(self.user, self.autre.user):
            raise services.ContactRefuse("bloque")

    def decider(self):
        if self.conversation.statut != "ouverte":
            raise services.ContactRefuse("conversation_close")
        self.ecrire()

    def accepter(self):
        self.decider()
        if self.deja:
            raise services.ContactRefuse("conversation_close")
        if self.role == Role.EQUIPE:
            annonce = self.conversation.annonce_equipe or _annonce_equipe_actuelle(
                self.conversation)
            services._peut_accepter_equipe(annonce)
        else:
            services._peut_accepter_equipier(self.conversation.annonce_equipier)

    def annuler(self):
        self.decider()
        if not self.deja:
            raise services.ContactRefuse("conversation_close")

    def tout(self):
        return {
            "peut_ecrire": _droit(self.ecrire),
            "peut_accepter": _droit(self.accepter),
            "peut_annuler_acceptation": _droit(self.annuler),
            "peut_refuser": _droit(self.decider),
            "j_ai_accepte": self.deja,
        }


def _annonce_equipe_actuelle(conversation):
    from annonces.models import AnnonceEquipe

    if conversation.profil_equipe_id is None:
        return None
    return (AnnonceEquipe.objects.non_closes()
            .filter(profil_id=conversation.profil_equipe_id, course_id=conversation.course_id)
            .first())


def places_restantes(conversation):
    annonce = conversation.annonce_equipe or _annonce_equipe_actuelle(conversation)
    if annonce is None:
        return None
    return annonce.places if annonce.statut != StatutAnnonce.EXPIREE else 0


def nom_du_compte(user):
    """Pseudo ou nom d'equipe d'un compte (liste des blocages), jamais son e-mail."""
    from annonces.models import ProfilEquipe, ProfilEquipier

    profil = ProfilEquipier.objects.filter(user=user).first()
    if profil is not None:
        return profil.pseudo
    equipe = ProfilEquipe.objects.filter(responsable=user).order_by("nom").first()
    return equipe.nom if equipe is not None else ""
