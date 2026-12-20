"""Desactivation puis reactivation d'une annonce par son auteur."""
from aides import accepter_dialogues, connexion_par_code
from playwright.sync_api import expect


def test_desactiver_puis_reactiver(page):
    accepter_dialogues(page)
    connexion_par_code(page, "e2e-public@e2e.test")
    page.goto("/moi/annonces")
    annonce = page.locator("[data-test=mon-annonce]", has_text="Mon annonce")
    annonce.locator("[data-test=action-desactiver]").click()
    expect(annonce.locator("[data-test=statut]")).to_have_text("Désactivée")
    page.goto("/courses/e2e-ouverte/equipiers")
    expect(page.get_by_role("link", name="Publique")).to_have_count(0)
    page.goto("/moi/annonces")
    page.locator("[data-test=mon-annonce]", has_text="Mon annonce").locator(
        "[data-test=action-reactiver]").click()
    page.goto("/courses/e2e-ouverte/equipiers")
    expect(page.get_by_role("link", name="Publique").first).to_be_visible()
