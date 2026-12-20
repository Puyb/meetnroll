"""E-mails de la messagerie (fiche 3.3) : notifications de messages groupees et evenements de la
double acceptation. L'adresse du destinataire n'apparait que dans le To ; il repond par son
adresse a jeton (Reply-To). Ni pixel de suivi, ni reecriture des liens."""
import re
import uuid

from django.conf import settings
from django.db import transaction
from django.utils import timezone, translation

import mails
from comptes.verification import est_banni

from .constantes import LIGNE_COUPURE
from .models import Role


def nettoyer_nom(nom: str) -> str:
    """Nom affiche dans le From : sans guillemets, retours a la ligne ni controles, 60 car."""
    nom = re.sub(r'[\x00-\x1f\x7f"<>\\]', " ", nom or "")
    return " ".join(nom.split())[:60]


def nom_de(conversation, role):
    """Nom public d'une partie (nom d'equipe ou pseudo), « membre supprime » sinon."""
    if role == Role.EQUIPE:
        profil = conversation.profil_equipe
        return profil.nom if profil else None
    profil = conversation.profil_equipier
    return profil.pseudo if profil else None


def _nom_ou_supprime(conversation, role, langue):
    nom = nom_de(conversation, role)
    if nom:
        return nom
    with translation.override(langue):
        return str(translation.gettext("membre supprimé"))


def destinataire_valide(participant) -> bool:
    user = participant.user
    return user.is_active and not est_banni(user)


def _entetes(conversation, participant, type_):
    racine = f"<conv.{conversation.pk}.{participant.pk}@{settings.SITE_DOMAIN}>"
    return {"In-Reply-To": racine, "References": racine, "X-Meetnroll-Type": type_}


def _envoyer(participant, conversation, gabarit, type_, sujet, contexte, nom_auteur):
    user = participant.user
    autre_role = Role.EQUIPIER if participant.role == Role.EQUIPE else Role.EQUIPE
    nom_autre = _nom_ou_supprime(conversation, autre_role, user.langue)
    with translation.override(user.langue):
        expediteur = translation.gettext("%(nom)s via Meet and Roll") % {
            "nom": nettoyer_nom(nom_auteur or nom_autre)}
    contexte = {
        "conversation": conversation, "course": conversation.course,
        "nom_autre": nom_autre, "mon_role": participant.role,
        "lien": f"{settings.SITE_URL}/moi/messages/{conversation.pk}",
        "lien_course": f"{settings.SITE_URL}/courses/{conversation.course.uid}",
        "lien_espace": f"{settings.SITE_URL}/moi/annonces",
        "ligne_coupure": LIGNE_COUPURE.get(user.langue, LIGNE_COUPURE["fr"]),
        **contexte,
    }
    return mails.envoyer(
        destinataire=user.email, sujet=sujet, gabarit=gabarit, contexte=contexte, type=type_,
        langue=user.langue, utilisateur=user, nom_expediteur=expediteur,
        reply_to=[participant.adresse_reponse],
        entetes=_entetes(conversation, participant, type_.replace("_", "-")),
        message_id=f"notif.{uuid.uuid4().hex}@{settings.SITE_DOMAIN}",
    )


def sujet_conversation(conversation, participant):
    """Stable pour une conversation : le fil reste groupe chez le destinataire."""
    autre = Role.EQUIPIER if participant.role == Role.EQUIPE else Role.EQUIPE
    return (f"{nettoyer_nom(_nom_ou_supprime(conversation, autre, participant.user.langue))}"
            f" · {conversation.course.nom} · Meet and Roll")


# --- Messages groupes (cron chaque minute) ---

def _a_notifier(participant):
    depuis = max(filter(None, [participant.lu_jusqua, participant.notifie_jusqua]),
                 default=None)
    messages = participant.conversation.messages.exclude(role_auteur=participant.role)
    if depuis:
        messages = messages.filter(cree_le__gt=depuis)
    return list(messages.order_by("cree_le", "pk"))


