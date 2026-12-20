"""Calcul et lecture des suggestions (fiche 5.3).

Le recalcul cible est appele explicitement par les services concernes (pas de signaux
post_save), apres le commit, via ``notifier_changement``.
"""
from dataclasses import dataclass

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from annonces.choix import StatutAnnonce
from annonces.models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier
from courses.eligibilite import date_reference, eligibilite

from . import moteur
from .models import Suggestion


@dataclass
class Bilan:
    paires: int = 0
    creees: int = 0
    mises_a_jour: int = 0
    devenues_incompatibles: int = 0

    def ajouter(self, autre):
        for champ in ("paires", "creees", "mises_a_jour", "devenues_incompatibles"):
            setattr(self, champ, getattr(self, champ) + getattr(autre, champ))
        return self


# --- Donnees du moteur ---

def _donnees_equipier(annonce, categories_course, reference):
    profil = annonce.profil
    eligibles = frozenset(
        c.pk for c in categories_course
        if eligibilite(c, date_naissance=profil.date_naissance, sexe=profil.sexe,
                       patins=profil.patins, date_reference=reference).eligible)
    return moteur.AnnonceEquipierData(
        annonce_id=annonce.pk, user_id=profil.user_id, profil_id=profil.pk,
        active=annonce.statut == StatutAnnonce.ACTIVE, publique=annonce.publique,
        categories_visees=frozenset(c.pk for c in annonce.categories.all()),
        categories_eligibles=eligibles, langues=frozenset(profil.langues), sexe=profil.sexe,
        objectif=annonce.objectif, niveau=profil.niveau,
        experience_endurance=profil.experience_endurance or None)


def _donnees_equipe(annonce):
    profil = annonce.profil
    return moteur.AnnonceEquipeData(
        annonce_id=annonce.pk, user_id=profil.responsable_id, profil_id=profil.pk,
        active=annonce.statut == StatutAnnonce.ACTIVE, publique=annonce.publique,
        categories=frozenset(c.pk for c in annonce.categories.all()),
        langues_acceptees=frozenset(profil.langues_acceptees), places=annonce.places,
        sexe_recherche=annonce.sexe_recherche, composition_h=annonce.composition_h,
        composition_f=annonce.composition_f, objectif=annonce.objectif, niveau=profil.niveau,
        experience_endurance=profil.experience_endurance or None)


def _contexte(course, users):
    from messagerie.models import Blocage, Conversation

    categories = list(course.categories.all())
    blocages = frozenset(Blocage.objects.filter(user__in=users, bloque__in=users)
                         .values_list("user_id", "bloque_id"))
    conversations = frozenset(Conversation.objects.filter(course=course)
                              .values_list("profil_equipe_id", "profil_equipier_id"))
    return categories, moteur.ContexteCourse(
        categories_course=frozenset(c.pk for c in categories),
        regles_categories={c.pk: {"sexe": c.sexe, "max_equipiers": c.max_equipiers}
                           for c in categories},
        blocages=blocages, conversations=conversations)


def _annonces(course):
    equipes = list(AnnonceEquipe.objects.filter(course=course, statut=StatutAnnonce.ACTIVE)
                   .select_related("profil").prefetch_related("categories"))
    equipiers = list(AnnonceEquipier.objects.filter(course=course, statut=StatutAnnonce.ACTIVE)
                     .select_related("profil").prefetch_related("categories"))
    return equipes, equipiers


# --- Calcul ---

@transaction.atomic
def _calculer(course, equipes, equipiers, paires_concernees):
    """Evalue les paires et ecrit le resultat. ``paires_concernees`` : filtre Q des lignes
    existantes a revoir (toute la course, ou seulement celles d'une annonce)."""
    bilan = Bilan()
    if not course.inscriptions_ouvertes:
        return bilan
    users = {a.profil.responsable_id for a in equipes} | {a.profil.user_id for a in equipiers}
    categories, ctx = _contexte(course, users)
    reference = date_reference(course)
    donnees_e = {a.pk: _donnees_equipe(a) for a in equipes}
    donnees_i = {a.pk: _donnees_equipier(a, categories, reference) for a in equipiers}
    existantes = {(s.annonce_equipe_id, s.annonce_equipier_id): s
                  for s in Suggestion.objects.filter(paires_concernees)}
    maintenant = timezone.now()
    a_ecrire, compatibles = [], set()
    for e in donnees_e.values():
        for i in donnees_i.values():
            bilan.paires += 1
            resultat = moteur.evaluer(e, i, ctx)
            cle = (e.annonce_id, i.annonce_id)
            if resultat is None:
                continue
            if cle not in existantes and not (e.publique or i.publique):
                continue  # deux annonces privees : personne ne la verrait
            compatibles.add(cle)
            if cle in existantes:
                bilan.mises_a_jour += 1
            else:
                bilan.creees += 1
            a_ecrire.append(Suggestion(annonce_equipe_id=e.annonce_id,
                                       annonce_equipier_id=i.annonce_id, score=resultat.score,
                                       details=resultat.details, compatible=True,
                                       calculee_le=maintenant))
    if a_ecrire:
        Suggestion.objects.bulk_create(
            a_ecrire, update_conflicts=True,
            unique_fields=["annonce_equipe", "annonce_equipier"],
            update_fields=["score", "details", "calculee_le", "compatible"])
    perdues = [s.pk for cle, s in existantes.items() if cle not in compatibles and s.compatible]
    bilan.devenues_incompatibles = Suggestion.objects.filter(pk__in=perdues).update(
        compatible=False, calculee_le=maintenant)
    return bilan


