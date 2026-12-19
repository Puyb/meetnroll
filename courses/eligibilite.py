"""Eligibilite individuelle aux categories (fiche 2.2). Calcul de l'age partage avec 2.1."""
import calendar
import datetime


def age_a(date_naissance: datetime.date, date_reference: datetime.date) -> int:
    """Age en annees revolues. Ne le 29/02 : anniversaire le 28/02 les annees non bissextiles."""
    anniversaire = (date_naissance.month, date_naissance.day)
    if anniversaire == (2, 29) and not calendar.isleap(date_reference.year):
        anniversaire = (2, 28)
    age = date_reference.year - date_naissance.year
    if (date_reference.month, date_reference.day) < anniversaire:
        age -= 1
    return age
