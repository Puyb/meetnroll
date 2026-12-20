"""API de la messagerie (fiche 3.2). Conversation d'un autre membre : 404, jamais 403."""
from django.http import Http404
from django.shortcuts import get_object_or_404
from ninja import Router

from annonces.models import ProfilEquipe, ProfilEquipier
from courses.models import Course
from meetnroll.api_outils import session
from moderation import turnstile

from . import lecture, services
from .models import Blocage, Conversation, Role, Sens
from .schemas import (
    BlocageOut,
    ConversationDetail,
    CorpsIn,
    IdOut,
    MessageOut,
    NonLusOut,
    NouvelleConversationIn,
    PageConversations,
)

router = Router(tags=["messagerie"], auth=session)
PAR_PAGE = 30


def _ma_conversation(request, id) -> Conversation:
    conversation = (Conversation.objects.select_related(
        "course", "profil_equipe", "profil_equipier", "annonce_equipe", "annonce_equipier")
        .filter(pk=id, participants__user=request.user).first())
    if conversation is None:
        raise Http404
    conversation.mon_role = conversation.participants.get(user=request.user).role
    return conversation


def _course(c):
    return {"id": c.course.pk, "nom": c.course.nom, "uid": c.course.uid}


@router.get("/messagerie/conversations", response=PageConversations)
def liste(request, archivees: bool = False, course: int | None = None, page: int = 1):
    qs = lecture.conversations_de(request.user, archivees, course)
    total = qs.count()
    page = max(page, 1)
    conversations = list(qs[(page - 1) * PAR_PAGE: page * PAR_PAGE])
    non_lus = lecture.non_lus_par_conversation(request.user, [c.pk for c in conversations])
    derniers = {}
    for c in conversations:
        dernier = c.messages.order_by("-cree_le", "-pk").first()
        derniers[c.pk] = " ".join(dernier.corps.split())[:140] if dernier else ""
    return {
        "items": [{
            "id": c.pk, "course": _course(c), "mon_role": c.mon_role,
            "autre": lecture.resume_autre(c, c.mon_role), "extrait": derniers[c.pk],
            "dernier_message_le": c.dernier_message_le, "non_lus": non_lus.get(c.pk, 0),
            "archivee": archivees, "lecture_seule": lecture.lecture_seule(c),
            "statut": c.statut, "en_attente_de_moi": lecture.en_attente_de_moi(c, c.mon_role),
        } for c in conversations],
        "total": total, "page": page,
    }


def _detail(request, conversation):
    conversation.refresh_from_db()
    role = conversation.participants.get(user=request.user).role
    droits = lecture.Droits(conversation, request.user, role).tout()
    autre_accepte = (conversation.acceptee_equipier_le if role == Role.EQUIPE
                     else conversation.acceptee_equipe_le) is not None
    moi = conversation.participants.get(user=request.user)
    autre = conversation.participants.exclude(user=request.user).first()
    membre_supprime = (conversation.profil_equipier_id if role == Role.EQUIPE
                       else conversation.profil_equipe_id) is None
    partie = {"membre_supprime": membre_supprime}
    if role == Role.EQUIPE and not membre_supprime:
        partie.update(equipier=conversation.profil_equipier,
                      annonce_equipier=conversation.annonce_equipier)
    elif role == Role.EQUIPIER and not membre_supprime:
        partie.update(equipe=conversation.profil_equipe,
                      annonce_equipe=conversation.annonce_equipe)
    return {
        "id": conversation.pk, "course": _course(conversation), "mon_role": role,
        "sens_initial": conversation.sens_initial, "statut": conversation.statut,
        "autre": partie, **droits, "l_autre_a_accepte": autre_accepte,
        "conclue_le": conversation.conclue_le, "refusee_le": conversation.refusee_le,
        "refusee_par_moi": conversation.refusee_par_id == request.user.pk,
        "places_restantes": lecture.places_restantes(conversation),
        "archivee": moi.archivee,
        "a_bloque": autre is not None and Blocage.objects.filter(
            user=request.user, bloque=autre.user).exists(),
    }


@router.get("/messagerie/conversations/{id}", response=ConversationDetail)
def detail(request, id: int):
    return _detail(request, _ma_conversation(request, id))


