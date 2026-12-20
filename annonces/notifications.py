"""E-mails des annonces (fiche 2.4 ; rappels d'actualite en 2.8)."""
from django.conf import settings

import mails


def liens_annonce(annonce):
    type_ = "equipier" if annonce._meta.model_name == "annonceequipier" else "equipe"
    base = f"{settings.SITE_URL}"
    return {
        "lien_fiche": f"{base}/courses/{annonce.course.uid}/{type_}s/{annonce.pk}",
        "lien_modifier": f"{base}/moi/annonces/{type_}/{annonce.pk}",
        "lien_espace": f"{base}/moi/annonces",
        "type_annonce": type_,
    }


def annonce_creee(annonce):
    auteur = annonce.auteur
    mails.envoyer(
        destinataire=auteur.email,
        sujet=f"Meet and Roll : {annonce.course.nom}",
        gabarit="annonces/annonce_creee",
        contexte={"annonce": annonce, "course": annonce.course,
                  "categories": list(annonce.categories.order_by("ordre", "nom")),
                  **liens_annonce(annonce)},
        type="annonce_creee",
        langue=auteur.langue,
        utilisateur=auteur,
    )
