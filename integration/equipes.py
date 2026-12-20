"""Mise a jour d'une annonce d'equipe quand l'equipe change sur enduroller (fiche 7.6)."""
from django.conf import settings
from django.db import transaction

import mails
from annonces.choix import StatutAnnonce
from annonces.models import AnnonceEquipe


def annonce_liee(cle, numero):
    return (AnnonceEquipe.objects.select_for_update()
            .filter(course__enduroller_key=cle, enduroller_equipe=str(numero),
                    statut__in=[StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE])
            .select_related("course", "profil__responsable").order_by("-cree_le").first())


@transaction.atomic
def mettre_a_jour(cle, numero, nombre, composition_h, composition_f):
    """None si aucune annonce liee (404 silencieux), sinon l'annonce mise a jour.

    places = max(0, places_au_lien - (nombre - nombre_au_lien)) ; a 0, l'annonce passe
    « pourvue » et le gerant est prevenu (il peut la rouvrir)."""
    annonce = annonce_liee(cle, numero)
    if annonce is None:
        return None
    annonce.composition_h, annonce.composition_f = composition_h, composition_f
    champs = ["composition_h", "composition_f", "modifie_le"]
    pourvue = False
    if annonce.enduroller_places_au_lien is not None and \
            annonce.enduroller_nombre_au_lien is not None:
        places = max(0, annonce.enduroller_places_au_lien
                     - (nombre - annonce.enduroller_nombre_au_lien))
        if places == 0:
            annonce.statut = StatutAnnonce.POURVUE
            champs.append("statut")
            pourvue = True
        else:
            annonce.places = places
            champs.append("places")
    annonce.save(update_fields=champs)
    if pourvue:
        transaction.on_commit(lambda: _prevenir(annonce))
    from matchmaking.services import notifier_changement

    notifier_changement(annonce)
    return annonce


def _prevenir(annonce):
    responsable = annonce.profil.responsable
    mails.envoyer(
        destinataire=responsable.email, utilisateur=responsable, langue=responsable.langue,
        sujet=f"Meet and Roll : {annonce.course.nom}", gabarit="integration/annonce_pourvue",
        type="annonce_pourvue_enduroller",
        contexte={"annonce": annonce, "course": annonce.course,
                  "lien_espace": f"{settings.SITE_URL}/moi/annonces"})
