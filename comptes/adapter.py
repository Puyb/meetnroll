import json
from urllib.parse import urlencode

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core import context as contexte_allauth
from django.conf import settings
from django.contrib.auth import get_user_model
from django.template import TemplateDoesNotExist
from django.template.loader import get_template, render_to_string
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme

import mails


class AccountAdapter(DefaultAccountAdapter):
    """Adaptateur allauth : aucun mot de passe, e-mails via mails.envoyer (fiche 0.2)."""

    def save_user(self, request, user, form, commit=True):
        user = super().save_user(request, user, form, commit=False)
        user.set_unusable_password()
        if commit:
            user.save()
        return user

    def clean_email(self, email):
        """Inscription (l'adresse d'un compte ne se change pas) : une adresse bannie (fiche 4.3)
        est refusee avec un message generique, sans mentionner le bannissement."""
        from django import forms
        from django.utils.translation import gettext as _

        from moderation.bannissement import est_bannie

        email = super().clean_email(email).strip()
        if est_bannie(email):
            raise forms.ValidationError(_(
                "Cette adresse e-mail ne peut pas être utilisée sur Meet and Roll. "
                "Contactez-nous si vous pensez qu'il s'agit d'une erreur."))
        return email

    def send_account_already_exists_mail(self, email):
        """Inscription avec une adresse qui a deja un compte. La reponse de l'API reste celle
        d'une inscription (pas d'enumeration des comptes) ; l'e-mail invite a se connecter et
        ramene a la page demandee (« suivant »), par exemple la publication d'une annonce."""
        lien = _avec_suivant(f"{settings.SITE_URL}/connexion", contexte_allauth.request)
        self.send_mail("account/email/compte_existant", email, {"lien_connexion": lien})

    def _langue(self, email, contexte):
        user = contexte.get("user")
        if user is None:
            user = get_user_model().objects.filter(email__iexact=email).first()
        return getattr(user, "langue", None) or translation.get_language() or "fr", user

    def send_mail(self, template_prefix, email, context):
        langue, user = self._langue(email, context)
        nom = template_prefix.rsplit("/", 1)[-1]
        if nom == "unknown_account" and context.get("signup_url"):
            # Demande de code pour une adresse sans compte : le lien d'inscription ramene
            # aussi a la page demandee.
            context = {**context, "signup_url": _avec_suivant(context["signup_url"],
                                                              contexte_allauth.request)}
        contexte = {"email": email, **context}
        contexte.pop("request", None)
        try:
            get_template(f"mails/compte/{nom}.txt")
            gabarit = f"compte/{nom}"
        except TemplateDoesNotExist:
            # Autres e-mails d'allauth (rares) : on reprend son texte dans notre gabarit de base.
            requete = contexte_allauth.request
            with translation.override(langue):
                contexte["sujet"] = " ".join(
                    render_to_string(f"{template_prefix}_subject.txt", context).split()
                )
                contexte["corps"] = render_to_string(
                    f"{template_prefix}_message.txt", context, requete
                ).strip()
            gabarit = "compte/generique"
        mails.envoyer(
            destinataire=email,
            sujet=contexte.get("sujet", "Meet and Roll"),
            gabarit=gabarit,
            contexte=contexte,
            type="compte",
            langue=langue,
            utilisateur=user if getattr(user, "pk", None) else None,
        )


def _avec_suivant(url, requete):
    suivant = _suivant_de_la_requete(requete)
    return f"{url}?{urlencode({'next': suivant})}" if suivant else url


def _suivant_de_la_requete(requete):
    """« suivant » du corps JSON (inscription ou demande de code headless), seulement si c'est
    un chemin local."""
    try:
        suivant = json.loads(requete.body or b"{}").get("suivant")
    except (ValueError, AttributeError):
        return ""
    if (not isinstance(suivant, str) or not suivant.startswith("/")
            or not url_has_allowed_host_and_scheme(suivant, allowed_hosts=None)):
        return ""
    return suivant
