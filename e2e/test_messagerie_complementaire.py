"""Reponse par e-mail depuis une autre adresse, puis blocage (tests chaines)."""
from aides import (
    accepter_dialogues,
    connexion_par_code,
    dernier_mail,
    jeton_reponse,
    maintenant_mailpit,
    repondre_par_email,
)
from playwright.sync_api import expect

etat = {}


def test_1_capitaine_propose_une_place(acteurs):
    page = acteurs("capitaine").new_page()
    connexion_par_code(page, "e2e-capitaine@e2e.test")
    page.goto("/courses/e2e-ouverte/equipiers")
    page.get_by_role("link", name="Publique").first.click()
    page.click("[data-test=contacter]")
    page.fill("[data-test=message]", "Une place pour vous chez les Rouleurs ?")
    page.click("[data-test=envoyer]")
    expect(page.locator("[data-test=envoye]")).to_be_visible()
    etat["conversation"] = page.locator("[data-test=envoye] a").get_attribute("href")


def test_2_reponse_depuis_une_autre_adresse(acteurs):
    mail = dernier_mail("e2e-public@e2e.test", "Les Rouleurs")
    debut = maintenant_mailpit()
    repondre_par_email("intrus@ailleurs.test", jeton_reponse(mail), "Je réponds d'ailleurs")
    explication = dernier_mail("e2e-public@e2e.test", "pas été transmise", apres=debut)
    assert "***@" in explication["Text"]
    page = acteurs("capitaine").new_page()
    page.goto(etat["conversation"])
    expect(page.locator("[data-test=message]", has_text="Je réponds d'ailleurs")).to_have_count(0)


def test_3_blocage(acteurs):
    page = acteurs("public").new_page()
    accepter_dialogues(page)
    connexion_par_code(page, "e2e-public@e2e.test")
    page.goto(etat["conversation"])
    page.click("[data-test=bloquer]")
    expect(page.locator("[data-test=saisie] textarea, textarea[data-test=saisie]")).to_be_disabled()
    capitaine = acteurs("capitaine").new_page()
    capitaine.goto(etat["conversation"])
    expect(capitaine.locator("textarea[data-test=saisie], [data-test=saisie] textarea")
           ).to_be_disabled()
    capitaine.goto("/courses/e2e-ouverte/equipiers")
    capitaine.get_by_role("link", name="Publique").first.click()
    capitaine.click("[data-test=contacter]")
    capitaine.fill("[data-test=message]", "Encore moi")
    capitaine.click("[data-test=envoyer]")
    expect(capitaine.locator("[data-test=refus-envoi]")).to_contain_text("pas possible")
