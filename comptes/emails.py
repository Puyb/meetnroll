"""Normalisation des adresses e-mail (comparaison de l'expediteur en 3.4, bannissement en 4.3)."""

DOMAINES_GMAIL = {"gmail.com", "googlemail.com"}


def normaliser_email(adresse: str) -> str:
    """Minuscules, espaces retires, sous-adressage (+suffixe) retire ; pour Gmail, points de la
    partie locale retires et domaine ramene a gmail.com."""
    adresse = "".join((adresse or "").split()).lower()
    if "@" not in adresse:
        return adresse
    locale, domaine = adresse.rsplit("@", 1)
    locale = locale.split("+", 1)[0]
    if domaine in DOMAINES_GMAIL:
        locale, domaine = locale.replace(".", ""), "gmail.com"
    return f"{locale}@{domaine}"


def masquer_email(adresse: str) -> str:
    """« jean.dupont@gmail.com » -> « j***@gmail.com »."""
    locale, _, domaine = (adresse or "").partition("@")
    return f"{locale[:1]}***@{domaine}" if domaine else "***"
