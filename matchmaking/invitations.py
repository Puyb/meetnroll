"""Invitations a lancer une equipe en formation (fiche 6.3), ajoutees au digest. Seulement un
nombre : aucun pseudo ni aucune fiche des autres membres du groupe."""
from django.conf import settings
from django.db.models import Q

from annonces.choix import StatutAnnonce
from annonces.models import AnnonceEquipe, AnnonceEquipier

from .groupes import groupes_compatibles
from .models import InvitationFormation
from .services import courses_a_calculer


def annonces_concernees():
    """Annonces d'equipier actives et publiques sur des courses ouvertes."""
    return AnnonceEquipier.objects.filter(statut=StatutAnnonce.ACTIVE, publique=True,
                                          course__in=courses_a_calculer())


def _formation_existante(course, categorie_id, langue):
    """Une equipe en formation active et publique accepte deja ce groupe : l'equipier la recoit
    en suggestion, l'invitation ferait doublon."""
    return AnnonceEquipe.objects.filter(
        Q(categories=categorie_id) | Q(categories__isnull=True), course=course,
        statut=StatutAnnonce.ACTIVE, publique=True, en_formation=True,
        profil__langues_acceptees__contains=[langue]).exists()


def invitations_pour(user, cache=None):
    """Au plus une invitation par annonce : le plus grand groupe compatible qui la contient."""
    cache = {} if cache is None else cache
    retenues = []
    for annonce in annonces_concernees().filter(profil__user=user).select_related("course"):
        course = annonce.course
        if course.pk not in cache:
            cache[course.pk] = groupes_compatibles(course)
        deja = set(InvitationFormation.objects.filter(annonce_equipier=annonce)
                   .values_list("categorie_id", flat=True))
        for groupe in cache[course.pk]:  # tries du plus grand au plus petit
            if annonce.pk not in groupe.annonces_equipier_ids or groupe.categorie_id in deja:
                continue
            if _formation_existante(course, groupe.categorie_id, groupe.langue):
                continue
            categorie = course.categories.get(pk=groupe.categorie_id)
            retenues.append({
                "annonce": annonce, "categorie": categorie, "langue": groupe.langue,
                "autres": len(groupe.annonces_equipier_ids) - 1,
                "lien": (f"{settings.SITE_URL}/moi/annonces/equipier/{annonce.pk}"
                         f"/lancer-equipe?categorie={categorie.pk}"),
            })
            break
    return retenues


def enregistrer(invitations):
    InvitationFormation.objects.bulk_create(
        [InvitationFormation(annonce_equipier=i["annonce"], categorie=i["categorie"],
                             langue=i["langue"]) for i in invitations],
        ignore_conflicts=True)
