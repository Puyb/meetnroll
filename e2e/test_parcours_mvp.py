"""Parcours principal du MVP (fiche 4.6), en tests chaines dans un meme module."""
import datetime
import re

from aides import (
    accepter_dialogues,
    choisir,
    code_verification,
    connexion_par_code,
    dernier_mail,
    jeton_reponse,
    maintenant_mailpit,
    repondre_par_email,
)
from playwright.sync_api import expect

UID = "e2e-gabarit-2027"
COURSE = "Course E2E 2027"
VISITEUR = "e2e-visiteur@e2e.test"
etat = {}


def dans(jours):
    return (datetime.date.today() + datetime.timedelta(days=jours)).isoformat()


def test_1_creation_de_course(acteurs):
    page = acteurs("proprio").new_page()
    connexion_par_code(page, "e2e-proprio@e2e.test")
    page.goto("/mes-courses/nouvelle?source=e2e-gabarit-2026")
    expect(page.locator("[data-test=uid]")).to_have_value(UID)
    expect(page.locator("[data-test=nom]")).to_have_value(COURSE)
    page.fill("[data-test=date_course]", dans(60))
    page.fill("[data-test=date_fermeture]", dans(30))
    page.click("[data-test=enregistrer]")
    expect(page).to_have_url(re.compile(rf".*/mes-courses/{UID}$"))
    expect(page.locator("[data-test=badge-etat]")).to_have_text("En attente d'activation")
    page.click("[data-test=publier]")
    expect(page.locator("[data-test=depublier]")).to_be_visible()
    page.goto("/")
    expect(page.get_by_text(COURSE)).to_have_count(0)


def test_2_activation_par_l_admin(acteurs):
    debut = maintenant_mailpit()
    page = acteurs("admin").new_page()
    connexion_par_code(page, "e2e-admin@e2e.test", suite="/admin/")
    page.goto(f"/admin/courses/course/?q={UID}")
    page.get_by_role("link", name=COURSE).first.click()
    page.check("#id_active")
    page.click("input[name=_save]")
    expect(page.locator(".messagelist")).to_be_visible()
    mail = dernier_mail("e2e-proprio@e2e.test", "activée", apres=debut)
    assert COURSE in mail["Subject"]
    accueil = acteurs("visiteur").new_page()
    accueil.goto("/")
    carte = accueil.locator("[data-test=carte-course]", has_text=COURSE)
    expect(carte.locator("[data-test=bouton-equipes]")).to_be_visible()
    expect(carte.locator("[data-test=bouton-equipiers]")).to_be_visible()


def test_3_annonce_de_l_equipe(acteurs):
    page = acteurs("capitaine").new_page()
    connexion_par_code(page, "e2e-capitaine@e2e.test")
    page.goto(f"/courses/{UID}/publier/equipe")
    page.get_by_label("Sénior homme ou mixte").check()
    page.locator("#an-places").fill("2")
    choisir(page, "#an-objectif", "Le fun sans recherche de résultat")
    page.click("[data-test=envoyer-annonce]")
    expect(page.locator("[data-test=annonce-creee]")).to_be_visible()
    page.goto(f"/courses/{UID}/equipes")
    expect(page.locator("[data-test=carte-equipe]", has_text="Les Rouleurs")).to_be_visible()


def test_4_candidature_en_une_etape(acteurs):
    page = acteurs("visiteur").new_page()
    page.goto("/")
    page.locator("[data-test=carte-course]", has_text=COURSE).locator(
        "[data-test=bouton-equipes]").click()
    page.get_by_role("link", name="Les Rouleurs").first.click()
    page.click("[data-test=contacter]")
    expect(page.locator("[data-test=bloc-compte]")).to_be_visible()
    page.fill("[data-test=email]", VISITEUR)
    page.locator("[data-test=majeur] input").check()
    page.locator("[data-test=accepte-cgu] input").check()
    page.fill("[data-test=pseudo]", "Visiteur")
    page.fill("[data-test=date_naissance]", dans(-30 * 365 - 10))
    choisir(page, "#eq-sexe", "Homme")
    choisir(page, "#eq-langues", "Français")
    page.get_by_label("Endurance").first.check()
    choisir(page, "#eq-niveau", "Confirmé")
    choisir(page, "#eq-patins", "Roller en ligne")
    page.get_by_label("Sénior homme ou mixte").check()
    choisir(page, "#an-objectif", "Le plaisir d'une belle performance")
    expect(page.locator("[data-test=publique] input")).not_to_be_checked()
    page.fill("[data-test=message]", "Bonjour, je cherche une équipe pour cette course !")
    debut = maintenant_mailpit()
    page.click("[data-test=envoyer]")
    expect(page.locator("[data-test=etape-code]")).to_be_visible()
    url = page.url
    mail = dernier_mail(VISITEUR, "", apres=debut)
    page.fill("[data-test=code]", code_verification(mail))
    page.click("[data-test=valider-code]")
    expect(page.locator("[data-test=envoye]")).to_contain_text("Les Rouleurs")
    assert page.url == url  # meme page, sans changement de route


