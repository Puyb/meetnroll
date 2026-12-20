"""API des courses : lecture publique (fiche 1.5) et gestion par le proprietaire (fiche 1.3)."""
from django.shortcuts import get_object_or_404
from ninja import File, Router
from ninja.files import UploadedFile

from meetnroll.api_outils import Conflit, erreurs_en_422, membre_verifie, session

from . import services
from .eligibilite import categories_avec_eligibilite
from .models import Course
from .permissions import categorie_du_proprietaire, course_du_proprietaire
from .schemas import (
    AliasIn,
    AliasOut,
    CategorieIn,
    CategorieModifIn,
    CategorieOut,
    CourseCarteOut,
    CourseIn,
    CourseModifIn,
    CourseProprietaireOut,
    CoursePublicOut,
    CourseTermineeOut,
    DuplicationIn,
    EligibiliteCategorieOut,
    EligibiliteIn,
    ModeleOut,
    OrdreIn,
    ResolutionAliasOut,
    StatistiquesOut,
)
from .selecteurs import avec_compteurs, epreuves

router = Router(tags=["courses"])


# --- Lecture publique ---

@router.get("/courses", response=list[CourseCarteOut])
def liste_courses(request):
    """Courses visibles (activees, publiees, non terminees), par date croissante."""
    return list(avec_compteurs(Course.objects.visibles()))


@router.get("/courses/modeles", response=list[ModeleOut], auth=session)
def modeles(request):
    """Courses proposees comme modeles par l'admin (fiche 8.3)."""
    resultat = []
    for course in Course.objects.filter(modele=True).prefetch_related("categories"):
        categories = list(course.categories.all())
        resultat.append({
            "uid": course.uid, "nom": course.nom, "description": course.description,
            "ville": course.ville, "pays": course.pays.code or "",
            "epreuves": sorted({c.epreuve for c in categories if c.epreuve}),
            "nb_categories": len(categories)})
    return resultat


@router.get("/alias/{slug}", response=ResolutionAliasOut)
def resoudre_alias(request, slug: str):
    """Page « prochaine edition pas encore annoncee » (fiche 8.3)."""
    from .lignees import resoudre
    from .models import AliasCourse

    alias = get_object_or_404(AliasCourse.objects.select_related("course"), slug=slug)
    prochaine, derniere = resoudre(alias)
    return {"uid": prochaine.uid if prochaine else None, "derniere": derniere.nom}


@router.get("/courses/{uid}", response={200: CoursePublicOut, 410: CourseTermineeOut})
def detail_course(request, uid: str):
    """200 si la course est visible, 410 si elle est terminee, 404 sinon."""
    course = get_object_or_404(
        avec_compteurs(Course.objects.filter(active=True, publiee=True)), uid=uid
    )
    if course.terminee:
        return 410, course
    course.epreuves = epreuves(course.categories.all())
    return 200, course


# --- Eligibilite individuelle (fiche 2.2) ---

def _eligibilites(course, **donnees):
    return [
        {"categorie_id": c.pk, "code": c.code, "nom": c.nom, "epreuve": c.epreuve,
         "eligible": r.eligible, "raisons": [{"code": x.code, "valeur": x.valeur}
                                             for x in r.raisons]}
        for c, r in categories_avec_eligibilite(course, **donnees)
    ]


@router.post("/courses/{uid}/eligibilite", response=list[EligibiliteCategorieOut])
def eligibilite(request, uid: str, donnees: EligibiliteIn):
    """Sans compte (candidature en une etape, fiche 2.9) : rien n'est enregistre."""
    course = get_object_or_404(Course.objects.visibles(), uid=uid)
    return _eligibilites(course, **donnees.dict())


@router.get("/courses/{uid}/eligibilite/moi", response=list[EligibiliteCategorieOut],
            auth=session)
def eligibilite_moi(request, uid: str):
    course = get_object_or_404(Course.objects.visibles(), uid=uid)
    profil = getattr(request.user, "profil_equipier", None)
    if profil is None:
        raise Conflit("profil_requis", "Profil d'équipier requis")
    return _eligibilites(course, date_naissance=profil.date_naissance, sexe=profil.sexe,
                         patins=profil.patins)


# --- Gestion par le proprietaire : session, e-mail verifie, 404 si pas proprietaire ---

def _recharger(request, course):
    return course_du_proprietaire(request, course.uid)


@router.get("/mes-courses", response=list[CourseProprietaireOut], auth=session)
@membre_verifie
def mes_courses(request):
    return list(
        Course.objects.de(request.user).select_related("dupliquee_de")
        .prefetch_related("categories").order_by("-date_course", "nom")
    )


@router.post("/courses", response={201: CourseProprietaireOut}, auth=session)
@membre_verifie
def creer_course(request, donnees: CourseIn):
    with erreurs_en_422():
        course = services.creer_course(request.user, **donnees.dict())
    return 201, _recharger(request, course)


@router.get("/courses/{uid}/gestion", response=CourseProprietaireOut, auth=session)
@membre_verifie
def gestion_course(request, uid: str):
    return course_du_proprietaire(request, uid)


