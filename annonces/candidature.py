"""Candidature en une etape (fiche 2.9) : compte, profil, annonce et premier message en un seul
formulaire ; l'adresse est verifiee par un code saisi sur la meme page.

Une adresse deja inscrite recoit la meme reponse qu'une nouvelle (pas d'enumeration des
comptes) : un code de connexion lui est envoye, et rien n'est cree avant cette connexion.

La photo (equipier) ou le logo (equipe) facultatif ne sert que si la candidature cree le
profil ; pour une adresse deja inscrite, il est garde sur le ``MessageEnAttente``.
"""
import os

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from meetnroll.images import valider_image
from messagerie.models import Conversation, MessageEnAttente, Sens
from messagerie.recepteurs import CLE_SESSION
from messagerie.services import (
    ContactRefuse,
    _controles_ouverture,
    creer_message_en_attente,
    ouvrir_conversation,
)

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
    """anonyme, sans_profil, sans_annonce ou pret ; conversation existante et refus eventuel."""
    course = annonce.course
    resultat = {"etat": "anonyme", "conversation_id": None, "preremplissage": {},
                "profils_equipe": [], "raison_refus": None}
    if not course.inscriptions_ouvertes:
        resultat["raison_refus"] = "course_fermee"
    if not getattr(user, "is_authenticated", False):
        return resultat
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
def traiter(request, cible_annonce, donnees, image=None) -> dict:
    """-> {"statut": 201, "conversation_id"} ou {"statut": 202} (code envoye).

    ``image`` : photo ou logo du profil, ignoree si le profil existe deja."""
    course = cible_annonce.course
    cote_ = cote(cible_annonce)
    if not course.inscriptions_ouvertes:
        raise ContactRefuse("course_fermee")
    user = request.user if request.user.is_authenticated else None
    _verifier_compte(user, donnees.get("compte"))

    profil_existant = _profil_existant(user, cote_, donnees.get("profil_equipe_id"))
    modele = AnnonceEquipier if cote_ == "equipier" else AnnonceEquipe
    annonce_existante = (profil_existant is not None and modele.objects.non_closes().filter(
        profil=profil_existant, course=course).exists())
    donnees_annonce = None if annonce_existante else (donnees.get("annonce") or {})
    if profil_existant is not None:
        image = None
    profil, annonce, categories = _valider_avec_image(
        cote_, course, profil_existant, donnees.get(f"profil_{cote_}"), donnees_annonce, image)
    corps = donnees.get("message") or ""

    if user is not None:
        profil = _enregistrer(user, cote_, profil, annonce, categories, image)
        profil_equipe, profil_equipier = _profils(cote_, cible_annonce, profil)
        conversation = ouvrir_conversation(user, course, profil_equipe, profil_equipier,
                                           _sens(cote_), corps)
        return {"statut": 201, "conversation_id": conversation.pk}

    email = get_user_model().objects.normalize_email(donnees["compte"]["email"].strip())
    existant = _compte_existant(email)
    if existant is not None:
        _pour_compte_existant(request, existant, cible_annonce, cote_, donnees, corps, image)
    else:
        _pour_nouveau_compte(request, email, cible_annonce, cote_, profil, annonce, categories,
                             corps, image)
    return {"statut": 202}


def _verifier_compte(user, compte):
    """Bloc « compte » : obligatoire et complet sans session, interdit avec."""
    if user is not None:
        if compte:
            raise ValidationError({"compte": _("Vous êtes déjà connecté.")})
        return
    compte = compte or {}
    erreurs = {}
    if not (compte.get("email") or "").strip():
        erreurs["compte.email"] = [_("Indiquez votre adresse e-mail.")]
    if not compte.get("certifie_majeur"):
        erreurs["compte.certifie_majeur"] = [
            _("Meet and Roll est réservé aux personnes majeures.")]
    if not compte.get("accepte_cgu"):
        erreurs["compte.accepte_cgu"] = [
            _("Acceptez les CGU et la politique de confidentialité.")]
    if erreurs:
        raise ValidationError(erreurs)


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
    if user is None:
        return None
    if cote_ == "equipier":
        return ProfilEquipier.objects.filter(user=user).first()
    if profil_equipe_id is None:
        return None
    profil = ProfilEquipe.objects.filter(pk=profil_equipe_id, responsable=user).first()
    if profil is None:
        raise ValidationError({"profil_equipe_id": _("Équipe inconnue.")})
    return profil


def _compte_existant(email):
    from allauth.account.models import EmailAddress

    User = get_user_model()
    adresse = EmailAddress.objects.filter(email__iexact=email).select_related("user").first()
    if adresse is not None:
        return adresse.user
    return User.objects.filter(email__iexact=email).first()