def test_5_conversation_cote_capitaine(acteurs):
    mail = dernier_mail("e2e-capitaine@e2e.test", "Visiteur")
    assert "via Meet and Roll" in mail["From"]["Name"]
    assert jeton_reponse(mail)
    page = acteurs("capitaine").new_page()
    page.goto("/moi/messages")
    page.locator("[data-test=conversation]", has_text="Visiteur").click()
    expect(page).to_have_url(re.compile(r".*/moi/messages/\d+"))
    etat["conversation"] = page.url.rsplit("/", 1)[-1]
    contenu = page.content()
    assert VISITEUR not in contenu
    assert dans(-30 * 365 - 10) not in contenu
    expect(page.locator("[data-test=messages]")).to_contain_text("je cherche une équipe")
    page.locator("[data-test=saisie]").fill("Bienvenue chez les Rouleurs !")
    page.click("[data-test=envoyer]")
    expect(page.locator("[data-test=messages]")).to_contain_text("Bienvenue chez les Rouleurs")


def test_6_reponse_par_email(acteurs):
    mail = dernier_mail(VISITEUR, "Les Rouleurs")
    repondre_par_email(VISITEUR, jeton_reponse(mail),
                       "Super, merci beaucoup !\n\n—— Répondez au-dessus de cette ligne ——\n"
                       "> Bienvenue chez les Rouleurs !")
    page = acteurs("capitaine").new_page()
    page.goto(f"/moi/messages/{etat['conversation']}")
    message = page.locator("[data-test=message]", has_text="Super, merci beaucoup")
    expect(message).to_be_visible()
    expect(message.locator(".mnr-email")).to_have_count(1)
    expect(page.locator("[data-test=message]", has_text="Répondez au-dessus")).to_have_count(0)


def test_7_double_acceptation(acteurs):
    capitaine = acteurs("capitaine").new_page()
    accepter_dialogues(capitaine)
    capitaine.goto(f"/moi/messages/{etat['conversation']}")
    debut = maintenant_mailpit()
    capitaine.click("[data-test=accepter]")
    expect(capitaine.locator("[data-test=attente]")).to_be_visible()
    mail = dernier_mail(VISITEUR, "vous propose de rejoindre", apres=debut)
    assert f"/moi/messages/{etat['conversation']}" in mail["Text"]
    visiteur = acteurs("visiteur").new_page()
    accepter_dialogues(visiteur)
    visiteur.goto(f"/moi/messages/{etat['conversation']}")
    expect(visiteur.locator("[data-test=proposition]")).to_be_visible()
    debut = maintenant_mailpit()
    visiteur.click("[data-test=accepter]")
    expect(visiteur.locator("[data-test=conclue]")).to_contain_text("Vous faites équipe")
    dernier_mail(VISITEUR, "Vous faites équipe", apres=debut)
    dernier_mail("e2e-capitaine@e2e.test", "Vous faites équipe", apres=debut)
    capitaine.reload()
    expect(capitaine.locator("[data-test=conclue]")).to_be_visible()
    liste = capitaine.request.get(f"/api/v1/courses/{UID}/annonces-equipes").json()
    assert liste["items"][0]["places"] == 1
    visiteur.goto("/moi/annonces")
    expect(visiteur.locator("[data-test=statut]").first).to_have_text("Pourvue")
    visiteur.goto(f"/moi/messages/{etat['conversation']}")
    visiteur.locator("[data-test=saisie]").fill("À samedi !")
    visiteur.click("[data-test=envoyer]")
    expect(visiteur.locator("[data-test=messages]")).to_contain_text("À samedi")


def test_8_equipe_complete(acteurs):
    page = acteurs("equipier2").new_page()
    accepter_dialogues(page)
    connexion_par_code(page, "e2e-equipier2@e2e.test")
    page.goto(f"/courses/{UID}/equipes")
    page.get_by_role("link", name="Les Rouleurs").first.click()
    page.click("[data-test=contacter]")
    choisir(page, "#an-objectif", "Le fun sans recherche de résultat")
    page.fill("[data-test=message]", "Il vous reste une place ?")
    page.click("[data-test=envoyer]")
    expect(page.locator("[data-test=envoye]")).to_be_visible()
    page.locator("[data-test=envoye] a").click()
    page.click("[data-test=accepter]")
    expect(page.locator("[data-test=attente]")).to_be_visible()
    conversation = page.url.rsplit("/", 1)[-1]
    capitaine = acteurs("capitaine").new_page()
    accepter_dialogues(capitaine)
    capitaine.goto(f"/moi/messages/{conversation}")
    capitaine.click("[data-test=accepter]")
    expect(capitaine.locator("[data-test=conclue]")).to_be_visible()
    capitaine.goto(f"/courses/{UID}/equipes")
    expect(capitaine.locator("[data-test=liste-vide]")).to_be_visible()