@router.patch("/courses/{uid}", response=CourseProprietaireOut, auth=session)
@membre_verifie
def modifier_course(request, uid: str, donnees: CourseModifIn):
    course = course_du_proprietaire(request, uid)
    with erreurs_en_422():
        services.modifier_course(course, **donnees.dict(exclude_unset=True))
    return _recharger(request, course)


@router.post("/courses/{uid}/logo", response=CourseProprietaireOut, auth=session)
@membre_verifie
def envoyer_logo(request, uid: str, fichier: File[UploadedFile]):
    course = course_du_proprietaire(request, uid)
    with erreurs_en_422():
        services.changer_logo(course, fichier)
    return course


@router.delete("/courses/{uid}/logo", response=CourseProprietaireOut, auth=session)
@membre_verifie
def supprimer_logo(request, uid: str):
    return services.supprimer_logo(course_du_proprietaire(request, uid))


def _publication(request, uid, publiee):
    course = course_du_proprietaire(request, uid)
    if course.publiee != publiee:
        course.publiee = publiee
        course.save(update_fields=["publiee", "modifie_le"])
    return course


@router.post("/courses/{uid}/publier", response=CourseProprietaireOut, auth=session)
@membre_verifie
def publier(request, uid: str):
    return _publication(request, uid, True)


@router.post("/courses/{uid}/depublier", response=CourseProprietaireOut, auth=session)
@membre_verifie
def depublier(request, uid: str):
    return _publication(request, uid, False)


@router.post("/courses/{uid}/dupliquer", response={201: CourseProprietaireOut}, auth=session)
@membre_verifie
def dupliquer(request, uid: str, donnees: DuplicationIn):
    source = course_du_proprietaire(request, uid)
    with erreurs_en_422():
        course = services.dupliquer_course(source, request.user, **donnees.dict())
    return 201, _recharger(request, course)


@router.post("/courses/{uid}/categories", response={201: CategorieOut}, auth=session)
@membre_verifie
def creer_categorie(request, uid: str, donnees: CategorieIn):
    course = course_du_proprietaire(request, uid)
    with erreurs_en_422():
        categorie = services.creer_categorie(course, **donnees.dict())
    return 201, categorie


@router.post("/courses/{uid}/categories/ordre", response=list[CategorieOut], auth=session)
@membre_verifie
def ordonner_categories(request, uid: str, donnees: OrdreIn):
    course = course_du_proprietaire(request, uid)
    with erreurs_en_422():
        return services.ordonner_categories(course, donnees.ids)


@router.patch("/categories/{id}", response=CategorieOut, auth=session)
@membre_verifie
def modifier_categorie(request, id: int, donnees: CategorieModifIn):
    categorie = categorie_du_proprietaire(request, id)
    with erreurs_en_422():
        return services.modifier_categorie(categorie, **donnees.dict(exclude_unset=True))


@router.delete("/categories/{id}", response={204: None}, auth=session)
@membre_verifie
def supprimer_categorie(request, id: int):
    services.supprimer_categorie(categorie_du_proprietaire(request, id))
    return 204, None


# --- Tableau de bord du proprietaire (fiche 8.1) ---

def _course_statistiques(request, uid):
    from django.core.exceptions import PermissionDenied

    course = get_object_or_404(Course, uid=uid)
    if course.proprietaire_id != request.user.pk and not request.user.is_superuser:
        raise PermissionDenied
    return course


@router.get("/courses/{uid}/statistiques", response=StatistiquesOut, auth=session)
def statistiques_course(request, uid: str):
    from .statistiques import statistiques

    return statistiques(_course_statistiques(request, uid))


@router.get("/courses/{uid}/statistiques.csv", auth=session)
def statistiques_course_csv(request, uid: str):
    from django.http import HttpResponse

    from .statistiques import en_csv, statistiques

    course = _course_statistiques(request, uid)
    reponse = HttpResponse(en_csv(statistiques(course)), content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="statistiques-{course.uid}.csv"'
    return reponse


# --- Adresse courte de la lignee (fiche 8.3) ---

def _alias_out(alias):
    from django.conf import settings

    if alias is None:
        return {"slug": None, "url": None}
    return {"slug": alias.slug, "url": f"{settings.SITE_URL}/{alias.slug}"}


@router.get("/courses/{uid}/alias", response=AliasOut, auth=session)
@membre_verifie
def lire_alias(request, uid: str):
    from .lignees import alias_de_la_lignee

    return _alias_out(alias_de_la_lignee(course_du_proprietaire(request, uid)))


@router.put("/courses/{uid}/alias", response=AliasOut, auth=session)
@membre_verifie
def definir_alias(request, uid: str, donnees: AliasIn):
    course = course_du_proprietaire(request, uid)
    with erreurs_en_422():
        alias = services.definir_alias(course, donnees.slug)
    return _alias_out(alias)


@router.delete("/courses/{uid}/alias", response={204: None}, auth=session)
@membre_verifie
def supprimer_alias(request, uid: str):
    services.supprimer_alias(course_du_proprietaire(request, uid))
    return 204, None
