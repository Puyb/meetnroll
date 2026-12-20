"""Signalements (fiche 4.2) : un par compte et par cible, suspension automatique d'une annonce
apres MODERATION_SEUIL_SUSPENSION_AUTO auteurs distincts."""
import datetime

from django.apps import apps
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone

import mails
from annonces.acces import peut_voir_annonce
from annonces.choix import StatutAnnonce
from meetnroll.api_outils import Conflit

from .models import CIBLES, Signalement, Suspension
from .suspensions import aux_admins, suspendre_annonce


def _cible(type_, id_):
    app, modele = CIBLES[type_]
    objet = apps.get_model(app, modele).objects.filter(pk=id_).first()
    if objet is None:
        raise Http404
    return objet


def _verifier(user, type_, objet):
    """Cible visible pour l'utilisateur (sinon 404) et jamais la sienne."""
    if type_.startswith("annonce"):
        if not peut_voir_annonce(user, objet):
            raise Http404
        if objet.auteur.pk == user.pk:
            raise Conflit("propre_contenu", "On ne signale pas son propre contenu.")
        return objet.course
    if type_ == "message":
        participants = objet.conversation.participants
        if not participants.filter(user=user).exists():
            raise Http404
        if objet.auteur_id == user.pk:
            raise Conflit("propre_contenu", "On ne signale pas son propre contenu.")
        return objet.conversation.course
    proprietaire = objet.user if type_ == "profil_equipier" else objet.responsable
    if proprietaire.pk == user.pk:
        raise Conflit("propre_contenu", "On ne signale pas son propre contenu.")
    if not any(peut_voir_annonce(user, a) for a in objet.annonces.select_related("course")):
        raise Http404
    return None


def signaler(user, type_, id_, motif, commentaire="") -> tuple[Signalement, bool]:
    """-> (signalement, cree). Un doublon renvoie le signalement existant."""
    objet = _cible(type_, id_)
    course = _verifier(user, type_, objet)
    contenu = ContentType.objects.get_for_model(objet)
    existant = Signalement.objects.filter(auteur=user, cible_type=contenu,
                                          cible_id=objet.pk).first()
    if existant is not None:
        return existant, False
    try:
        with transaction.atomic():
            signalement = Signalement.objects.create(
                auteur=user, cible_type=contenu, cible_id=objet.pk, course=course,
                motif=motif, commentaire=(commentaire or "")[:1000])
    except IntegrityError:
        return Signalement.objects.get(auteur=user, cible_type=contenu, cible_id=objet.pk), False
    if type_.startswith("annonce"):
        transaction.on_commit(lambda: apres_signalement_annonce(objet, signalement))
    return signalement, True


def _signalements_comptes(annonce):
    """Signalements actifs, posterieurs a la derniere suspension levee."""
    contenu = ContentType.objects.get_for_model(annonce)
    qs = Signalement.objects.filter(cible_type=contenu, cible_id=annonce.pk,
                                    statut__in=Signalement.ACTIFS)
    derniere_levee = (Suspension.objects.de(annonce).filter(levee_le__isnull=False)
                      .order_by("-levee_le").values_list("levee_le", flat=True).first())
    if derniere_levee:
        qs = qs.filter(cree_le__gt=derniere_levee)
    return qs


@transaction.atomic
def apres_signalement_annonce(annonce, signalement):
    annonce = type(annonce).objects.select_for_update().select_related("course").get(
        pk=annonce.pk)
    _prevenir_proprietaire(annonce, signalement)
    if annonce.statut == StatutAnnonce.SUSPENDUE:
        return
    auteurs = _signalements_comptes(annonce).values("auteur").distinct().count()
    if auteurs >= settings.MODERATION_SEUIL_SUSPENSION_AUTO and annonce.statut in (
            StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE):
        suspension = suspendre_annonce(annonce, origine=Suspension.Origine.AUTO,
                                       notifier=False)
        _auto_notifications(annonce, suspension)


def _prevenir_proprietaire(annonce, signalement):
    """Des le premier signalement, au plus un e-mail par annonce et par 24 h."""
    proprietaire = annonce.course.proprietaire
    if proprietaire is None:
        return
    contenu = ContentType.objects.get_for_model(annonce)
    recents = Signalement.objects.filter(
        cible_type=contenu, cible_id=annonce.pk,
        cree_le__gte=timezone.now() - datetime.timedelta(hours=24),
    ).exclude(pk=signalement.pk)
    if recents.exists():
        return
    mails.envoyer(
        destinataire=proprietaire.email, sujet=f"Meet and Roll : {annonce.course.nom}",
        gabarit="moderation/annonce_signalee",
        contexte={"annonce": annonce, "course": annonce.course,
                  "motif": signalement.get_motif_display(),
                  "lien_moderation":
                      f"{settings.SITE_URL}/mes-courses/{annonce.course.uid}/moderation"},
        type="annonce_signalee", langue=proprietaire.langue, utilisateur=proprietaire)


def _auto_notifications(annonce, suspension):
    from .suspensions import _a_l_auteur

    _a_l_auteur(annonce, suspension, "annonce_suspendue", "annonce_suspendue")
    aux_admins(annonce, suspension, "suspension_auto_admin", "suspension_auto_admin")
    proprietaire = annonce.course.proprietaire
    if proprietaire is not None:
        mails.envoyer(
            destinataire=proprietaire.email, sujet=f"Meet and Roll : {annonce.course.nom}",
            gabarit="moderation/suspension_auto_proprietaire",
            contexte={"annonce": annonce, "course": annonce.course,
                      "lien_moderation":
                          f"{settings.SITE_URL}/mes-courses/{annonce.course.uid}/moderation"},
            type="suspension_auto_proprietaire", langue=proprietaire.langue,
            utilisateur=proprietaire)
