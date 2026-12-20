"""Transfert d'un equipier vers enduroller (fiche 7.5), cote Meet and Roll."""
import datetime

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import override

from meetnroll.api_outils import Conflit
from messagerie.models import Role, Source, StatutConversation

from .actif import integration_active
from .models import TransfertEquipier
from .signature import signer

DUREE = datetime.timedelta(days=14)


def transfert_possible(conversation, role) -> bool:
    return (integration_active() and bool(conversation.course.enduroller_key)
            and conversation.statut == StatutConversation.CONCLUE and role == Role.EQUIPIER
            and conversation.profil_equipier_id is not None)


def transfert_en_cours(conversation):
    for transfert in conversation.transferts.order_by("-pk"):
        if transfert.etat == "actif":
            return transfert
    return None


def lien_enduroller(transfert):
    conversation = transfert.conversation
    payload = {"course": conversation.course.enduroller_key, "reference": transfert.reference}
    annonce = conversation.annonce_equipe
    if annonce is not None and annonce.enduroller_equipe:
        payload["equipe"] = annonce.enduroller_equipe
    jeton = signer("transfert-equipier", payload)
    return (f"{settings.ENDUROLLER_URL.rstrip('/')}/{conversation.course.enduroller_key}"
            f"/meetnroll/equipier/?jeton={jeton}")


@transaction.atomic
def creer(user, conversation, nom, prenom, consentement) -> TransfertEquipier:
    from messagerie.services import envoyer_message

    role = conversation.participants.get(user=user).role
    if not transfert_possible(conversation, role):
        raise Conflit("transfert_impossible", _("Le transfert n'est pas possible ici."))
    if not consentement:
        raise Conflit("consentement_requis", _("Votre accord est nécessaire."), statut=400)
    nom, prenom = (nom or "").strip()[:100], (prenom or "").strip()[:100]
    if not nom or not prenom:
        raise Conflit("nom_requis", _("Le nom et le prénom sont obligatoires."), statut=400)
    if transfert_en_cours(conversation):
        raise Conflit("transfert_existant", _("Un transfert est déjà en cours."))
    maintenant = timezone.now()
    transfert = TransfertEquipier.objects.create(
        conversation=conversation, profil_equipier=conversation.profil_equipier, nom=nom,
        prenom=prenom, consentement_le=maintenant, expire_le=maintenant + DUREE)
    # Message automatique, notifie comme tout message : lien vers enduroller pour l'equipe.
    pseudo = conversation.profil_equipier.pseudo
    responsable = conversation.participants.get(role=Role.EQUIPE).user
    with override(responsable.langue):
        corps = _("%(pseudo)s a transmis ses informations : ajoutez %(pseudo)s à votre équipe "
                  "sur enduroller : %(lien)s") % {"pseudo": pseudo,
                                                   "lien": lien_enduroller(transfert)}
    envoyer_message(user, conversation, corps, source=Source.AUTO)
    return transfert


def revoquer(user, conversation):
    transfert = transfert_en_cours(conversation)
    if transfert is None or conversation.participants.get(user=user).role != Role.EQUIPIER:
        raise Conflit("aucun_transfert", _("Aucun transfert en cours."))
    transfert.revoque_le = timezone.now()
    transfert.save(update_fields=["revoque_le"])
    return transfert


@transaction.atomic
def consommer(reference):
    """Lecture par enduroller : (statut HTTP, donnees). Usage unique."""
    transfert = (TransfertEquipier.objects.select_for_update()
                 .select_related("profil_equipier", "conversation__course")
                 .filter(reference=reference).first())
    if transfert is None:
        return 404, None
    if transfert.etat != "actif":
        return 410, None
    transfert.consomme_le = timezone.now()
    transfert.save(update_fields=["consomme_le"])
    profil = transfert.profil_equipier
    return 200, {"nom": transfert.nom, "prenom": transfert.prenom, "sexe": profil.sexe,
                 "date_de_naissance": profil.date_naissance,
                 "course": transfert.conversation.course.enduroller_key}
