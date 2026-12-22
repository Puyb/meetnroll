"""Candidature (fiche 2.9) : profil, annonce et premier message en un seul formulaire, pour un
membre connecte dont l'adresse est verifiee.

Un visiteur sans compte passe d'abord par la page commune de creation de compte et de connexion
(Q30), puis revient sur le formulaire (Q33) : aucun compte, profil ni message n'est cree pour
une adresse saisie dans ce formulaire.

La photo (equipier) ou le logo (equipe) facultatif ne sert que si la candidature cree le
profil.
"""
import os

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from meetnroll.images import valider_image
from messagerie.models import Conversation, Sens
from messagerie.services import ContactRefuse, ouvrir_conversation

from .models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier
from .services import preremplissage, valider_categories


class Refus(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


# --- Cible et etat ---

def cible(type_, id_):
    """Annonce visee, listable ; sinon Refus."""
    modele = {"annonce_equipe": AnnonceEquipe, "annonce_equipier": AnnonceEquipier}.get(type_)
    if modele is None:
        raise Refus("cible_indisponible")
    annonce = (modele.objects.listables().select_related("course", "profil")
               .filter(pk=id_).first())
    if annonce is None:
        raise Refus("cible_indisponible")
    return annonce


def cote(annonce):
    """Le demandeur est equipier s'il vise une equipe, et inversement."""
    return "equipier" if isinstance(annonce, AnnonceEquipe) else "equipe"


def _conversation_existante(course, profil_equipe, profil_equipier):
    if profil_equipe is None or profil_equipier is None:
        return None
    return Conversation.objects.filter(course=course, profil_equipe=profil_equipe,
                                       profil_equipier=profil_equipier).first()


def etat(user, annonce, profil_equipe_id=None) -> dict:
    """sans_profil, sans_annonce ou pret ; conversation existante et refus eventuel. ``user`` :
    membre connecte."""
    course = annonce.course
    resultat = {"etat": "sans_annonce", "conversation_id": None, "preremplissage": {},
                "profils_equipe": [], "raison_refus": None}
    if not course.inscriptions_ouvertes:
        resultat["raison_refus"] = "course_fermee"
    if annonce.auteur.pk == user.pk:
        resultat["raison_refus"] = "meme_compte"
    if cote(annonce) == "equipier":
        profil = ProfilEquipier.objects.filter(user=user).first()
        profil_equipe, profil_equipier = annonce.profil, profil
        modele = AnnonceEquipier
    else:
        resultat["profils_equipe"] = list(ProfilEquipe.objects.filter(responsable=user)
                                          .order_by("nom"))
        profil = next((p for p in resultat["profils_equipe"] if p.pk == profil_equipe_id),
                      None)
        profil_equipe, profil_equipier = profil, annonce.profil
        modele = AnnonceEquipe
    if profil is None:
        resultat["etat"] = "sans_profil" if not resultat["profils_equipe"] else "sans_annonce"
        return resultat
    existante = _conversation_existante(course, profil_equipe, profil_equipier)
    if existante is not None:
        resultat["conversation_id"] = existante.pk
        if existante.statut == "refusee":
            resultat["raison_refus"] = "conversation_refusee"
    a_une_annonce = modele.objects.non_closes().filter(profil=profil, course=course).exists()
    resultat["etat"] = "pret" if a_une_annonce else "sans_annonce"
    if not a_une_annonce:
        resultat["preremplissage"] = preremplissage(course, profil)
    return resultat


# --- Validation des blocs (memes regles que 2.3 et 2.4, sans rien enregistrer) ---

def _erreurs(prefixe, erreur):
    return {f"{prefixe}.{champ}": messages for champ, messages in erreur.message_dict.items()}


def _profil_non_enregistre(cote_, donnees):
    if cote_ == "equipier":
        profil = ProfilEquipier(**donnees)
        profil.full_clean(exclude=["user"], validate_constraints=False)
    else:
        profil = ProfilEquipe(**donnees)
        profil.full_clean(exclude=["responsable"], validate_constraints=False)
    return profil


def _annonce_non_enregistree(cote_, course, profil, donnees):
    donnees = dict(donnees)
    categories = donnees.pop("categories", [])
    if cote_ == "equipier":
        for champ in ("places", "sexe_recherche", "composition_h", "composition_f"):
            donnees.pop(champ, None)
        valides = valider_categories(course, categories, profil_equipier=profil)
        annonce = AnnonceEquipier(course=course, **donnees)
    else:
        valides = valider_categories(course, categories, places=donnees.get("places"),
                                     composition=(donnees.get("composition_h"),
                                                  donnees.get("composition_f")))
        annonce = AnnonceEquipe(course=course, **donnees)
    annonce.full_clean(exclude=["profil", "categories"], validate_constraints=False)
    return annonce, valides


def valider_blocs(cote_, course, profil_existant, donnees_profil, donnees_annonce):
    """-> (profil non enregistre ou existant, annonce non enregistree ou None, categories).
    Leve ValidationError avec des cles « bloc.champ »."""
    erreurs = {}
    profil = profil_existant
    if profil is None:
        try:
            profil = _profil_non_enregistre(cote_, donnees_profil or {})
        except ValidationError as erreur:
            erreurs.update(_erreurs(f"profil_{cote_}", erreur))
    annonce = categories = None
    if donnees_annonce is not None and profil is not None:
        try:
            annonce, categories = _annonce_non_enregistree(cote_, course, profil,
                                                           donnees_annonce)
        except ValidationError as erreur:
            erreurs.update(_erreurs("annonce", erreur))
    if erreurs:
        raise ValidationError(erreurs)
    return profil, annonce, categories


# --- Traitement ---

def champ_image(cote_):
    return "photo" if cote_ == "equipier" else "logo"


def _enregistrer(user, cote_, profil, annonce, categories, image=None):
    """``image`` (deja validee) n'est utilisee que si le profil est cree ici."""
    from moderation import limites

    if annonce is not None:
        limites.verifier(user, "annonce")
    if profil.pk is None:
        if cote_ == "equipier":
            profil.user = user
        else:
            profil.responsable = user
        if image is not None:
            getattr(profil, champ_image(cote_)).save(os.path.basename(image.name), image,
                                                     save=False)
        profil.save()
    if annonce is not None:
        annonce.profil = profil
        annonce.save()
        annonce.categories.set(categories)
        from matchmaking.services import notifier_changement

        notifier_changement(annonce)
    return profil


def _profils(cote_, cible_annonce, profil):
    if cote_ == "equipier":
        return cible_annonce.profil, profil
    return profil, cible_annonce.profil


def _sens(cote_):
    return Sens.EQUIPIER_VERS_EQUIPE if cote_ == "equipier" else Sens.EQUIPE_VERS_EQUIPIER


@transaction.atomic
def traiter(user, cible_annonce, donnees, image=None) -> int:
    """-> id de la conversation ouverte (ou reprise). ``user`` : membre connecte et verifie.

    ``image`` : photo ou logo du profil, ignoree si le profil existe deja."""
    course = cible_annonce.course
    cote_ = cote(cible_annonce)
    if not course.inscriptions_ouvertes:
        raise ContactRefuse("course_fermee")
    profil_existant = _profil_existant(user, cote_, donnees.get("profil_equipe_id"))
    modele = AnnonceEquipier if cote_ == "equipier" else AnnonceEquipe
    annonce_existante = (profil_existant is not None and modele.objects.non_closes().filter(
        profil=profil_existant, course=course).exists())
    donnees_annonce = None if annonce_existante else (donnees.get("annonce") or {})
    if profil_existant is not None:
        image = None
    profil, annonce, categories = _valider_avec_image(
        cote_, course, profil_existant, donnees.get(f"profil_{cote_}"), donnees_annonce, image)
    profil = _enregistrer(user, cote_, profil, annonce, categories, image)
    profil_equipe, profil_equipier = _profils(cote_, cible_annonce, profil)
    conversation = ouvrir_conversation(user, course, profil_equipe, profil_equipier,
                                       _sens(cote_), donnees.get("message") or "")
    return conversation.pk


def _valider_avec_image(cote_, course, profil_existant, donnees_profil, donnees_annonce, image):
    """valider_blocs, plus l'image : toutes les erreurs en une seule reponse."""
    erreurs_image = {}
    if image is not None:
        try:
            valider_image(image, f"profil_{cote_}.{champ_image(cote_)}")
        except ValidationError as erreur:
            erreurs_image = erreur.message_dict
    try:
        resultat = valider_blocs(cote_, course, profil_existant, donnees_profil,
                                 donnees_annonce)
    except ValidationError as erreur:
        raise ValidationError({**erreurs_image, **erreur.message_dict}) from erreur
    if erreurs_image:
        raise ValidationError(erreurs_image)
    return resultat


def _profil_existant(user, cote_, profil_equipe_id):
    if cote_ == "equipier":
        return ProfilEquipier.objects.filter(user=user).first()
    if profil_equipe_id is None:
        return None
    profil = ProfilEquipe.objects.filter(pk=profil_equipe_id, responsable=user).first()
    if profil is None:
        raise ValidationError({"profil_equipe_id": _("Équipe inconnue.")})
    return profil
