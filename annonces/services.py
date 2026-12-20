"""Creation et modification des profils et des annonces (fiches 2.3 et 2.4).

Les fonctions levent une ValidationError de Django par champ (422 dans l'API) ou un Conflit
(409).
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.utils.translation import gettext as _

from courses.eligibilite import date_reference, eligibilite
from matchmaking.services import notifier_changement
from meetnroll.api_outils import Conflit

from . import notifications
from .choix import StatutAnnonce
from .models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier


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
    profil = _enregistrer(profil, champs)
    notifier_changement(profil)
    return profil


@transaction.atomic
def creer_profil_equipe(responsable, **champs) -> ProfilEquipe:
    return _enregistrer(ProfilEquipe(responsable=responsable), champs)


@transaction.atomic
def modifier_profil_equipe(profil, **champs) -> ProfilEquipe:
    profil = _enregistrer(profil, champs)
    notifier_changement(profil)
    return profil


# --- Annonces (fiche 2.4) ---

def _libelle_raison(raison):
    if raison.code == "age_min":
        return _("âge minimum %(n)s ans") % {"n": raison.valeur}
    if raison.code == "age_max":
        return _("âge maximum %(n)s ans") % {"n": raison.valeur}
    if raison.code == "sexe":
        return _("réservée aux femmes") if raison.valeur == "F" else _("réservée aux hommes")
    return _("réservée aux quads") if raison.valeur == "quad" else _("réservée au roller en ligne")


def _valider_places(categories, places, composition):
    """Places >= 1 et, avec la composition (fiche 5.2), pas plus que le maximum de chaque
    categorie cochee."""
    if places < 1:
        raise ValidationError({"places": _("Au moins une place.")})
    h, f = composition or (None, None)
    if any(v is not None and v < 0 for v in (h, f)):
        raise ValidationError({"composition_h": _("Nombre positif ou nul.")})
    deja = (h or 0) + (f or 0)
    trop = [c for c in categories if deja + places > c.max_equipiers]
    if trop and deja:
        raise ValidationError({"places": _(
            "Avec votre composition, cette catégorie accepte au plus %(n)s places."
        ) % {"n": max(trop[0].max_equipiers - deja, 0)}})
    if trop:
        raise ValidationError({"places": _(
            "Trop de places pour %(nom)s (%(max)s équipiers au maximum)."
        ) % {"nom": trop[0].nom, "max": trop[0].max_equipiers}})


def valider_categories(course, ids, *, profil_equipier=None, places=None, composition=None):
    """Categories de la course ; pour un equipier, individuellement eligibles ; pour une
    equipe, places compatibles avec le maximum de chacune, composition comprise (5.2)."""
    ids = list(dict.fromkeys(ids or []))
    categories = list(course.categories.filter(pk__in=ids))
    if len(categories) != len(ids):
        raise ValidationError({"categories": _("Catégorie inconnue pour cette course.")})
    erreurs = []
    if profil_equipier is not None:
        reference = date_reference(course)
        for categorie in categories:
            resultat = eligibilite(categorie, date_naissance=profil_equipier.date_naissance,
                                   sexe=profil_equipier.sexe, patins=profil_equipier.patins,
                                   date_reference=reference)
            if not resultat.eligible:
                raisons = ", ".join(_libelle_raison(r) for r in resultat.raisons)
                erreurs.append(_("%(nom)s : %(raisons)s") % {"nom": categorie.nom,
                                                              "raisons": raisons})
    if erreurs:
        raise ValidationError({"categories": erreurs})
    if places is not None:
        _valider_places(categories, places, composition)
    return categories


def _verifier_creation(course, modele, profil, user=None):
    if not course.inscriptions_ouvertes:
        raise ValidationError({"__all__": ValidationError(
            _("Les inscriptions de cette course sont closes."), code="inscriptions_closes")})
    existante = modele.objects.non_closes().filter(profil=profil, course=course).first()
    if existante:
        raise Conflit("annonce_existante", _("Vous avez déjà une annonce pour cette course."),
                      id=existante.pk)
    from moderation import limites

    limites.verifier(user, "annonce")


def _enregistrer_annonce(annonce, categories, champs):
    from comptes.activite import noter

    for nom, valeur in champs.items():
        setattr(annonce, nom, valeur)
    annonce.full_clean(exclude=["categories"])
    annonce.save()
    annonce.categories.set(categories)
    noter(annonce.auteur)
    notifier_changement(annonce)
    return annonce


@transaction.atomic
def creer_annonce_equipier(user, course, categories=(), **champs) -> AnnonceEquipier:
    profil = ProfilEquipier.objects.filter(user=user).first()
    if profil is None:
        raise Conflit("profil_requis", _("Créez d'abord votre profil d'équipier."))
    _verifier_creation(course, AnnonceEquipier, profil, user)
    valides = valider_categories(course, categories, profil_equipier=profil)
    annonce = _enregistrer_annonce(AnnonceEquipier(profil=profil, course=course), valides,
                                   champs)
    notifications.annonce_creee(annonce)
    return annonce


@transaction.atomic
def creer_annonce_equipe(user, course, profil_equipe_id, categories=(), **champs):
    profil = ProfilEquipe.objects.filter(pk=profil_equipe_id, responsable=user).first()
    if profil is None:
        raise Http404
    _verifier_creation(course, AnnonceEquipe, profil, user)
    valides = valider_categories(course, categories, places=champs.get("places"),
                                 composition=(champs.get("composition_h"),
                                              champs.get("composition_f")))
    annonce = _enregistrer_annonce(AnnonceEquipe(profil=profil, course=course), valides, champs)
    notifications.annonce_creee(annonce)
    return annonce


@transaction.atomic
def modifier_annonce(annonce, categories=(), **champs):
    """Refusee pour une annonce pourvue, expiree ou suspendue (409)."""
    annonce = type(annonce).objects.select_for_update().get(pk=annonce.pk)
    if annonce.statut in (StatutAnnonce.POURVUE, StatutAnnonce.EXPIREE,
                          StatutAnnonce.SUSPENDUE):
        raise Conflit("annonce_non_modifiable", _("Cette annonce ne peut plus être modifiée."))
    if isinstance(annonce, AnnonceEquipier):
        valides = valider_categories(annonce.course, categories, profil_equipier=annonce.profil)
    else:
        valides = valider_categories(
            annonce.course, categories, places=champs.get("places", annonce.places),
            composition=(champs.get("composition_h", annonce.composition_h),
                         champs.get("composition_f", annonce.composition_f)))
    return _enregistrer_annonce(annonce, valides, champs)


def preremplissage(course, profil) -> dict:
    """Valeurs initiales d'une annonce (§3.3) : annonce du meme profil sur la course d'origine
    (categories reliees par code), sinon objectif de sa derniere annonce, sinon rien."""
    modele = AnnonceEquipier if isinstance(profil, ProfilEquipier) else AnnonceEquipe
    origine = None
    if course.dupliquee_de_id:
        origine = (modele.objects.filter(profil=profil, course_id=course.dupliquee_de_id)
                   .order_by("-cree_le").first())
    if origine is None:
        derniere = modele.objects.filter(profil=profil).order_by("-cree_le").first()
        return {"objectif": derniere.objectif} if derniere else {}

    codes = set(origine.categories.values_list("code", flat=True))
    categories = [c for c in course.categories.all() if c.code in codes]
    if modele is AnnonceEquipier:
        reference = date_reference(course)
        categories = [c for c in categories if eligibilite(
            c, date_naissance=profil.date_naissance, sexe=profil.sexe, patins=profil.patins,
            date_reference=reference).eligible]
    valeurs = {
        "categories": [c.pk for c in sorted(categories, key=lambda c: (c.ordre, c.nom))],
        "objectif": origine.objectif,
        "participations_course": origine.participations_course,
        "meilleur_temps": origine.meilleur_temps,
        "message": origine.message,
    }
    if modele is AnnonceEquipe:
        valeurs.update(places=origine.places or None, sexe_recherche=origine.sexe_recherche,
                       composition_h=origine.composition_h,
                       composition_f=origine.composition_f)
    return valeurs


def compteurs(course) -> dict:
    """Annonces listees publiquement de chaque type (accueil, fiche 1.5)."""
    return {
        "equipiers": AnnonceEquipier.objects.listables().filter(course=course).count(),
        "equipes": AnnonceEquipe.objects.listables().filter(course=course).count(),
    }