def recalculer_course(course) -> Bilan:
    equipes, equipiers = _annonces(course)
    return _calculer(course, equipes, equipiers,
                     Q(annonce_equipe__course=course) | Q(annonce_equipier__course=course))


def recalculer_pour_annonce(annonce) -> Bilan:
    course = annonce.course
    equipes, equipiers = _annonces(course)
    if isinstance(annonce, AnnonceEquipe):
        equipes = [a for a in equipes if a.pk == annonce.pk]
        filtre = Q(annonce_equipe=annonce)
    else:
        equipiers = [a for a in equipiers if a.pk == annonce.pk]
        filtre = Q(annonce_equipier=annonce)
    if not equipes or not equipiers:
        # Annonce inactive : ses suggestions deviennent incompatibles.
        return _calculer(course, [], [], filtre) if course.inscriptions_ouvertes else Bilan(
            devenues_incompatibles=Suggestion.objects.filter(filtre, compatible=True).update(
                compatible=False))
    return _calculer(course, equipes, equipiers, filtre)


def courses_a_calculer():
    from courses.models import Course

    return Course.objects.ouvertes()


# --- Recalcul cible (fiche 5.3, §6.3) ---

def _profil_annonces(profil):
    return [a for a in profil.annonces.filter(statut=StatutAnnonce.ACTIVE)
            .select_related("course")]


def notifier_changement(objet):
    """Point d'entree unique des services : annonce, profil, conversation, blocage ou course.
    Recalcule apres le commit, pour ne pas calculer sur des donnees annulees."""
    from courses.models import Course
    from messagerie.models import Blocage, Conversation

    def apres():
        if isinstance(objet, (AnnonceEquipe, AnnonceEquipier)):
            recalculer_pour_annonce(type(objet).objects.select_related("course").get(
                pk=objet.pk))
        elif isinstance(objet, (ProfilEquipier, ProfilEquipe)):
            for annonce in _profil_annonces(objet):
                recalculer_pour_annonce(annonce)
        elif isinstance(objet, Conversation):
            Suggestion.objects.filter(
                annonce_equipe__profil_id=objet.profil_equipe_id,
                annonce_equipier__profil_id=objet.profil_equipier_id,
                annonce_equipe__course_id=objet.course_id).update(compatible=False)
        elif isinstance(objet, Blocage):
            Suggestion.objects.filter(
                Q(annonce_equipe__profil__responsable=objet.user,
                  annonce_equipier__profil__user=objet.bloque)
                | Q(annonce_equipe__profil__responsable=objet.bloque,
                    annonce_equipier__profil__user=objet.user)).update(compatible=False)
        elif isinstance(objet, Course):
            recalculer_course(objet)

    transaction.on_commit(apres)


# --- Lecture : une seule regle de visibilite ---

def suggestions_visibles(user, annonce=None):
    """Pour le responsable d'equipe : annonces d'equipier publiques ; pour l'equipier : annonces
    d'equipe publiques. Evaluee a la lecture (rendre une annonce publique ne demande pas de
    recalcul). Tri par score puis anciennete."""
    ouvertes = courses_a_calculer()
    cote_equipe = Q(annonce_equipe__profil__responsable=user, annonce_equipier__publique=True,
                    ecartee_par_equipe=False, annonce_equipe__statut=StatutAnnonce.ACTIVE,
                    annonce_equipe__course__in=ouvertes)
    cote_equipier = Q(annonce_equipier__profil__user=user, annonce_equipe__publique=True,
                      ecartee_par_equipier=False,
                      annonce_equipier__statut=StatutAnnonce.ACTIVE,
                      annonce_equipier__course__in=ouvertes)
    qs = Suggestion.objects.filter(compatible=True).filter(cote_equipe | cote_equipier)
    if isinstance(annonce, AnnonceEquipe):
        qs = qs.filter(annonce_equipe=annonce)
    elif isinstance(annonce, AnnonceEquipier):
        qs = qs.filter(annonce_equipier=annonce)
    return qs.order_by("-score", "-creee_le")
