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
    accepte_cgu = forms.BooleanField(
        required=True,
        error_messages={"required": _(
            "Acceptez les CGU et la politique de confidentialité pour créer un compte.")},
    )
    langue = forms.ChoiceField(choices=settings.LANGUAGES, required=False)
    turnstile = forms.CharField(required=False)
    # Page demandee avant l'inscription (« next ») : reprise dans l'e-mail envoye quand
    # l'adresse a deja un compte (AccountAdapter.send_account_already_exists_mail).
    suivant = forms.CharField(required=False, max_length=500)

    def clean_turnstile(self):
        from moderation.turnstile import verifier_jeton

        jeton = self.cleaned_data.get("turnstile")
        if not verifier_jeton(jeton):
            raise forms.ValidationError(_("Vérification anti-robot échouée, réessayez."),
                                        code="captcha_invalide")
        return jeton

    def signup(self, request, user):
        user.majeur_certifie_le = timezone.now()
        user.langue = self.cleaned_data.get("langue") or settings.LANGUAGE_CODE
        user.accepter_cgu(save=False)
        user.save(update_fields=["majeur_certifie_le", "langue", "cgu_version",
                                 "cgu_acceptees_le"])
