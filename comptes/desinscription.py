"""Desinscription des digests en un clic (fiche 5.5, RFC 8058). Jeton signe, sans expiration."""
from django.conf import settings
from django.core import signing

SEL = "desinscription"


def jeton(user) -> str:
    return signing.dumps({"u": user.pk, "t": "digest"}, salt=SEL)


def lien_post(user) -> str:
    return f"{settings.SITE_URL}/api/v1/comptes/desinscription/{jeton(user)}"


def lien_page(user) -> str:
    return f"{settings.SITE_URL}/desinscription/{jeton(user)}"


def entetes(user) -> dict:
    return {"List-Unsubscribe": f"<{lien_post(user)}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}


def desinscrire(valeur) -> bool:
    """Met la frequence a « jamais » ; vrai meme si c'etait deja le cas, faux si jeton invalide."""
    from .models import User

    try:
        donnees = signing.loads(valeur, salt=SEL)
    except signing.BadSignature:
        return False
    if not isinstance(donnees, dict) or donnees.get("t") != "digest":
        return False
    User.objects.filter(pk=donnees.get("u")).update(
        frequence_suggestions=User.Frequence.JAMAIS)
    return True
