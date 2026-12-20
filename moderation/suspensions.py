"""Suspension des annonces (fiches 4.2 et 4.3) : trace dans Suspension, e-mails a l'auteur de
l'annonce (sans jamais citer qui a signale ni le proprietaire) et a l'admin."""
from django.conf import settings
from django.db import transaction
from django.urls import reverse

import mails

from .models import Suspension


def _lien_admin(annonce):
    meta = annonce._meta
    return (f"{settings.SITE_URL}"
            f"{reverse(f'admin:{meta.app_label}_{meta.model_name}_change', args=[annonce.pk])}")


def _contexte(annonce, suspension):
    return {
        "annonce": annonce, "course": annonce.course, "suspension": suspension,
        "contact": settings.ADMIN_EMAILS[0] if settings.ADMIN_EMAILS else "",
        "lien_admin": _lien_admin(annonce),
        "lien_espace": f"{settings.SITE_URL}/moi/annonces",
        "lien_moderation": f"{settings.SITE_URL}/mes-courses/{annonce.course.uid}/moderation",
    }


def _a_l_auteur(annonce, suspension, gabarit, type_):
    auteur = annonce.auteur
    mails.envoyer(destinataire=auteur.email, sujet=f"Meet and Roll : {annonce.course.nom}",
                  gabarit=f"moderation/{gabarit}", contexte=_contexte(annonce, suspension),
                  type=type_, langue=auteur.langue, utilisateur=auteur)


def aux_admins(annonce, suspension, gabarit, type_):
    for adresse in settings.ADMIN_EMAILS:
        mails.envoyer(destinataire=adresse, sujet=f"Meet and Roll : {annonce.course.nom}",
                      gabarit=f"moderation/{gabarit}", contexte=_contexte(annonce, suspension),
                      type=type_, langue=settings.LANGUAGE_CODE)


@transaction.atomic
def suspendre_annonce(annonce, origine, auteur=None, motif="", notifier=True) -> Suspension:
    """L'annonce disparait des listes, des fiches publiques et des suggestions ; une nouvelle
    conversation qui s'appuie sur elle est refusee (annonce_suspendue)."""
    annonce.suspendre(par=auteur, motif=motif)
    suspension = Suspension.objects.create(annonce=annonce, course=annonce.course,
                                           origine=origine, auteur=auteur, motif=motif)
    if notifier:
        _a_l_auteur(annonce, suspension, "annonce_suspendue", "annonce_suspendue")
        aux_admins(annonce, suspension, "suspension_admin", "suspension_admin")
    return suspension


def peut_reviser(user, suspension) -> bool:
    """Admin : toujours ; proprietaire de la course : sauf une suspension d'origine admin."""
    if user.is_superuser:
        return True
    return (suspension.origine != Suspension.Origine.ADMIN
            and suspension.course.proprietaire_id == user.pk)


def suspension_active(annonce):
    return Suspension.objects.de(annonce).actives().first()


@transaction.atomic
def lever_suspension(annonce, par, note="") -> Suspension:
    """L'annonce redevient active, ou expiree si les inscriptions ont ferme entre-temps."""
    from django.utils import timezone

    from annonces.choix import StatutAnnonce

    suspension = suspension_active(annonce)
    annonce = type(annonce).objects.select_for_update().select_related("course").get(
        pk=annonce.pk)
    annonce.lever_suspension()
    if not annonce.course.inscriptions_ouvertes:
        type(annonce).objects.filter(pk=annonce.pk).update(statut=StatutAnnonce.EXPIREE)
        annonce.statut = StatutAnnonce.EXPIREE
    if suspension is not None:
        suspension.levee_le = timezone.now()
        suspension.levee_par = par
        suspension.note_levee = note
        suspension.save(update_fields=["levee_le", "levee_par", "note_levee"])
        _a_l_auteur(annonce, suspension, "suspension_levee", "suspension_levee")
        if not par.is_superuser:
            aux_admins(annonce, suspension, "revision_admin", "suspension_levee_admin")
    return suspension


@transaction.atomic
def maintenir_suspension(annonce, par, note) -> Suspension:
    """La suspension sort de « a examiner » ; la note interne n'est pas transmise."""
    from django.utils import timezone

    suspension = suspension_active(annonce)
    suspension.maintenue_le = timezone.now()
    suspension.maintenue_par = par
    suspension.note_maintien = note
    suspension.save(update_fields=["maintenue_le", "maintenue_par", "note_maintien"])
    _a_l_auteur(annonce, suspension, "suspension_maintenue", "suspension_maintenue")
    if not par.is_superuser:
        aux_admins(annonce, suspension, "revision_admin", "suspension_maintenue_admin")
    return suspension
