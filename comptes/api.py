from django.conf import settings
from ninja import Router

from meetnroll.api_outils import session

from .schemas import MoiOut, SanteOut
from .verification import email_verifie

router = Router(tags=["comptes"])


@router.get("/sante", response=SanteOut, auth=None)
def sante(request):
    return {"ok": True}


@router.get("/moi", response=MoiOut, auth=session)
def moi(request):
    user = request.user
    return {
        "id": user.pk,
        "email": user.email,
        "email_verifie": email_verifie(user),
        "langue": getattr(user, "langue", settings.LANGUAGE_CODE),
        "est_admin": user.is_superuser,
    }
