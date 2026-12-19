"""Choix des profils et des annonces (fiche 2.1). Les classes ordonnees exposent ``rang()``."""
from django.db import models
from django.utils.translation import gettext_lazy as _


class _Ordonne(models.TextChoices):
    @classmethod
    def rang(cls, valeur) -> int:
        """Position dans l'ordre de declaration (0 = le plus bas), pour le matchmaking."""
        return cls.values.index(valeur)


class Sexe(models.TextChoices):
    H = "H", _("Homme")
    F = "F", _("Femme")


class Pratique(models.TextChoices):
    LOISIR = "loisir", _("Loisir / randonnée")
    COURSE_LOISIR = "course_loisir", _("Course loisir")
    VITESSE = "vitesse", _("Vitesse")
    ENDURANCE = "endurance", _("Endurance")
    AUTRE = "autre", _("Autre")


class Niveau(_Ordonne):
    DEBUTANT = "debutant", _("Débutant")
    INTERMEDIAIRE = "intermediaire", _("Intermédiaire")
    CONFIRME = "confirme", _("Confirmé")
    COMPETITION = "competition", _("Compétition")


class Patins(models.TextChoices):
    """Patins d'un equipier. Coherent avec Categorie.patins (indifferent, en_ligne, quad)."""

    EN_LIGNE = "en_ligne", _("Roller en ligne")
    QUAD = "quad", _("Quad")
    LES_DEUX = "les_deux", _("Les deux")


class ExperienceEndurance(_Ordonne):
    AUCUNE = "aucune", _("Aucune")
    UNE_DEUX = "1_2", _("1 à 2 courses")
    PLUSIEURS = "plusieurs", _("Plusieurs")


class Objectif(_Ordonne):
    FUN = "fun", _("Le fun sans recherche de résultat")
    PERFORMANCE = "performance", _("Le plaisir d'une belle performance")
    CLASSEMENT = "classement", _("Le classement (« chaque tour compte »)")


class ParticipationsCourse(_Ordonne):
    AUCUNE = "aucune", _("Aucune")
    UNE_DEUX = "1_2", _("1 à 2")
    TROIS_PLUS = "3_plus", _("3 ou plus")


class SexeRecherche(models.TextChoices):
    INDIFFERENT = "indifferent", _("Indifférent")
    H = "H", _("Homme")
    F = "F", _("Femme")


class StatutAnnonce(models.TextChoices):
    ACTIVE = "active", _("Active")
    DESACTIVEE = "desactivee", _("Désactivée")
    POURVUE = "pourvue", _("Pourvue")
    EXPIREE = "expiree", _("Expirée")
    SUSPENDUE = "suspendue", _("Suspendue")


STATUTS_NON_CLOS = [StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE, StatutAnnonce.SUSPENDUE]
STATUTS_CLOS = [StatutAnnonce.POURVUE, StatutAnnonce.EXPIREE]
