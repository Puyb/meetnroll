"""API des profils (fiche 2.3) et des annonces (2.4 et suivantes)."""
from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404
from ninja import File, Query, Router
from ninja.files import UploadedFile

from courses.models import Course
from meetnroll.api_outils import erreurs_en_422, membre_verifie, session
from meetnroll.images import remplacer_image, supprimer_image

from . import listes, services
from .acces import est_auteur, peut_voir_annonce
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
from .models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier
from .schemas import (
    AnnonceEquipeCreationIn,
    AnnonceEquipeFiche,
    AnnonceEquipeIn,
    AnnonceEquipeProprietaire,
    AnnonceEquipierFiche,
    AnnonceEquipierProprietaire,
    AnnonceIn,
    EquipeProprietaire,
    EquipierProprietaire,
    FiltresEquipes,
    FiltresEquipiers,
    PageAnnoncesEquipes,
    PageAnnoncesEquipiers,
    PreremplissageOut,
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


# --- Annonces : creation, modification, preremplissage (fiche 2.4) ---

def _course_visible(uid) -> Course:
    return get_object_or_404(Course.objects.visibles(), uid=uid)


def _champs(donnees, *exclus):
    return donnees.dict(exclude={"turnstile_token", *exclus})


def _avec_relations(modele, pk):
    return modele.objects.select_related("course", "profil").prefetch_related(
        "categories", "course__categories").get(pk=pk)


@router.get("/courses/{uid}/annonces-equipiers/preremplissage", response=PreremplissageOut,
            auth=session)
@membre_verifie
def preremplissage_equipier(request, uid: str):
    course = _course_visible(uid)
    profil = ProfilEquipier.objects.filter(user=request.user).first()
    return services.preremplissage(course, profil) if profil else {}


@router.post("/courses/{uid}/annonces-equipiers", response={201: AnnonceEquipierProprietaire},
             auth=session)
@membre_verifie
def creer_annonce_equipier(request, uid: str, donnees: AnnonceIn):
    course = _course_visible(uid)
    with erreurs_en_422():
        annonce = services.creer_annonce_equipier(request.user, course, **_champs(donnees))
    return 201, _avec_relations(AnnonceEquipier, annonce.pk)


@router.get("/moi/annonces-equipiers/{id}", response=AnnonceEquipierProprietaire, auth=session)
@membre_verifie
def mon_annonce_equipier(request, id: int):
    annonce = get_object_or_404(AnnonceEquipier, pk=id, profil__user=request.user)
    return _avec_relations(AnnonceEquipier, annonce.pk)


@router.put("/annonces-equipiers/{id}", response=AnnonceEquipierProprietaire, auth=session)
@membre_verifie
def modifier_annonce_equipier(request, id: int, donnees: AnnonceIn):
    annonce = get_object_or_404(AnnonceEquipier, pk=id, profil__user=request.user)
    with erreurs_en_422():
        services.modifier_annonce(annonce, **_champs(donnees))
    return _avec_relations(AnnonceEquipier, annonce.pk)


@router.get("/courses/{uid}/annonces-equipes/preremplissage", response=PreremplissageOut,
            auth=session)
@membre_verifie
def preremplissage_equipe(request, uid: str, profil: int):
    course = _course_visible(uid)
    return services.preremplissage(course, _mon_equipe(request, profil))


@router.post("/courses/{uid}/annonces-equipes", response={201: AnnonceEquipeProprietaire},
             auth=session)
@membre_verifie
def creer_annonce_equipe(request, uid: str, donnees: AnnonceEquipeCreationIn):
    course = _course_visible(uid)
    with erreurs_en_422():
        annonce = services.creer_annonce_equipe(request.user, course, **_champs(donnees))
    return 201, _avec_relations(AnnonceEquipe, annonce.pk)


@router.get("/moi/annonces-equipes/{id}", response=AnnonceEquipeProprietaire, auth=session)
@membre_verifie
def mon_annonce_equipe(request, id: int):
    annonce = get_object_or_404(AnnonceEquipe, pk=id, profil__responsable=request.user)
    return _avec_relations(AnnonceEquipe, annonce.pk)


@router.put("/annonces-equipes/{id}", response=AnnonceEquipeProprietaire, auth=session)
@membre_verifie
def modifier_annonce_equipe(request, id: int, donnees: AnnonceEquipeIn):
    annonce = get_object_or_404(AnnonceEquipe, pk=id, profil__responsable=request.user)
    with erreurs_en_422():
        services.modifier_annonce(annonce, **_champs(donnees))
    return _avec_relations(AnnonceEquipe, annonce.pk)


# --- Listes publiques (fiche 2.5) ---

@router.get("/courses/{uid}/annonces-equipes", response=PageAnnoncesEquipes)
def liste_annonces_equipes(request, uid: str, filtres: Query[FiltresEquipes]):
    course = _course_visible(uid)
    return listes.page(listes.filtrer(AnnonceEquipe, course, filtres), filtres.page)


@router.get("/courses/{uid}/annonces-equipiers", response=PageAnnoncesEquipiers)
def liste_annonces_equipiers(request, uid: str, filtres: Query[FiltresEquipiers]):
    course = _course_visible(uid)
    return listes.page(listes.filtrer(AnnonceEquipier, course, filtres), filtres.page)


# --- Fiches (fiche 2.6) : 404 si l'annonce n'est pas lisible par le demandeur ---

def _fiche(request, modele, id):
    try:
        annonce = _avec_relations(modele, id)
    except modele.DoesNotExist as erreur:
        raise Http404 from erreur
    if not peut_voir_annonce(request.user, annonce):
        raise Http404
    annonce.est_auteur = est_auteur(request.user, annonce)
    annonce.listee = modele.objects.listables().filter(pk=annonce.pk).exists()
    return annonce


@router.get("/annonces-equipiers/{id}", response=AnnonceEquipierFiche)
def fiche_annonce_equipier(request, id: int):
    return _fiche(request, AnnonceEquipier, id)


@router.get("/annonces-equipes/{id}", response=AnnonceEquipeFiche)
def fiche_annonce_equipe(request, id: int):
    return _fiche(request, AnnonceEquipe, id)
