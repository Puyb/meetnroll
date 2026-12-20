"""API des profils (fiche 2.3) et des annonces (2.4 et suivantes)."""
from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from ninja import File, Query, Router
from ninja.files import UploadedFile

from courses.models import Course
from meetnroll.api_outils import (
    Conflit,
    erreur_champ,
    erreurs_en_422,
    membre_verifie,
    session,
)
from meetnroll.images import remplacer_image, supprimer_image
from moderation import turnstile

from . import actualite, candidature, listes, services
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
    StatutAnnonce,
)
from .models import (
    AnnonceEquipe,
    AnnonceEquipier,
    ProfilEquipe,
    ProfilEquipier,
    TransitionInterdite,
)
from .schemas import (
    ActualiteOut,
    AnnonceEquipeCreationIn,
    AnnonceEquipeFiche,
    AnnonceEquipeIn,
    AnnonceEquipeProprietaire,
    AnnonceEquipierFiche,
    AnnonceEquipierProprietaire,
    AnnonceIn,
    CandidatureIn,
    CandidatureOut,
    CodeIn,
    CodeOut,
    EquipeProprietaire,
    EquipierProprietaire,
    EtatCandidatureOut,
    FiltresEquipes,
    FiltresEquipiers,
    JetonIn,
    LancerEquipeIn,
    LancerEquipeOut,
    MesAnnoncesParCourse,
    PageAnnoncesEquipes,
    PageAnnoncesEquipiers,
    PreremplissageOut,
    ProfilEquipeIn,
    ProfilEquipierIn,
    ReferentielsOut,
    RouvrirEquipeIn,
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
    turnstile.exiger(request, donnees.turnstile_token)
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


# --- Equipe en formation (fiche 6.2) ---

@router.get("/annonces-equipiers/{id}/lancer-equipe", response=LancerEquipeOut, auth=session)
@membre_verifie
def preremplir_lancer_equipe(request, id: int, categorie: int | None = None):
    from . import formation

    annonce = get_object_or_404(AnnonceEquipier.objects.select_related("course", "profil"),
                                pk=id, profil__user=request.user)
    return formation.preremplissage(annonce, categorie)


@router.post("/annonces-equipiers/{id}/lancer-equipe", response={201: AnnonceEquipeProprietaire},
             auth=session)
@membre_verifie
def lancer_equipe(request, id: int, donnees: LancerEquipeIn):
    from . import formation

    annonce = get_object_or_404(AnnonceEquipier, pk=id, profil__user=request.user)
    with erreurs_en_422():
        equipe = formation.lancer_equipe(request.user, annonce, **donnees.dict())
    return 201, _avec_relations(AnnonceEquipe, equipe.pk)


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
    turnstile.exiger(request, donnees.turnstile_token)
    champs = _champs(donnees, "jeton_enduroller")
    if donnees.jeton_enduroller:
        from integration.prefill import equipe_enduroller

        lien = equipe_enduroller(donnees.jeton_enduroller, course)
        if lien:
            champs.update(lien, enduroller_places_au_lien=champs.get("places"))
    with erreurs_en_422():
        annonce = services.creer_annonce_equipe(request.user, course, **champs)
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
    annonce.est_proprietaire_course = (request.user.is_authenticated
                                       and annonce.course.proprietaire_id == request.user.pk)
    return annonce


@router.get("/annonces-equipiers/{id}", response=AnnonceEquipierFiche)
def fiche_annonce_equipier(request, id: int):
    return _fiche(request, AnnonceEquipier, id)


@router.get("/annonces-equipes/{id}", response=AnnonceEquipeFiche)
def fiche_annonce_equipe(request, id: int):
    return _fiche(request, AnnonceEquipe, id)


# --- Mon espace (fiche 2.7) : actions sur mes annonces ; celles d'un autre -> 404 ---

@router.get("/moi/annonces", response=list[MesAnnoncesParCourse], auth=session)
@membre_verifie
def mes_annonces(request):
    """Groupees par course : courses a venir d'abord (les plus proches en tete), puis passees."""
    groupes = {}
    for modele, cle in ((AnnonceEquipier, "equipiers"), (AnnonceEquipe, "equipes")):
        annonces = (modele.objects.de_l_utilisateur(request.user)
                    .select_related("course", "profil")
                    .prefetch_related("categories", "course__categories")
                    .order_by("cree_le"))
        for annonce in annonces:
            groupe = groupes.setdefault(annonce.course_id, {
                "course": annonce.course, "equipiers": [], "equipes": []})
            groupe[cle].append(annonce)
    a_venir = sorted((g for g in groupes.values() if not g["course"].terminee),
                     key=lambda g: g["course"].date_course)
    passees = sorted((g for g in groupes.values() if g["course"].terminee),
                     key=lambda g: g["course"].date_course, reverse=True)
    return a_venir + passees


def _mon_annonce(request, modele, id):
    chemin = modele.CHEMIN_UTILISATEUR
    annonce = get_object_or_404(modele.objects.select_related("course"),
                                **{"pk": id, chemin: request.user})
    return annonce


def _agir(request, modele, id, action, statuts=None, **kwargs):
    """Applique une transition ; inscriptions closes -> 422, autre refus -> 409."""
    annonce = _mon_annonce(request, modele, id)
    if statuts is not None and annonce.statut not in statuts:
        raise TransitionInterdite(message=f"{annonce.statut} : {action}")
    try:
        getattr(annonce, action)(**kwargs)
    except TransitionInterdite as erreur:
        if erreur.code == "inscriptions_closes":
            raise erreur_champ("__all__", _("Les inscriptions de cette course sont closes."),
                               type="inscriptions_closes") from erreur
        raise
    return _avec_relations(modele, annonce.pk)


ACTIVE = [StatutAnnonce.ACTIVE]
# chemin -> (methode du modele, statuts acceptes par l'ecran ; None = ceux du modele)
ACTIONS = {
    "publier": ("publier", ACTIVE),
    "rendre-privee": ("rendre_privee", ACTIVE),
    "desactiver": ("desactiver", None),
    "reactiver": ("reactiver", None),
    "pourvue": ("marquer_pourvue", None),
}


def _vue_action(modele, methode, statuts):
    def vue(request, id: int):
        return _agir(request, modele, id, methode, statuts)

    vue.__name__ = f"{methode}_{modele._meta.model_name}"
    return membre_verifie(vue)


def _brancher_actions(prefixe, modele, schema):
    for chemin, (methode, statuts) in ACTIONS.items():
        vue = _vue_action(modele, methode, statuts)
        router.post(f"/{prefixe}/{{id}}/{chemin}", response=schema, auth=session,
                    operation_id=f"annonces_{vue.__name__}")(vue)


_brancher_actions("annonces-equipiers", AnnonceEquipier, AnnonceEquipierProprietaire)
_brancher_actions("annonces-equipes", AnnonceEquipe, AnnonceEquipeProprietaire)


@router.post("/annonces-equipiers/{id}/rouvrir", response=AnnonceEquipierProprietaire,
             auth=session)
@membre_verifie
def rouvrir_annonce_equipier(request, id: int):
    return _agir(request, AnnonceEquipier, id, "rouvrir")


@router.post("/annonces-equipes/{id}/rouvrir", response=AnnonceEquipeProprietaire,
             auth=session)
@membre_verifie
def rouvrir_annonce_equipe(request, id: int, donnees: RouvrirEquipeIn):
    if donnees.places < 1:
        raise erreur_champ("places", _("Au moins une place."))
    return _agir(request, AnnonceEquipe, id, "rouvrir", places=donnees.places)


@router.delete("/annonces-equipiers/{id}", response={204: None}, auth=session)
@membre_verifie
def supprimer_annonce_equipier(request, id: int):
    _mon_annonce(request, AnnonceEquipier, id).delete()
    return 204, None


@router.delete("/annonces-equipes/{id}", response={204: None}, auth=session)
@membre_verifie
def supprimer_annonce_equipe(request, id: int):
    _mon_annonce(request, AnnonceEquipe, id).delete()
    return 204, None


# --- Liens « toujours d'actualite ? » (fiche 2.8) : sans connexion, action par POST ---

def _lire_jeton(valeur):
    try:
        return actualite.lire_jeton(valeur)
    except actualite.JetonInvalide as erreur:
        code = "jeton_expire" if erreur.expire else "jeton_invalide"
        raise Conflit(code, _("Ce lien n'est plus valable."), statut=400) from erreur


def _etat(annonce, action):
    return {
        "action": action, "type": actualite.type_annonce(annonce), "annonce_id": annonce.pk,
        "course_uid": annonce.course.uid, "course_nom": annonce.course.nom,
        "statut": annonce.statut, "publique": annonce.publique,
        "inscriptions_ouvertes": annonce.course.inscriptions_ouvertes,
    }


@router.get("/annonces/actualite", response=ActualiteOut)
def lire_lien_actualite(request, jeton: str):
    """Page de confirmation : ce que le lien va faire, sans encore le faire."""
    return _etat(*_lire_jeton(jeton))


@router.post("/annonces/actualite", response=ActualiteOut)
def executer_lien_actualite(request, donnees: JetonIn):
    annonce, action = _lire_jeton(donnees.jeton)
    try:
        actualite.executer(annonce, action)
    except TransitionInterdite as erreur:
        if erreur.code == "inscriptions_closes":
            raise erreur_champ("__all__", _("Les inscriptions de cette course sont closes."),
                               type="inscriptions_closes") from erreur
        raise
    annonce.refresh_from_db()
    return _etat(annonce, action)


# --- Candidature en une etape (fiche 2.9) ---

def _cible(annonce_equipe, annonce_equipier):
    try:
        if annonce_equipe is not None:
            return candidature.cible("annonce_equipe", annonce_equipe)
        return candidature.cible("annonce_equipier", annonce_equipier)
    except candidature.Refus as erreur:
        raise Http404 from erreur


def _resume_cible(annonce):
    equipe = isinstance(annonce, AnnonceEquipe)
    return {
        "type": "annonce_equipe" if equipe else "annonce_equipier", "id": annonce.pk,
        "course_uid": annonce.course.uid, "course_nom": annonce.course.nom,
        "nom": annonce.profil.nom if equipe else annonce.profil.pseudo,
        "places": annonce.places if equipe else None,
        "categories": [c.nom for c in annonce.categories.order_by("ordre", "nom")],
    }


@router.get("/candidatures/etat", response=EtatCandidatureOut)
def etat_candidature(request, annonce_equipe: int | None = None,
                     annonce_equipier: int | None = None, profil_equipe: int | None = None):
    """Champs a afficher selon le visiteur ; fonctionne sans session (etat « anonyme »)."""
    annonce = _cible(annonce_equipe, annonce_equipier)
    resultat = candidature.etat(request.user, annonce, profil_equipe)
    return {**resultat, "cote": candidature.cote(annonce), "cible": _resume_cible(annonce)}


@router.post("/candidatures", response={201: CandidatureOut, 202: CandidatureOut})
def candidater(request, donnees: CandidatureIn, photo: File[UploadedFile] = None,
               logo: File[UploadedFile] = None):
    """``multipart/form-data`` : partie JSON ``donnees``, et ``photo`` (equipier) ou ``logo``
    (equipe) facultatif. Un seul jeton Turnstile pour tout l'envoi ; pas redemande au code."""
    turnstile.exiger(request, donnees.turnstile_token)
    annonce = _cible(*((donnees.cible.id, None) if donnees.cible.type == "annonce_equipe"
                       else (None, donnees.cible.id)))
    image = photo if candidature.cote(annonce) == "equipier" else logo
    with erreurs_en_422():
        resultat = candidature.traiter(request, annonce, donnees.model_dump(mode="json"), image)
    if resultat["statut"] == 201:
        return 201, {"conversation_id": resultat["conversation_id"]}
    return 202, {"verification_requise": True}


@router.post("/candidatures/code", response={200: CodeOut, 400: CodeOut})
def confirmer_code(request, donnees: CodeIn):
    """Meme reponse pour un nouveau compte et pour une adresse deja inscrite."""
    ok = candidature.confirmer_code(request, donnees.code.strip())
    return (200 if ok else 400), {"ok": ok}


@router.post("/candidatures/code/renvoyer", response=CodeOut)
def renvoyer_code(request):
    return {"ok": candidature.renvoyer_code(request)}
