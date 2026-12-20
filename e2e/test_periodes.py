"""Periodes d'une course (§4.1) : inscriptions closes, course terminee."""
from playwright.sync_api import expect


def test_course_aux_inscriptions_closes(page):
    page.goto("/")
    carte = page.locator("[data-test=carte-course]", has_text="Course E2E fermée")
    expect(carte.locator("[data-test=inscriptions-closes]")).to_be_visible()
    page.goto("/courses/e2e-fermee")
    expect(page.locator("[data-test=inscriptions-closes]")).to_be_visible()
    expect(page.locator("[data-test=liens-publier]")).to_have_count(0)


def test_course_terminee(page):
    page.goto("/")
    expect(page.get_by_text("Course E2E terminée")).to_have_count(0)
    page.goto("/courses/e2e-terminee")
    expect(page.locator("[data-test=course-terminee]")).to_contain_text("terminée")
