"""Conventions partagees par toutes les API (fiche 0.3, docs/api.md).

- ``public`` (authentification par defaut) : lecture ouverte a tous ; le jeton CSRF est
  exige sur les methodes modifiantes, meme pour un visiteur anonyme.
- ``session`` : membre connecte (cookie de session) ; CSRF exige sur les methodes modifiantes.
- ``membre_verifie`` : decorateur qui refuse (403) un compte dont l'e-mail n'est pas verifie.
- ``Conflit`` : 409 avec un code metier (``TransitionInterdite`` des annonces aussi) ;
- ``erreur_champ`` : erreur de validation metier (422) rattachee a un champ du formulaire ;
  ``erreurs_validation`` convertit celles de ``full_clean()``.
"""
from contextlib import contextmanager
from functools import wraps

from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from ninja.errors import HttpError, ValidationError
from ninja.openapi.views import openapi_json
from ninja.security import SessionAuth
from ninja.security.apikey import APIKeyCookie

from comptes.verification import email_verifie


class _Public(APIKeyCookie):
    """Laisse passer tout le monde, mais verifie le CSRF sur les methodes modifiantes."""

    param_name = settings.CSRF_COOKIE_NAME
    openapi_name = "csrf"

    def authenticate(self, request, key):
        return request.user if request.user.is_authenticated else True


public = _Public()
session = SessionAuth()


def membre_verifie(vue):
    @wraps(vue)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            raise HttpError(401, "Non connecté")
        if not email_verifie(request.user):
            raise HttpError(403, "Adresse e-mail non vérifiée")
        return vue(request, *args, **kwargs)

    return wrapper


class Conflit(Exception):
    """409 (ou ``statut``) avec un code metier : ``raise Conflit("profil_requis", "...", id=3)``.

    Reponse : ``{"detail": message, "code": code, ...extra}``.
    """

    def __init__(self, code: str, message: str = "", statut: int = 409, **extra):
        self.code, self.message, self.statut, self.extra = code, message or code, statut, extra
        super().__init__(self.message)


class ErreurMetier(ValidationError):
    """422 produite par le code metier : ses messages sont gardes tels quels (les erreurs de
    type Pydantic, elles, recoivent un message generique traduit, voir meetnroll/api.py)."""


def erreur_champ(champ: str, message: str, type: str = "value_error") -> ValidationError:
    """A lever dans une vue : ``raise erreur_champ("nom", "Ce nom est deja pris")``."""
    return ErreurMetier([{"loc": ["body", champ], "msg": message, "type": type}])


def erreurs_validation(erreur) -> ValidationError:
    """Convertit une ValidationError de Django (full_clean) en 422 par champ. Le code de
    l'erreur Django, s'il existe, devient le ``type`` (ex. ``inscriptions_closes``)."""
    details = []
    for champ, erreurs in erreur.error_dict.items():
        nom = "__all__" if champ == NON_FIELD_ERRORS else champ
        for e in erreurs:
            for message in e.messages:
                details.append({"loc": ["body", nom], "msg": str(message),
                                "type": e.code or "value_error"})
    return ErreurMetier(details)


@contextmanager
def erreurs_en_422():
    """``with erreurs_en_422(): service(...)`` : les erreurs de full_clean deviennent des 422."""
    try:
        yield
    except DjangoValidationError as erreur:
        raise erreurs_validation(erreur) from erreur


def docs_seulement_en_debug(vue):
    """La documentation interactive n'est servie que si DEBUG (verifie a chaque requete).

    ninja applique ce decorateur aussi au schema openapi.json, qui reste toujours disponible :
    il ne decrit que la forme de l'API, pas les donnees.
    """
    if getattr(vue, "func", None) is openapi_json:
        return vue

    @wraps(vue)
    def wrapper(request, *args, **kwargs):
        if not settings.DEBUG:
            raise Http404
        return vue(request, *args, **kwargs)

    return wrapper
