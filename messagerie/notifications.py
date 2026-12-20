"""E-mails de la messagerie. Les notifications de messages et de decisions arrivent avec la
fiche 3.3 ; ici, seulement le message en attente qui n'a pas pu partir (fiche 3.1)."""
from django.conf import settings

import mails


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
