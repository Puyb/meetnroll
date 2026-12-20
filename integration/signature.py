"""Liens signes entre Meet and Roll et enduroller (fiche 7.1).

HMAC (django.core.signing) avec le secret partage, un sel par usage et une duree de validite.
Le jeton est signe, pas chiffre : il ne contient que des identifiants, jamais de donnee
personnelle sensible ni de secret. Le meme code existe cote enduroller
(inscriptions/meetnroll.py) ; integration/vecteurs_signature.json est copie a l'identique
dans les deux depots.
"""
import datetime

from django.conf import settings
from django.core import signing

VERSION = 1
DUREES = {
    "prefill-equipe": datetime.timedelta(days=30),
    "transfert-equipier": datetime.timedelta(days=14),
}


class JetonInvalide(Exception):
    """Jeton altere, expire, d'un autre usage ou d'une version inconnue."""

    code = "jeton_invalide"


class JetonExpire(JetonInvalide):
    code = "jeton_expire"


def _sel(usage):
    if usage not in DUREES:
        raise ValueError(f"usage inconnu : {usage}")
    return f"meetnroll.{usage}"


def signer(usage: str, payload: dict, secret: str | None = None) -> str:
    return signing.dumps({"v": VERSION, **payload}, key=secret or settings.INTEGRATION_SECRET,
                         salt=_sel(usage), compress=True)


def verifier(usage: str, jeton: str, secret: str | None = None,
             anciens: list[str] | None = None) -> dict:
    """Payload du jeton ; JetonInvalide sinon. Les secrets anciens permettent la rotation."""
    try:
        donnees = signing.loads(
            jeton, key=secret or settings.INTEGRATION_SECRET,
            fallback_keys=settings.INTEGRATION_SECRET_ANCIENS if anciens is None else anciens,
            salt=_sel(usage), max_age=DUREES[usage])
    except signing.SignatureExpired as erreur:
        raise JetonExpire(str(erreur)) from erreur
    except signing.BadSignature as erreur:
        raise JetonInvalide(str(erreur)) from erreur
    if not isinstance(donnees, dict) or donnees.get("v") != VERSION:
        raise JetonInvalide("version")
    return donnees
