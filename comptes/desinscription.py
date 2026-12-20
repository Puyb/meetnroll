"""Desinscription en un clic (RFC 8058) : digests (fiche 5.5) et e-mails « la nouvelle edition
est en ligne » (fiche 8.4). Jeton signe, sans expiration, d'un type par categorie d'e-mails."""
from django.conf import settings
from django.core import signing

SEL = "desinscription"
TYPES = ("digest", "retour_course")


def jeton(user, type_="digest") -> str:
    return signing.dumps({"u": user.pk, "t": type_}, salt=SEL)


def lien_post(user, type_="digest") -> str:
    return f"{settings.SITE_URL}/api/v1/comptes/desinscription/{jeton(user, type_)}"


def lien_page(user, type_="digest") -> str:
    return f"{settings.SITE_URL}/desinscription/{jeton(user, type_)}"


def entetes(user, type_="digest") -> dict:
    return {"List-Unsubscribe": f"<{lien_post(user, type_)}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}


def desinscrire(valeur) -> bool:
    """Coupe la categorie d'e-mails du jeton ; vrai meme si c'etait deja le cas, faux si le
    jeton est invalide."""
    from .models import User

    try:
        donnees = signing.loads(valeur, salt=SEL)
    except signing.BadSignature:
        return False
    if not isinstance(donnees, dict) or donnees.get("t") not in TYPES:
        return False
    utilisateurs = User.objects.filter(pk=donnees.get("u"))
    if donnees["t"] == "digest":
        utilisateurs.update(frequence_suggestions=User.Frequence.JAMAIS)
    else:
        utilisateurs.update(emails_retour_course=False)
    return True
