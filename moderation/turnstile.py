"""Captcha Cloudflare Turnstile (fiche 4.1). Sans TURNSTILE_SECRET (dev, tests, e2e) : accepte."""
import json
import logging
import urllib.parse
import urllib.request

from django.conf import settings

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


def exiger(request, jeton):
    """Leve CaptchaInvalide (400 captcha_invalide dans l'API)."""
    ip = request.META.get("HTTP_X_FORWARDED_FOR", request.META.get("REMOTE_ADDR", ""))
    if not verifier_jeton(jeton, ip.split(",")[0].strip() or None):
        raise CaptchaInvalide
