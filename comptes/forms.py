from django import forms
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class InscriptionForm(forms.Form):
    """Champs supplementaires de l'inscription (allauth ACCOUNT_SIGNUP_FORM_CLASS).

    En mode headless, allauth transmet ces champs du JSON POST .../auth/signup.
    """

    majeur = forms.BooleanField(
        label=_("Je certifie avoir 18 ans ou plus"),
        required=True,
        error_messages={"required": _("Meet and Roll est réservé aux personnes majeures.")},
    )
    langue = forms.ChoiceField(choices=settings.LANGUAGES, required=False)

    def signup(self, request, user):
        user.majeur_certifie_le = timezone.now()
        user.langue = self.cleaned_data.get("langue") or settings.LANGUAGE_CODE
        user.save(update_fields=["majeur_certifie_le", "langue"])
