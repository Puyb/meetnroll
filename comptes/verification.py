from django.apps import apps


def email_verifie(user) -> bool:
    """Vrai si l'adresse principale du compte a ete verifiee (allauth, fiche 0.2)."""
    if not user.is_authenticated or not apps.is_installed("allauth.account"):
        return False
    from allauth.account.models import EmailAddress

    return EmailAddress.objects.filter(user=user, email__iexact=user.email, verified=True).exists()


def est_banni(user) -> bool:
    """Compte banni par l'admin (champ ``banni_le`` ajoute par la fiche 4.3)."""
    return getattr(user, "banni_le", None) is not None