def envoyer_notifications(maintenant=None) -> int:
    """Un seul e-mail par participant avec tous ses messages en attente, au plus un toutes les
    NOTIFICATION_DELAI_REGROUPEMENT ; jamais deux fois (verrou skip_locked)."""
    from .models import ParticipantConversation

    maintenant = maintenant or timezone.now()
    limite = maintenant - settings.NOTIFICATION_DELAI_REGROUPEMENT
    candidats = ParticipantConversation.objects.filter(
        conversation__statut__in=["ouverte", "conclue"],
        conversation__course__date_course__gte=timezone.localdate(),
    ).values_list("pk", flat=True)
    envoyes = 0
    for pk in candidats:
        with transaction.atomic():
            participant = (ParticipantConversation.objects
                           .select_for_update(skip_locked=True, of=("self",))
                           .select_related("user", "conversation__course",
                                           "conversation__profil_equipe",
                                           "conversation__profil_equipier")
                           .filter(pk=pk).first())
            if participant is None or not destinataire_valide(participant):
                continue
            if participant.derniere_notification_le and \
                    participant.derniere_notification_le > limite:
                continue
            nouveaux = _a_notifier(participant)
            if not nouveaux:
                continue
            conversation = participant.conversation
            historique = list(conversation.messages.filter(cree_le__lt=nouveaux[0].cree_le)
                              .order_by("-cree_le", "-pk")[:settings.NOTIFICATION_HISTORIQUE])
            autre_role = Role.EQUIPIER if participant.role == Role.EQUIPE else Role.EQUIPE
            _envoyer(participant, conversation, "messagerie/notification",
                     "notification_message", sujet_conversation(conversation, participant),
                     {"nouveaux": nouveaux, "historique": list(reversed(historique))},
                     nom_auteur=_nom_ou_supprime(conversation, autre_role,
                                                 participant.user.langue))
            participant.notifie_jusqua = nouveaux[-1].cree_le
            participant.derniere_notification_le = maintenant
            participant.save(update_fields=["notifie_jusqua", "derniere_notification_le"])
            envoyes += 1
    return envoyes


# --- Evenements de la double acceptation (immediats) ---

def _participant(conversation, role):
    return conversation.participants.select_related("user").filter(role=role).first()


def acceptation_proposee(conversation, role):
    autre = Role.EQUIPIER if role == Role.EQUIPE else Role.EQUIPE
    destinataire = _participant(conversation, autre)
    if destinataire is None or not destinataire_valide(destinataire):
        return
    nom = _nom_ou_supprime(conversation, role, destinataire.user.langue)
    with translation.override(destinataire.user.langue):
        if role == Role.EQUIPE:
            sujet = translation.gettext("%(nom)s vous propose de rejoindre l'équipe") % {
                "nom": nom}
        else:
            equipe = _nom_ou_supprime(conversation, Role.EQUIPE, destinataire.user.langue)
            sujet = translation.gettext("%(nom)s souhaite rejoindre %(equipe)s") % {
                "nom": nom, "equipe": equipe}
    _envoyer(destinataire, conversation, "messagerie/acceptation_proposee",
             "acceptation_proposee", sujet, {"role_acceptant": role}, nom)


def conversation_conclue(conversation):
    for participant in conversation.participants.select_related("user"):
        if not destinataire_valide(participant):
            continue
        with translation.override(participant.user.langue):
            sujet = translation.gettext("Vous faites équipe ! · %(course)s") % {
                "course": conversation.course.nom}
        from integration.transferts import transfert_possible

        _envoyer(participant, conversation, "messagerie/conversation_conclue",
                 "conversation_conclue", sujet,
                 {"transfert_possible": transfert_possible(conversation, participant.role)},
                 None)


def conversation_refusee(conversation, par):
    for participant in conversation.participants.select_related("user").exclude(user=par):
        if not destinataire_valide(participant):
            continue
        with translation.override(participant.user.langue):
            sujet = translation.gettext("Conversation close · %(course)s") % {
                "course": conversation.course.nom}
        _envoyer(participant, conversation, "messagerie/conversation_refusee",
                 "conversation_refusee", sujet, {}, None)


def acceptation_annulee(conversation, role, motif):
    """``role`` : la partie dont l'acceptation est tombee ; on previent l'autre."""
    autre = Role.EQUIPIER if role == Role.EQUIPE else Role.EQUIPE
    destinataire = _participant(conversation, autre)
    if destinataire is None or not destinataire_valide(destinataire):
        return
    with translation.override(destinataire.user.langue):
        sujet = translation.gettext("Proposition retirée · %(course)s") % {
            "course": conversation.course.nom}
    _envoyer(destinataire, conversation, "messagerie/acceptation_annulee",
             "acceptation_annulee", sujet,
             {"motif": motif, "nom_parti": _nom_ou_supprime(conversation, role,
                                                            destinataire.user.langue)}, None)


def message_en_attente_non_envoye(attente, code):
    user = attente.expediteur
    mails.envoyer(
        destinataire=user.email,
        sujet=f"Meet and Roll : {attente.course.nom}",
        gabarit="messagerie/message_en_attente_non_envoye",
        contexte={"course": attente.course, "code": code,
                  "lien_course": f"{settings.SITE_URL}/courses/{attente.course.uid}"},
        type="message_en_attente_non_envoye",
        langue=user.langue,
        utilisateur=user,
    )
