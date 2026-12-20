"""API de l'onglet Suggestions (fiche 5.4). Suggestion d'un autre membre : 404, jamais 403."""
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router

from annonces.choix import StatutAnnonce
from annonces.models import AnnonceEquipe, AnnonceEquipier
from meetnroll.api_outils import session

from .models import Suggestion
from .schemas import (
    CompteurGroupeOut,
    GroupeSuggestionsOut,
    SuggestionsNouvellesOut,
    SuggestionsVuesIn,
)
from .services import courses_a_calculer, suggestions_visibles

router = Router(tags=["suggestions"], auth=session)


def _mes_annonces(user, filtre=None):
    """Annonces actives du membre sur des courses ouvertes, des deux cotes."""
    ouvertes = courses_a_calculer()
    resultat = []
    for type_, modele, chemin in (("equipier", AnnonceEquipier, "profil__user"),
                                  ("equipe", AnnonceEquipe, "profil__responsable")):
        if filtre and filtre[0] != type_:
            continue
        qs = (modele.objects.filter(**{chemin: user}, statut=StatutAnnonce.ACTIVE,
                                    course__in=ouvertes)
              .select_related("course", "profil").order_by("course__date_course", "pk"))
        if filtre:
            qs = qs.filter(pk=filtre[1])
        resultat += [(type_, a) for a in qs]
    return resultat


def _camp(user, suggestion):
    if suggestion.annonce_equipe.profil.responsable_id == user.pk:
        return "equipe"
    if suggestion.annonce_equipier.profil.user_id == user.pk:
        return "equipier"
    return None


def _element(suggestion, camp, categories):
    details = suggestion.details or {}
    vue = suggestion.vue_par_equipe_le if camp == "equipe" else suggestion.vue_par_equipier_le
    cible = ({"type": "equipier", "equipier": suggestion.annonce_equipier} if camp == "equipe"
             else {"type": "equipe", "equipe": suggestion.annonce_equipe})
    return {
        "id": suggestion.pk, "score": suggestion.score, "nouvelle": vue is None,
        "explication": {
            "criteres": details.get("criteres", []),
            "categories_communes": [categories[i] for i in details.get(
                "categories_communes", []) if i in categories],
            "langues_communes": details.get("langues_communes", []),
        },
        "cible": cible,
    }


def _groupe(user, type_, annonce):
    suggestions = (suggestions_visibles(user, annonce)
                   .select_related("annonce_equipe__profil", "annonce_equipe__course",
                                   "annonce_equipier__profil", "annonce_equipier__course")
                   .prefetch_related("annonce_equipe__categories",
                                     "annonce_equipier__categories"))
    categories = {c.pk: c for c in annonce.course.categories.all()}
    return {
        "annonce": {"type": type_, "id": annonce.pk,
                    "libelle": annonce.profil.nom if type_ == "equipe" else "",
                    "course_uid": annonce.course.uid, "course_nom": annonce.course.nom,
                    "publique": annonce.publique},
        "suggestions": [_element(s, type_, categories) for s in suggestions],
    }


@router.get("/suggestions", response=list[GroupeSuggestionsOut])
def lister(request, annonce: str | None = None):
    filtre = None
    if annonce:
        type_, _sep, ident = annonce.partition(":")
        if type_ not in ("equipe", "equipier") or not ident.isdigit():
            raise Http404
        filtre = (type_, int(ident))
    annonces = _mes_annonces(request.user, filtre)
    if filtre and not annonces:
        raise Http404
    return [_groupe(request.user, t, a) for t, a in annonces]


@router.get("/suggestions/nouvelles", response=SuggestionsNouvellesOut)
def nouvelles(request):
    total = 0
    for _type, annonce in _mes_annonces(request.user):
        champ = ("vue_par_equipe_le" if isinstance(annonce, AnnonceEquipe)
                 else "vue_par_equipier_le")
        total += suggestions_visibles(request.user, annonce).filter(
            **{f"{champ}__isnull": True}).count()
    return {"total": total}


@router.post("/suggestions/vues", response={204: None})
def marquer_vues(request, donnees: SuggestionsVuesIn):
    maintenant = timezone.now()
    base = Suggestion.objects.filter(pk__in=donnees.ids[:500])
    base.filter(annonce_equipe__profil__responsable=request.user,
                vue_par_equipe_le__isnull=True).update(vue_par_equipe_le=maintenant)
    base.filter(annonce_equipier__profil__user=request.user,
                vue_par_equipier_le__isnull=True).update(vue_par_equipier_le=maintenant)
    return 204, None


def _ecarter(request, id, valeur):
    suggestion = (Suggestion.objects.select_related("annonce_equipe__profil",
                                                    "annonce_equipier__profil")
                  .filter(pk=id).first())
    camp = suggestion and _camp(request.user, suggestion)
    if not camp:
        raise Http404
    champ = f"ecartee_par_{camp}"
    setattr(suggestion, champ, valeur)
    suggestion.save(update_fields=[champ])  # mise a jour sans recalcul
    return 204, None


@router.post("/suggestions/{id}/ecarter", response={204: None})
def ecarter(request, id: int):
    return _ecarter(request, id, True)


@router.delete("/suggestions/{id}/ecarter", response={204: None})
def annuler_ecart(request, id: int):
    return _ecarter(request, id, False)


@router.get("/courses/{uid}/groupes", response=list[CompteurGroupeOut], auth=None)
def groupes(request, uid: str):
    """Compteurs publics par categorie (fiche 6.1), course visible seulement."""
    from courses.models import Course

    from .groupes import compteurs_affiches

    course = get_object_or_404(Course.objects.visibles(), uid=uid)
    return [{"categorie": categorie, "nb_equipiers": c.nb_equipiers,
             "langue_principale": c.langue_principale,
             "nb_langue_principale": c.nb_langue_principale}
            for categorie, c in compteurs_affiches(course)]
