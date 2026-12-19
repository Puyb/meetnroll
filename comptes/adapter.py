from allauth.account.adapter import DefaultAccountAdapter
from allauth.core import context as contexte_allauth
from django.contrib.auth import get_user_model
from django.template import TemplateDoesNotExist
from django.template.loader import get_template, render_to_string
from django.utils import translation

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
        # Point d'accroche du refus des adresses bannies (fiche 4.3).
        return super().clean_email(email).strip()

    def _langue(self, email, contexte):
        user = contexte.get("user")
        if user is None:
            user = get_user_model().objects.filter(email__iexact=email).first()
        return getattr(user, "langue", None) or translation.get_language() or "fr", user

    def send_mail(self, template_prefix, email, context):
        langue, user = self._langue(email, context)
        nom = template_prefix.rsplit("/", 1)[-1]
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
