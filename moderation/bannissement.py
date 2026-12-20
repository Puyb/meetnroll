"""Bannissement d'un compte par l'admin (fiche 4.3) et liste des adresses bannies (empreintes
HMAC avec BANNISSEMENT_CLE, distincte de SECRET_KEY : une rotation de SECRET_KEY ne vide pas
la liste)."""
import hashlib
import hmac

from django.conf import settings
from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils import timezone

import mails
from comptes.emails import normaliser_email

from .models import AdresseBannie, Suspension

__all__ = ["normaliser_email", "empreinte", "est_bannie", "bannir", "debannir"]


def empreinte(adresse: str) -> str:
    cle = (settings.BANNISSEMENT_CLE or "").encode()
    return hmac.new(cle, normaliser_email(adresse).encode(), hashlib.sha256).hexdigest()


def est_bannie(adresse: str) -> bool:
    return bool(adresse) and AdresseBannie.objects.filter(empreinte=empreinte(adresse)).exists()


def _fermer_sessions(user):
    for session in Session.objects.filter(expire_date__gte=timezone.now()).iterator():
        if str(session.get_decoded().get("_auth_user_id")) == str(user.pk):
            session.delete()


@transaction.atomic
def bannir(user, par, motif):
    """Connexion impossible, sessions fermees, annonces suspendues, jetons revoques, e-mail
    d'information, empreinte ajoutee a la liste."""
    from annonces.choix import StatutAnnonce
    from annonces.models import AnnonceEquipe, AnnonceEquipier
    from messagerie.models import ParticipantConversation

    from .suspensions import suspendre_annonce

    # E-mail envoye avant le bannissement (ensuite, plus rien ne part vers ce compte).
    mails.envoyer(destinataire=user.email, sujet="Meet and Roll",
                  gabarit="moderation/compte_banni",
                  contexte={"motif": motif,
                            "contact": settings.ADMIN_EMAILS[0] if settings.ADMIN_EMAILS
                            else ""},
                  type="bannissement", langue=user.langue, utilisateur=user)
    user.banni_le = timezone.now()
    user.motif_bannissement = motif
    user.banni_par = par
    user.is_active = False
    user.save(update_fields=["banni_le", "motif_bannissement", "banni_par", "is_active"])
    _fermer_sessions(user)
    for modele, chemin in ((AnnonceEquipier, "profil__user"),
                           (AnnonceEquipe, "profil__responsable")):
        for annonce in modele.objects.filter(**{chemin: user}, statut__in=[
                StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE]).select_related("course"):
            suspendre_annonce(annonce, Suspension.Origine.ADMIN, auteur=par,
                              motif="compte banni", notifier=False)
    for participant in ParticipantConversation.objects.filter(user=user):
        participant.revoquer_jeton()
    AdresseBannie.objects.get_or_create(empreinte=empreinte(user.email),
                                        defaults={"banni_par": par, "motif": motif})


@transaction.atomic
def debannir(user):
    """Retablit l'acces et les jetons ; les annonces restent suspendues (au cas par cas)."""
    from messagerie.models import ParticipantConversation

    user.banni_le = None
    user.motif_bannissement = ""
    user.banni_par = None
    user.is_active = True
    user.save(update_fields=["banni_le", "motif_bannissement", "banni_par", "is_active"])
    ParticipantConversation.objects.filter(user=user).update(jeton_revoque_le=None)
    AdresseBannie.objects.filter(empreinte=empreinte(user.email)).delete()
