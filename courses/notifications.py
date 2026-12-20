"""E-mails du cycle de vie d'une course (fiches 1.2 et 1.4), declenches par Course.save()."""
from django.conf import settings
from django.urls import reverse

import mails


def _lien_admin(course):
    return f"{settings.SITE_URL}{reverse('admin:courses_course_change', args=[course.pk])}"


def _contexte(course):
    return {
        "course": course,
        "proprietaire": course.proprietaire,
        "lien_admin": _lien_admin(course),
        "lien_public": f"{settings.SITE_URL}/courses/{course.uid}",
        "lien_gestion": f"{settings.SITE_URL}/mes-courses/{course.uid}",
    }


def _aux_admins(course, gabarit, type):
    contexte = _contexte(course)
    for adresse in settings.ADMIN_EMAILS:
        mails.envoyer(
            destinataire=adresse,
            sujet=f"Meet and Roll : {course.nom}",
            gabarit=gabarit,
            contexte=contexte,
            type=type,
            langue=settings.LANGUAGE_CODE,
        )


def course_nouvelle(course):
    """Une course attend l'activation de l'admin."""
    _aux_admins(course, "courses/course_nouvelle", "course_nouvelle")


def course_activee_office(course):
    """Course dupliquee par son proprietaire a partir d'une de ses courses deja activees."""
    _aux_admins(course, "courses/course_activee_office", "course_activee_office")


def course_activee_enduroller(course):
    """Course activee d'office parce qu'elle l'est deja dans enduroller (fiche 7.2)."""
    _aux_admins(course, "courses/course_activee_enduroller", "course_activee_office")


def course_creee_enduroller(course):
    """Le proprietaire existant est prevenu de la creation depuis enduroller (fiche 7.2)."""
    proprietaire = course.proprietaire
    mails.envoyer(
        destinataire=proprietaire.email, sujet=f"Meet and Roll : {course.nom}",
        gabarit="courses/course_creee_enduroller", contexte=_contexte(course),
        type="course_creee_enduroller", langue=proprietaire.langue, utilisateur=proprietaire)


def invitation_proprietaire(invitation):
    """Pas encore de compte : invitation a le creer, e-mail prerempli (fiche 7.2)."""
    from urllib.parse import quote

    course = invitation.course
    mails.envoyer(
        destinataire=invitation.email, sujet=f"Meet and Roll : {course.nom}",
        gabarit="courses/invitation_proprietaire",
        contexte={**_contexte(course), "invitation": invitation,
                  "lien_inscription": f"{settings.SITE_URL}/inscription?email="
                                      f"{quote(invitation.email)}&next=/mes-courses/{course.uid}"},
        type="invitation_proprietaire", langue=settings.LANGUAGE_CODE)


def course_activee(course):
    """Le proprietaire est prevenu de l'activation de sa course, dans sa langue."""
    proprietaire = course.proprietaire
    if proprietaire is None:
        return
    mails.envoyer(
        destinataire=proprietaire.email,
        sujet=f"Meet and Roll : {course.nom}",
        gabarit="courses/course_activee",
        contexte=_contexte(course),
        type="course_activee",
        langue=proprietaire.langue,
        utilisateur=proprietaire,
    )