def _pour_nouveau_compte(request, email, cible_annonce, cote_, profil, annonce, categories,
                         corps, image=None):
    from allauth.account.internal.flows.signup import complete_signup
    from allauth.account.models import EmailAddress

    User = get_user_model()
    user = User.objects.create_user(email=email, password=None,
                                    majeur_certifie_le=timezone.now(),
                                    langue=(getattr(request, "LANGUAGE_CODE", "fr") or "fr")[:2])
    user.accepter_cgu()
    EmailAddress.objects.create(user=user, email=email, primary=True, verified=False)
    profil = _enregistrer(user, cote_, profil, annonce, categories, image)
    profil_equipe, profil_equipier = _profils(cote_, cible_annonce, profil)
    creer_message_en_attente(user, cible_annonce.course, profil_equipe, profil_equipier,
                             _sens(cote_), corps)
    # Verification obligatoire : allauth envoie le code et met la session a l'etape
    # « verifier l'e-mail » (le code est saisi sur la meme page, voir confirmer_code).
    complete_signup(request, user=user)


def _pour_compte_existant(request, user, cible_annonce, cote_, donnees, corps, image=None):
    from allauth.account.internal.flows.login_by_code import LoginCodeVerificationProcess

    # Controles de la cible des maintenant (blocage, soi-meme...), avec les profils existants.
    profil = ProfilEquipier.objects.filter(user=user).first() if cote_ == "equipier" else None
    if profil is not None:
        profil_equipe, profil_equipier = _profils(cote_, cible_annonce, profil)
        try:
            _controles_ouverture(user, cible_annonce.course, profil_equipe, profil_equipier,
                                 _sens(cote_))
        except ContactRefuse as refus:
            if refus.code != "profil_requis":
                # Contact impossible : rien n'est garde, mais la reponse et l'envoi d'un code
                # restent identiques (rien n'est revele sur le compte).
                LoginCodeVerificationProcess.initiate(request=request, user=user,
                                                      email=user.email)
                return
    attente = MessageEnAttente.objects.create(
        expediteur=user, course=cible_annonce.course,
        profil_equipe=cible_annonce.profil if cote_ == "equipier" else None,
        profil_equipier=cible_annonce.profil if cote_ == "equipe" else None,
        sens=_sens(cote_), corps=corps,
        donnees={"cote": cote_, "profil": donnees.get(f"profil_{cote_}"),
                 "annonce": donnees.get("annonce")},
    )
    if image is not None:
        attente.image.save(os.path.basename(image.name), image, save=True)
    ids = request.session.get(CLE_SESSION, [])
    request.session[CLE_SESSION] = [*ids, attente.pk]
    LoginCodeVerificationProcess.initiate(request=request, user=user, email=user.email)


def materialiser(attente):
    """Adresse deja inscrite, apres la connexion par code : profil et annonce crees au besoin a
    partir du formulaire garde ; un profil existant est conserve."""
    user, course, donnees = attente.expediteur, attente.course, attente.donnees
    cote_ = donnees["cote"]
    if cote_ == "equipier":
        profil = ProfilEquipier.objects.filter(user=user).first()
        modele = AnnonceEquipier
    else:
        equipes = ProfilEquipe.objects.filter(responsable=user)
        profil = (equipes.filter(annonces__course=course).first() or equipes.first())
        modele = AnnonceEquipe
    annonce_existante = (profil is not None and modele.objects.non_closes().filter(
        profil=profil, course=course).exists())
    profil, annonce, categories = valider_blocs(
        cote_, course, profil, donnees.get("profil"),
        None if annonce_existante else (donnees.get("annonce") or {}))
    image = None
    if attente.image:
        try:
            with attente.image.open("rb") as fichier:
                image = ContentFile(fichier.read(), name=os.path.basename(attente.image.name))
        except OSError:
            pass  # fichier perdu : le profil est cree sans image
    profil = _enregistrer(user, cote_, profil, annonce, categories, image)
    # En memoire seulement : l'attente est supprimee juste apres (convertir_messages_en_attente).
    if cote_ == "equipier":
        attente.profil_equipier = profil
    else:
        attente.profil_equipe = profil


# --- Code recu par e-mail ---

def _vue_allauth(chemin):
    from django.urls import resolve

    return resolve(chemin).func


def confirmer_code(request, code) -> bool:
    """Transmet le code au flux allauth en cours (verification d'e-mail pour un nouveau compte,
    connexion par code pour une adresse deja inscrite) sans reveler lequel."""
    import json

    from allauth.account.internal.stagekit import get_pending_stage

    etape = get_pending_stage(request)
    if etape is None:
        return False
    if etape.key == "verify_email":
        chemin, corps = "/_allauth/browser/v1/auth/email/verify", {"key": code}
    elif etape.key == "login_by_code":
        chemin, corps = "/_allauth/browser/v1/auth/code/confirm", {"code": code}
    else:
        return False
    request._body = json.dumps(corps).encode()
    request.method = "POST"
    reponse = _vue_allauth(chemin)(request)
    return reponse.status_code == 200


def renvoyer_code(request) -> bool:
    import json

    from allauth.account.internal.stagekit import get_pending_stage

    etape = get_pending_stage(request)
    if etape is None:
        return False
    if etape.key == "verify_email":
        request._body = b"{}"
        reponse = _vue_allauth("/_allauth/browser/v1/auth/email/verify/resend")(request)
        return reponse.status_code == 200
    if etape.key == "login_by_code":
        request._body = json.dumps({"email": etape.login.user.email}).encode()
        reponse = _vue_allauth("/_allauth/browser/v1/auth/code/request")(request)
        return reponse.status_code in (200, 401)
    return False
