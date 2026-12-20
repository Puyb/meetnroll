"""Creation et modification des profils et des annonces (fiches 2.3 et 2.4).

Les fonctions levent une ValidationError de Django par champ (422 dans l'API) ou un Conflit
(409).
"""
from django.db import transaction

from meetnroll.api_outils import Conflit

from .models import ProfilEquipe, ProfilEquipier


def _enregistrer(objet, champs):
    for nom, valeur in champs.items():
        setattr(objet, nom, valeur)
    objet.full_clean()
    objet.save()
    return objet


@transaction.atomic
def creer_profil_equipier(user, **champs) -> ProfilEquipier:
    if ProfilEquipier.objects.filter(user=user).exists():
        raise Conflit("profil_existant", "Vous avez déjà un profil d'équipier")
    return _enregistrer(ProfilEquipier(user=user), champs)


@transaction.atomic
def modifier_profil_equipier(profil, **champs) -> ProfilEquipier:
    return _enregistrer(profil, champs)


@transaction.atomic
def creer_profil_equipe(responsable, **champs) -> ProfilEquipe:
    return _enregistrer(ProfilEquipe(responsable=responsable), champs)


@transaction.atomic
def modifier_profil_equipe(profil, **champs) -> ProfilEquipe:
    return _enregistrer(profil, champs)