@router.get("/messagerie/conversations/{id}/messages", response=list[MessageOut])
def messages(request, id: int, avant: int | None = None, limite: int = 50):
    """Du plus recent au plus ancien, pagination par curseur (``avant`` = id d'un message)."""
    conversation = _ma_conversation(request, id)
    qs = conversation.messages.order_by("-cree_le", "-pk")
    if avant is not None:
        qs = qs.filter(pk__lt=avant)
    return [{
        "id": m.pk, "moi": m.auteur_id == request.user.pk, "role_auteur": m.role_auteur,
        "auteur_supprime": m.auteur_id is None, "corps": m.corps, "source": m.source,
        "piece_jointe_ignoree": m.piece_jointe_ignoree, "cree_le": m.cree_le,
    } for m in qs[: max(1, min(limite, 100))]]


@router.post("/messagerie/conversations", response={201: IdOut})
def ouvrir(request, donnees: NouvelleConversationIn):
    course = get_object_or_404(Course, pk=donnees.course_id)
    equipe = get_object_or_404(ProfilEquipe, pk=donnees.profil_equipe_id)
    equipier = get_object_or_404(ProfilEquipier, pk=donnees.profil_equipier_id)
    sens = (Sens.EQUIPE_VERS_EQUIPIER if equipe.responsable_id == request.user.pk
            else Sens.EQUIPIER_VERS_EQUIPE)
    if not Conversation.objects.filter(course=course, profil_equipe=equipe,
                                       profil_equipier=equipier).exists():
        turnstile.exiger(request, donnees.turnstile_token)
    conversation = services.ouvrir_conversation(request.user, course, equipe, equipier, sens,
                                                donnees.corps)
    return 201, {"id": conversation.pk}


@router.post("/messagerie/conversations/{id}/messages", response={201: IdOut})
def ecrire(request, id: int, donnees: CorpsIn):
    message = services.envoyer_message(request.user, _ma_conversation(request, id),
                                       donnees.corps)
    return 201, {"id": message.pk}


@router.post("/messagerie/conversations/{id}/lu", response={204: None})
def lu(request, id: int):
    services.marquer_lu(request.user, _ma_conversation(request, id))
    return 204, None


@router.post("/messagerie/conversations/{id}/archiver", response=ConversationDetail)
def archiver(request, id: int):
    conversation = _ma_conversation(request, id)
    services.archiver(request.user, conversation, True)
    return _detail(request, conversation)


@router.post("/messagerie/conversations/{id}/desarchiver", response=ConversationDetail)
def desarchiver(request, id: int):
    conversation = _ma_conversation(request, id)
    services.archiver(request.user, conversation, False)
    return _detail(request, conversation)


@router.post("/messagerie/conversations/{id}/bloquer", response=ConversationDetail)
def bloquer(request, id: int):
    conversation = _ma_conversation(request, id)
    services.bloquer(request.user, conversation)
    return _detail(request, conversation)


@router.post("/messagerie/conversations/{id}/accepter", response=ConversationDetail)
def accepter(request, id: int):
    conversation = _ma_conversation(request, id)
    services.accepter(request.user, conversation)
    return _detail(request, conversation)


@router.post("/messagerie/conversations/{id}/annuler-acceptation", response=ConversationDetail)
def annuler_acceptation(request, id: int):
    conversation = _ma_conversation(request, id)
    services.annuler_acceptation(request.user, conversation)
    return _detail(request, conversation)


@router.post("/messagerie/conversations/{id}/refuser", response=ConversationDetail)
def refuser(request, id: int):
    conversation = _ma_conversation(request, id)
    services.refuser(request.user, conversation)
    return _detail(request, conversation)


@router.get("/messagerie/blocages", response=list[BlocageOut])
def blocages(request):
    return [{"id": b.pk, "nom": lecture.nom_du_compte(b.bloque), "cree_le": b.cree_le}
            for b in Blocage.objects.filter(user=request.user).select_related("bloque")]


@router.delete("/messagerie/blocages/{id}", response={204: None})
def debloquer(request, id: int):
    blocage = get_object_or_404(Blocage, pk=id, user=request.user)
    services.debloquer(request.user, blocage)
    return 204, None


@router.get("/messagerie/non-lus", response=NonLusOut)
def nombre_non_lus(request):
    return {"total": lecture.non_lus(request.user)}
