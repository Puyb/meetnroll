"""« Publier mon annonce » sans compte : inscription sur la page commune, puis retour direct
sur la publication de l'annonce."""
import re

from aides import code_verification, dernier_mail, maintenant_mailpit
from playwright.sync_api import expect


def test_publier_mon_annonce_sans_compte(page):
    debut = maintenant_mailpit()
    page.goto("/courses/e2e-ouverte")
    page.locator("[data-test=liens-publier]").get_by_role(
        "link", name="Publier mon annonce").click()

    expect(page).to_have_url(re.compile(r".*/inscription\?next=.*publier.*"))
    expect(page.locator("[data-test=bloc-connexion]")).to_be_visible()
    bloc = page.locator("[data-test=bloc-inscription]")
    bloc.locator("[data-test=email-inscription]").fill("e2e-nouveau@e2e.test")
    bloc.locator("[data-test=majeur] input").check()
    bloc.locator("[data-test=accepte-cgu] input").check()
    bloc.get_by_role("button", name="Créer mon compte").click()

    mail = dernier_mail("e2e-nouveau@e2e.test", "Confirmez votre adresse", apres=debut)
    page.fill("[data-test=code]", code_verification(mail))
    page.get_by_role("button", name="Valider").click()
    expect(page).to_have_url(re.compile(r".*/courses/e2e-ouverte/publier/equipier$"))
