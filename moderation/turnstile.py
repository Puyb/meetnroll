"""Captcha Cloudflare Turnstile (fiche 4.1). Sans TURNSTILE_SECRET (dev, tests, e2e) : accepte."""
import json
import logging
import urllib.parse
import urllib.request

from allauth.account.adapter import get_adapter
from django.conf import settings
from django.core.exceptions import PermissionDenied

logger = logging.getLogger(__name__)
URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


class CaptchaInvalide(Exception):
    pass


def verifier_jeton(jeton, ip=None) -> bool:
    secret = getattr(settings, "TURNSTILE_SECRET", "")
    if not secret:
        return True
    if not jeton:
        return False
    donnees = {"secret": secret, "response": jeton}
    if ip:
        donnees["remoteip"] = ip
    try:
        with urllib.request.urlopen(URL, data=urllib.parse.urlencode(donnees).encode(),
                                    timeout=5) as reponse:
            return bool(json.load(reponse).get("success"))
    except (OSError, ValueError):
        # Cloudflare injoignable : refus prudent (fiche 4.1).
        logger.warning("Turnstile injoignable", exc_info=True)
        return False


def ip_client(request):
    """IP du client, lue comme les limites de debit d'allauth : l'entree de X-Forwarded-For ajoutee
    par le proxy de confiance (ALLAUTH_TRUSTED_PROXY_COUNT), jamais la premiere, que le client
    peut falsifier."""
    try:
        return get_adapter(request).get_client_ip(request)
    except PermissionDenied:
        return None


def exiger(request, jeton):
    """Leve CaptchaInvalide (400 captcha_invalide dans l'API)."""
    if not verifier_jeton(jeton, ip_client(request)):
        raise CaptchaInvalide
