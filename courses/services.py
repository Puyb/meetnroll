"""Creation, modification et duplication des courses par leur proprietaire (fiche 1.3).

Les fonctions levent une ``django.core.exceptions.ValidationError`` par champ ; l'API la
convertit en 422 (``erreurs_validation``).
"""
import os

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Max
from django.utils.translation import gettext as _

from meetnroll.images import remplacer_image, supprimer_image

from .models import Categorie, Course, aujourd_hui

CHAMPS_COPIES = ("organisateur", "ville", "pays", "url", "url_inscription", "description",
                 "lien_organisation")
CHAMPS_CATEGORIE = ("nom", "code", "epreuve", "ordre", "min_equipiers", "max_equipiers",
                    "min_age", "max_age", "sexe", "patins", "description")


def _valider(objet, exclure=(), date_future=False):
    """full_clean, plus a la creation une date de course non passee ; toutes les erreurs
    sont remontees ensemble.

    Contraintes de base non revalidees : clean() les couvre deja, avec des erreurs par champ.
    """
    erreurs = {}
    try:
        objet.full_clean(exclude=list(exclure), validate_constraints=False)
    except ValidationError as erreur:
        erreurs = erreur.update_error_dict(erreurs)
    if date_future and objet.date_course and objet.date_course < aujourd_hui():
        erreurs.setdefault("date_course", []).append(
            _("La date de la course est déjà passée.")
        )
    if erreurs:
        raise ValidationError(erreurs)


@transaction.atomic
@transaction.atomic
def creer_course(proprietaire, depuis_modele=None, **champs) -> Course:
    """Nouvelle course, inactive et non publiee : l'admin est prevenu (fiche 1.2).

    ``depuis_modele`` (fiche 8.3) : les categories d'une course modele sont copiees ; la course
    ouvre sa propre lignee (pas de dupliquee_de), sans les champs d'identite de l'organisation
    source (saisis dans le formulaire) ni activation d'office."""
    modele = None
    if depuis_modele:
        modele = Course.objects.filter(uid=depuis_modele, modele=True).first()
        if modele is None:
            raise ValidationError({"depuis_modele": _("Ce modèle n'existe pas.")})
    course = Course(proprietaire=proprietaire, active=False, publiee=False, **champs)
    _valider(course, exclure=["logo"], date_future=True)
    course.save()
    if modele is not None:
        Categorie.objects.bulk_create(
            Categorie(course=course, **{champ: getattr(c, champ) for champ in CHAMPS_CATEGORIE})
            for c in modele.categories.order_by("ordre", "pk"))
    return course


def definir_alias(course, slug):
    """Cree ou modifie l'alias de la lignee de la course (un seul par lignee, fiche 8.3)."""
    from .lignees import alias_de_la_lignee
    from .models import AliasCourse

    alias = alias_de_la_lignee(course) or AliasCourse(course=course)
    alias.slug, alias.course = (slug or "").strip().lower(), course
    alias.full_clean()
    alias.save()
    return alias


def supprimer_alias(course):
    from .lignees import alias_de_la_lignee

    alias = alias_de_la_lignee(course)
    if alias is not None:
        alias.delete()


@transaction.atomic
def modifier_course(course, **champs) -> Course:
    for champ, valeur in champs.items():
        setattr(course, champ, valeur)
    _valider(course, exclure=["logo"])
    course.save()
    return course


def changer_logo(course, fichier) -> Course:
    return remplacer_image(course, "logo", fichier)


def supprimer_logo(course) -> Course:
    return supprimer_image(course, "logo")


@transaction.atomic
def dupliquer_course(source, proprietaire, nom, uid, date_course, date_fermeture_inscriptions,
                     date_age=None) -> Course:
    """Copie la course et ses categories, sauf les dates, l'uid, l'etat et la cle enduroller.

    La copie est activee d'office si la source est active et appartient au meme proprietaire
    (l'admin est alors simplement notifie, fiche 1.4) ; sinon elle attend l'activation.

    Les annonces et les conversations ne sont jamais copiees. Le fichier du logo est copie :
    supprimer le logo de l'une n'affecte pas l'autre.
    """
    course = Course(
        proprietaire=proprietaire,
        nom=nom,
        uid=uid,
        date_course=date_course,
        date_fermeture_inscriptions=date_fermeture_inscriptions,
        date_age=date_age,
        # Activation d'office (fiche 1.4) : le proprietaire duplique une de SES courses deja
        # activee. Evaluee maintenant : apres une reaffectation, le nouveau proprietaire en
        # beneficie. Jamais publiee d'office.
        active=source.active and source.proprietaire_id == proprietaire.pk,
        publiee=False,
        modele=False,
        dupliquee_de=source,
        **{champ: getattr(source, champ) for champ in CHAMPS_COPIES},
    )
    _valider(course, exclure=["logo"], date_future=True)
    if source.logo:
        with source.logo.open("rb") as original:
            contenu = ContentFile(original.read())
        course.logo.save(os.path.basename(source.logo.name), contenu, save=False)
    course.save()
    Categorie.objects.bulk_create(
        Categorie(course=course, **{champ: getattr(c, champ) for champ in CHAMPS_CATEGORIE})
        for c in source.categories.order_by("ordre", "pk")
    )
    return course


def _code_unique(categorie):
    doublon = Categorie.objects.filter(course=categorie.course, code=categorie.code)
    if categorie.pk:
        doublon = doublon.exclude(pk=categorie.pk)
    if doublon.exists():
        raise ValidationError({"code": _("Ce code est déjà utilisé dans cette course.")})


@transaction.atomic
def _recalculer(course):
    """Les categories changent l'eligibilite et la compatibilite (fiche 5.3)."""
    from matchmaking.services import notifier_changement

    notifier_changement(course)


def supprimer_categorie(categorie):
    course = categorie.course
    categorie.delete()
    _recalculer(course)


def creer_categorie(course, **champs) -> Categorie:
    if champs.get("ordre") is None:
        dernier = course.categories.aggregate(m=Max("ordre"))["m"]
        champs["ordre"] = 0 if dernier is None else dernier + 1
    categorie = Categorie(course=course, **champs)
    _valider(categorie)
    _code_unique(categorie)
    categorie.save()
    _recalculer(categorie.course)
    return categorie


@transaction.atomic
def modifier_categorie(categorie, **champs) -> Categorie:
    for champ, valeur in champs.items():
        setattr(categorie, champ, valeur)
    _valider(categorie)
    _code_unique(categorie)
    categorie.save()
    _recalculer(categorie.course)
    return categorie


@transaction.atomic
def ordonner_categories(course, ids: list[int]) -> list[Categorie]:
    """Reecrit ``ordre`` selon la liste ; les categories absentes passent apres, dans leur ordre."""
    categories = {c.pk: c for c in course.categories.select_for_update()}
    inconnus = [i for i in ids if i not in categories]
    if inconnus or len(set(ids)) != len(ids):
        raise ValidationError({"ids": _("Liste de catégories invalide.")})
    restantes = sorted((c for pk, c in categories.items() if pk not in ids),
                       key=lambda c: (c.ordre, c.pk))
    ordonnees = [categories[i] for i in ids] + restantes
    for position, categorie in enumerate(ordonnees):
        categorie.ordre = position
    Categorie.objects.bulk_update(ordonnees, ["ordre"])
    return ordonnees
