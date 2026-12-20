"""La fiche publique d'un equipier ne montre ni age, ni date de naissance, ni e-mail (§9.2)."""
import json

from playwright.sync_api import expect


def test_fiche_equipier_publique(page):
    reponses = []
    page.on("response", lambda r: reponses.append(r) if "/api/v1/" in r.url else None)
    page.goto("/courses/e2e-ouverte/equipiers")
    page.get_by_role("link", name="Publique").first.click()
    expect(page.locator("[data-test=fiche-equipier]")).to_contain_text("Femme")
    expect(page.locator("[data-test=fiche-equipier]")).to_contain_text("RC E2E")
    textes = page.content() + "".join(
        json.dumps(r.json()) for r in reponses if "json" in (r.header_value("content-type") or ""))
    assert "e2e-public@e2e.test" not in textes
    assert "date_naissance" not in textes
    html = page.request.get(page.url).text()
    assert '<meta name="robots" content="noindex">' in html
