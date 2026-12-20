"""Service reserve aux majeurs (§9.2)."""
import datetime

from aides import choisir
from playwright.sync_api import expect


def test_inscription_sans_case_majeur(page):
    page.goto("/inscription")
    page.fill("[data-test=email-inscription]", "mineur@e2e.test")
    page.locator("[data-test=accepte-cgu] input").check()
    page.get_by_role("button", name="Créer mon compte").click()
    expect(page.locator("[data-test=erreur-majeur]")).to_contain_text("majeures")


def test_candidature_a_17_ans(page):
    page.goto("/courses/e2e-ouverte/equipes")
    page.get_by_role("link", name="Les Rouleurs").first.click()
    page.click("[data-test=contacter]")
    page.fill("[data-test=email]", "ado@e2e.test")
    page.locator("[data-test=majeur] input").check()
    page.locator("[data-test=accepte-cgu] input").check()
    page.fill("[data-test=pseudo]", "Ado")
    aujourd_hui = datetime.date.today()
    page.fill("[data-test=date_naissance]",
              aujourd_hui.replace(year=aujourd_hui.year - 17).isoformat())
    choisir(page, "#eq-sexe", "Homme")
    choisir(page, "#an-objectif", "Le fun sans recherche de résultat")
    page.fill("[data-test=message]", "Bonjour")
    page.click("[data-test=envoyer]")
    expect(page.locator("[data-test=erreur-date_naissance]")).to_contain_text("majeures")
