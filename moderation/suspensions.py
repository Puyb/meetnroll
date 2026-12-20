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
