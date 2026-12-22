"""Aides des tests de bout en bout : Mailpit, connexion par code, reponse par e-mail."""
import json
import os
import re
import time
import urllib.parse
import urllib.request
import uuid
from email.message import EmailMessage

from playwright.sync_api import expect

MAILPIT = os.environ.get("MAILPIT_URL", "http://mailpit:8025")
ECHANGES = "/echanges"
REPLY_DOMAIN = "reply.e2e.test"


def _api(chemin):
    with urllib.request.urlopen(f"{MAILPIT}{chemin}", timeout=10) as reponse:
        return json.load(reponse)


def dernier_mail(destinataire, sujet_contient="", attente=20, apres=None):
    """Dernier e-mail recu par ``destinataire`` dont le sujet contient le texte (reessaie)."""
    fin = time.time() + attente
    while time.time() < fin:
        requete = urllib.parse.quote(f'to:"{destinataire}"')
        for resume in _api(f"/api/v1/search?query={requete}&limit=50").get("messages", []):
            if sujet_contient.lower() in resume["Subject"].lower() and (
                    apres is None or resume["Created"] > apres):
                return _api(f"/api/v1/message/{resume['ID']}")
        time.sleep(0.5)
    raise AssertionError(f"Aucun e-mail « {sujet_contient} » pour {destinataire}")


def maintenant_mailpit():
    """Horodatage du dernier e-mail recu (pour attendre un e-mail plus recent)."""
    messages = _api("/api/v1/messages?limit=1").get("messages", [])
    return messages[0]["Created"] if messages else ""


def code_verification(mail):
    return re.search(r"^\s{4}(\S+)\s*$", mail["Text"], re.M).group(1)


def jeton_reponse(mail):
    adresses = [a["Address"] for a in mail.get("ReplyTo") or []]
    return re.search(r"r\+([0-9a-f]+)@", " ".join(adresses)).group(1)


def connexion_par_code(page, email, suite="/"):
    debut = maintenant_mailpit()
    page.goto(f"/connexion?next={urllib.parse.quote(suite)}")
    page.fill("[data-test=email-connexion]", email)
    page.get_by_role("button", name="Recevoir un code").click()
    expect(page).to_have_url(re.compile(r".*/connexion/code.*"))
    mail = dernier_mail(email, "code de connexion", apres=debut)
    page.fill("[data-test=code]", code_verification(mail))
    page.get_by_role("button", name="Valider").click()
    expect(page).not_to_have_url(re.compile(r".*/connexion.*"))


def creer_compte(page, email):
    """Sur /inscription (page commune, Q30) : creation du compte, puis code saisi sur la meme
    page ; le navigateur revient ensuite sur la page demandee (``next``)."""
    debut = maintenant_mailpit()
    expect(page).to_have_url(re.compile(r".*/inscription\?next=.*"))
    bloc = page.locator("[data-test=bloc-inscription]")
    bloc.locator("[data-test=email-inscription]").fill(email)
    bloc.locator("[data-test=majeur] input").check()
    bloc.locator("[data-test=accepte-cgu] input").check()
    bloc.get_by_role("button", name="Créer mon compte").click()
    mail = dernier_mail(email, "Confirmez votre adresse", apres=debut)
    page.fill("[data-test=code]", code_verification(mail))
    page.get_by_role("button", name="Valider").click()
    expect(page).not_to_have_url(re.compile(r".*/inscription.*"))


def repondre_par_email(expediteur, jeton, corps):
    """Depose une reponse .eml, traitee par releve_mails --fichier cote serveur."""
    message = EmailMessage()
    message["From"] = expediteur
    message["To"] = f"r+{jeton}@{REPLY_DOMAIN}"
    message["Subject"] = "Re: notification"
    message["Message-ID"] = f"<{uuid.uuid4().hex}@client.e2e.test>"
    message["Return-Path"] = f"<{expediteur}>"
    message.set_content(corps)
    chemin = f"{ECHANGES}/{uuid.uuid4().hex}.eml"
    with open(chemin + ".tmp", "wb") as fichier:
        fichier.write(message.as_bytes())
    os.rename(chemin + ".tmp", chemin)
    fin = time.time() + 20
    while os.path.exists(chemin) and time.time() < fin:
        time.sleep(0.5)


def choisir(page, selecteur, option):
    """Select de PrimeVue : ouvre la liste puis clique l'option."""
    page.locator(selecteur).locator("xpath=ancestor-or-self::*[contains(@class,'p-select')"
                                    " or contains(@class,'p-multiselect')][1]").click()
    page.locator(".p-select-overlay, .p-multiselect-overlay").get_by_role(
        "option", name=option, exact=True).click()
    page.keyboard.press("Escape")


def accepter_dialogues(page):
    page.on("dialog", lambda dialogue: dialogue.accept())
