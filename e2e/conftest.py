"""Configuration des tests de bout en bout (fiche 4.6)."""
import os

import pytest

BASE_URL = os.environ.get("BASE_URL", "http://django-e2e:8000")


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "base_url": BASE_URL, "locale": "fr-FR",
            "viewport": {"width": 390, "height": 900}}


@pytest.fixture(scope="module")
def acteurs(browser):
    """Un contexte de navigation (cookies propres) par acteur, partage dans un module."""
    contextes = {}

    def contexte(nom):
        if nom not in contextes:
            contextes[nom] = browser.new_context(base_url=BASE_URL, locale="fr-FR",
                                                 viewport={"width": 390, "height": 900})
        return contextes[nom]

    yield contexte
    for c in contextes.values():
        c.close()
