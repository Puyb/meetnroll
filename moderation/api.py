"""API de moderation : signalements (fiche 4.2), actions du proprietaire de course (4.3)."""
from ninja import Router

from meetnroll.api_outils import membre_verifie, session

from . import signalements
from .schemas import SignalementIn, SignalementOut

router = Router(tags=["moderation"])


@router.post("/moderation/signalements", response={200: SignalementOut, 201: SignalementOut},
             auth=session)
@membre_verifie
def signaler(request, donnees: SignalementIn):
    """Membre verifie ; doublon : 200 sans nouveau signalement ; cible invisible : 404."""
    signalement, cree = signalements.signaler(request.user, donnees.type_cible,
                                              donnees.id_cible, donnees.motif,
                                              donnees.commentaire)
    return (201 if cree else 200), {"id": signalement.pk, "cree": cree}
