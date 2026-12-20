"""API des profils (fiche 2.3) ; les annonces suivent (2.4 et suivantes)."""
from django.conf import settings
from django.shortcuts import get_object_or_404
from ninja import File, Router
from ninja.files import UploadedFile

from meetnroll.api_outils import erreurs_en_422, membre_verifie, session
from meetnroll.images import remplacer_image, supprimer_image

from . import services
from .choix import (
    ExperienceEndurance,
    Niveau,
    Objectif,
    ParticipationsCourse,
    Patins,
    Pratique,
    Sexe,
    SexeRecherche,
)
from .models import ProfilEquipe, ProfilEquipier
from .schemas import (
    EquipeProprietaire,
    EquipierProprietaire,
    ProfilEquipeIn,
    ProfilEquipierIn,
    ReferentielsOut,
)

router = Router(tags=["annonces"])

LANGUES_FREQUENTES = 7  # fr, en, de, it, nl, es, pt en tete de LANGUES_PROPOSEES


def _choix(classe):
    return [{"valeur": valeur, "libelle": str(libelle)} for valeur, libelle in classe.choices]


@router.get("/referentiels", response=ReferentielsOut)
def referentiels(request):
    """Listes de choix et libelles, dans la langue de la requete."""
    return {
        "langues": settings.LANGUES_PROPOSEES,
        "langues_frequentes": LANGUES_FREQUENTES,
        "sexes": _choix(Sexe),
        "pratiques": _choix(Pratique),
        "niveaux": _choix(Niveau),
        "patins": _choix(Patins),
        "experiences": _choix(ExperienceEndurance),
        "objectifs": _choix(Objectif),
        "participations": _choix(ParticipationsCourse),
        "sexes_recherches": _choix(SexeRecherche),
    }


# --- Mon profil d'equipier ---

def _mon_profil(request) -> ProfilEquipier:
    return get_object_or_404(ProfilEquipier, user=request.user)


@router.get("/moi/profil-equipier", response=EquipierProprietaire, auth=session)
@membre_verifie
def lire_profil_equipier(request):
    return _mon_profil(request)


@router.post("/moi/profil-equipier", response={201: EquipierProprietaire}, auth=session)
@membre_verifie
def creer_profil_equipier(request, donnees: ProfilEquipierIn):
    with erreurs_en_422():
        profil = services.creer_profil_equipier(request.user, **donnees.dict())
    return 201, profil


@router.put("/moi/profil-equipier", response=EquipierProprietaire, auth=session)
@membre_verifie
def modifier_profil_equipier(request, donnees: ProfilEquipierIn):
    profil = _mon_profil(request)
    with erreurs_en_422():
        return services.modifier_profil_equipier(profil, **donnees.dict())


@router.post("/moi/profil-equipier/photo", response=EquipierProprietaire, auth=session)
@membre_verifie
def envoyer_photo(request, photo: File[UploadedFile]):
    profil = _mon_profil(request)
    with erreurs_en_422():
        return remplacer_image(profil, "photo", photo, champ_erreur="photo")


@router.delete("/moi/profil-equipier/photo", response={204: None}, auth=session)
@membre_verifie
def supprimer_photo(request):
    supprimer_image(_mon_profil(request), "photo")
    return 204, None


# --- Mes profils d'equipe ---

def _mon_equipe(request, id) -> ProfilEquipe:
    return get_object_or_404(ProfilEquipe, pk=id, responsable=request.user)


@router.get("/moi/equipes", response=list[EquipeProprietaire], auth=session)
@membre_verifie
def mes_equipes(request):
    return list(ProfilEquipe.objects.filter(responsable=request.user).order_by("nom"))


@router.post("/moi/equipes", response={201: EquipeProprietaire}, auth=session)
@membre_verifie
def creer_equipe(request, donnees: ProfilEquipeIn):
    with erreurs_en_422():
        return 201, services.creer_profil_equipe(request.user, **donnees.dict())


@router.get("/moi/equipes/{id}", response=EquipeProprietaire, auth=session)
@membre_verifie
def lire_equipe(request, id: int):
    return _mon_equipe(request, id)


@router.put("/moi/equipes/{id}", response=EquipeProprietaire, auth=session)
@membre_verifie
def modifier_equipe(request, id: int, donnees: ProfilEquipeIn):
    profil = _mon_equipe(request, id)
    with erreurs_en_422():
        return services.modifier_profil_equipe(profil, **donnees.dict())


@router.delete("/moi/equipes/{id}", response={204: None}, auth=session)
@membre_verifie
def supprimer_equipe(request, id: int):
    """Supprime aussi les annonces de l'equipe (cascade)."""
    _mon_equipe(request, id).delete()
    return 204, None


@router.post("/moi/equipes/{id}/logo", response=EquipeProprietaire, auth=session)
@membre_verifie
def envoyer_logo_equipe(request, id: int, logo: File[UploadedFile]):
    profil = _mon_equipe(request, id)
    with erreurs_en_422():
        return remplacer_image(profil, "logo", logo, champ_erreur="logo")


@router.delete("/moi/equipes/{id}/logo", response={204: None}, auth=session)
@membre_verifie
def supprimer_logo_equipe(request, id: int):
    supprimer_image(_mon_equipe(request, id), "logo")
    return 204, None
