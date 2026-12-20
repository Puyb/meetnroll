"""Refus d'une conversation : saisie masquee des deux cotes, e-mail neutre a l'autre partie."""
import re

from aides import (
    accepter_dialogues,
    choisir,
    connexion_par_code,
    dernier_mail,
    maintenant_mailpit,
)
from playwright.sync_api import expect


def test_refus(acteurs):
    equipier = acteurs("equipier2").new_page()
    accepter_dialogues(equipier)
    connexion_par_code(equipier, "e2e-equipier2@e2e.test")
    equipier.goto("/courses/e2e-ouverte/equipes")
    equipier.get_by_role("link", name="Les Rouleurs").first.click()
    equipier.click("[data-test=contacter]")
    choisir(equipier, "#an-objectif", "Le fun sans recherche de résultat")
    equipier.fill("[data-test=message]", "Bonjour les Rouleurs")
    equipier.click("[data-test=envoyer]")
    equipier.locator("[data-test=envoye] a").click()
    expect(equipier).to_have_url(re.compile(r".*/moi/messages/\d+$"))
    conversation = equipier.url
    debut = maintenant_mailpit()
    equipier.click("[data-test=refuser]")
    expect(equipier.locator("[data-test=refusee]")).to_be_visible()
    expect(equipier.locator("[data-test=saisie]")).to_have_count(0)
    mail = dernier_mail("e2e-capitaine@e2e.test", "Conversation close", apres=debut)
    assert "refus" not in mail["Text"].lower()
    capitaine = acteurs("capitaine").new_page()
    connexion_par_code(capitaine, "e2e-capitaine@e2e.test")
    capitaine.goto(conversation)
    expect(capitaine.locator("[data-test=refusee]")).to_be_visible()
    expect(capitaine.locator("[data-test=saisie]")).to_have_count(0)
