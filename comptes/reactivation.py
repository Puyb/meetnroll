"""« Mon adresse fonctionne de nouveau » (fiche 3.5) : un code est envoye a l'adresse
suspendue ; la suspension n'est levee que s'il est saisi."""
import hmac
import secrets
import time

from django.conf import settings

import mails
from mails.models import AdresseSuspendue

CLE = "mnr_reactivation_adresse"
VALIDITE = 15 * 60
ESSAIS = 5


def envoyer_code(request):
    code = f"{secrets.randbelow(1_000_000):06d}"
    request.session[CLE] = {"code": code, "expire": time.time() + VALIDITE, "essais": 0}
    user = request.user
    mails.envoyer(destinataire=user.email, sujet="Meet and Roll", gabarit="compte/reactivation",
                  contexte={"code": code, "SITE_URL": settings.SITE_URL},
                  type="reactivation_adresse", langue=user.langue, utilisateur=user)


def confirmer(request, code) -> bool:
    etat = request.session.get(CLE)
    if not etat or etat["expire"] < time.time() or etat["essais"] >= ESSAIS:
        request.session.pop(CLE, None)
        return False
    if not hmac.compare_digest(str(code).strip(), etat["code"]):
        etat["essais"] += 1
        request.session[CLE] = etat
        return False
    request.session.pop(CLE, None)
    AdresseSuspendue.lever(request.user.email)
    return True
