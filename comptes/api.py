from ninja import Router

from meetnroll.api_outils import session

from .schemas import MoiIn, MoiOut, SanteOut
from .verification import email_verifie

router = Router(tags=["comptes"])


@router.get("/sante", response=SanteOut, auth=None)
def sante(request):
    return {"ok": True}


def _moi(user):
    return {
        "id": user.pk,
        "email": user.email,
        "email_verifie": email_verifie(user),
        "langue": user.langue,
        "est_admin": user.is_superuser,
    }


@router.get("/moi", response=MoiOut, auth=session)
def moi(request):
    return _moi(request.user)


@router.patch("/moi", response=MoiOut, auth=session)
def modifier_moi(request, donnees: MoiIn):
    """Langue des e-mails du compte (selecteur de langue, page « Mon compte »)."""
    request.user.langue = donnees.langue
    request.user.save(update_fields=["langue"])
    return _moi(request.user)
