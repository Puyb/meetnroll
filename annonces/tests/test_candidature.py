import json
import os
import shutil
import tempfile

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from annonces.factories import (
    AnnonceEquipeFactory,
    AnnonceEquipierFactory,
    ProfilEquipeFactory,
    ProfilEquipierFactory,
)
from annonces.models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier
from annonces.tests.test_api_profils import image
from comptes.factories import UserFactory
from courses.factories import CategorieFactory, CourseFactory
from messagerie.models import Blocage, Conversation


def ans(n):
    jour = timezone.localdate()
    return str(jour.replace(year=jour.year - n))


PROFIL = {"pseudo": "Zoé", "date_naissance": ans(30), "sexe": "F", "langues": ["fr"],
          "pratiques": ["endurance"], "niveau": "confirme", "patins": "quad"}
EQUIPE = {"nom": "Les Rapides", "pays": "FR", "langues_acceptees": ["fr"],
          "pratiques": ["endurance"], "niveau": "confirme"}


def poster(client, corps, **fichiers):
    """multipart : partie JSON « donnees », plus « photo » ou « logo » facultatif."""
    return client.post("/api/v1/candidatures", {"donnees": json.dumps(corps), **fichiers})


@override_settings(MAILS_SYNCHRONES=True)
class Base(TestCase):
    def setUp(self):
        self.course = CourseFactory(uid="roller")
        self.veteran = CategorieFactory(course=self.course, code="VEX", min_age=40)
        self.ouverte = CategorieFactory(course=self.course, code="OPN")
        self.cible = AnnonceEquipeFactory(course=self.course, places=2)
        self.medias = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.medias, ignore_errors=True)
        reglage = override_settings(MEDIA_ROOT=self.medias)
        reglage.enable()
        self.addCleanup(reglage.disable)

    def etat(self, **params):
        params = params or {"annonce_equipe": self.cible.pk}
        reponse = self.client.get("/api/v1/candidatures/etat", params)
        self.assertEqual(reponse.status_code, 200, reponse.content)
        return reponse.json()

    def candidater(self, fichiers=None, **donnees):
        corps = {"cible": {"type": "annonce_equipe", "id": self.cible.pk},
                 "message": "Bonjour, je suis motivée !", **donnees}
        with self.captureOnCommitCallbacks(execute=True):
            return poster(self.client, corps, **(fichiers or {}))


class AccesTests(Base):
    """Q33 : la candidature est reservee aux membres connectes dont l'adresse est verifiee."""

    def test_visiteur_et_adresse_non_verifiee_refuses(self):
        corps = {"cible": {"type": "annonce_equipe", "id": self.cible.pk},
                 "compte": {"email": "zoe@example.com", "certifie_majeur": True,
                            "accepte_cgu": True},
                 "profil_equipier": PROFIL, "annonce": {"objectif": "fun"}, "message": "Salut"}
        for user, statut in ((None, 401), (UserFactory(), 403)):
            if user is not None:
                self.client.force_login(user)
            reponse = self.client.get("/api/v1/candidatures/etat",
                                      {"annonce_equipe": self.cible.pk})
            self.assertEqual(reponse.status_code, statut)
            with self.captureOnCommitCallbacks(execute=True):
                self.assertEqual(poster(self.client, corps).status_code, statut)
        self.assertFalse(ProfilEquipier.objects.exists())
        self.assertFalse(Conversation.objects.exists())
        self.assertEqual(mail.outbox, [])
        for chemin in ("/api/v1/candidatures/code", "/api/v1/candidatures/code/renvoyer"):
            self.assertEqual(self.client.post(chemin, {"code": "123456"},
                                              content_type="application/json").status_code, 404)


class NouveauProfilTests(Base):
    """Membre connecte sans profil : profil, annonce et message en un seul envoi."""

    def setUp(self):
        super().setUp()
        self.client.force_login(UserFactory(verifie=True))

    def test_parcours_complet(self):
        self.assertEqual(self.etat()["etat"], "sans_profil")
        reponse = self.candidater(
            profil_equipier=PROFIL,
            annonce={"objectif": "fun", "categories": [self.ouverte.pk], "publique": True})
        self.assertEqual(reponse.status_code, 201, reponse.content)
        annonce = AnnonceEquipier.objects.get()
        self.assertTrue(annonce.publique)
        self.assertIn(annonce, AnnonceEquipier.objects.listables())
        conversation = Conversation.objects.get(pk=reponse.json()["conversation_id"])
        self.assertEqual(conversation.messages.get().corps, "Bonjour, je suis motivée !")

    def test_validations(self):
        reponse = self.candidater(profil_equipier={**PROFIL, "date_naissance": ans(17)},
                                  annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 422)
        self.assertIn("profil_equipier.date_naissance",
                      {e["loc"][-1] for e in reponse.json()["detail"]})
        reponse = self.candidater(profil_equipier=PROFIL,
                                  annonce={"objectif": "fun", "categories": [self.veteran.pk]})
        self.assertIn("annonce.categories", {e["loc"][-1] for e in reponse.json()["detail"]})
        self.assertFalse(ProfilEquipier.objects.exists())  # transaction annulee

    def test_photo(self):
        reponse = self.candidater(fichiers={"photo": image(exif=True)}, profil_equipier=PROFIL,
                                  annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 201, reponse.content)
        photo = ProfilEquipier.objects.get().photo
        self.assertTrue(photo.name.startswith("profils/photos/"))
        self.assertTrue(os.path.exists(photo.path))

    def test_image_invalide_avec_les_autres_erreurs(self):
        reponse = self.candidater(fichiers={"photo": image("GIF")},
                                  profil_equipier={**PROFIL, "date_naissance": ans(17)},
                                  annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 422)
        erreurs = {e["loc"][-1] for e in reponse.json()["detail"]}
        self.assertTrue({"profil_equipier.photo", "profil_equipier.date_naissance"} <= erreurs)
        reponse = self.candidater(fichiers={"photo": image("GIF")}, profil_equipier=PROFIL,
                                  annonce={"objectif": "fun"})
        self.assertEqual({e["loc"][-1] for e in reponse.json()["detail"]},
                         {"profil_equipier.photo"})
        self.assertFalse(ProfilEquipier.objects.exists())

    def test_cote_equipe(self):
        cible = AnnonceEquipierFactory(course=self.course)
        etat = self.etat(annonce_equipier=cible.pk)
        self.assertEqual((etat["cote"], etat["etat"]), ("equipe", "sans_profil"))
        with self.captureOnCommitCallbacks(execute=True):
            reponse = poster(self.client, {
                "cible": {"type": "annonce_equipier", "id": cible.pk},
                "profil_equipe": EQUIPE,
                "annonce": {"objectif": "fun", "places": 2}, "message": "Rejoins-nous"},
                logo=image("PNG"), photo=image())
        self.assertEqual(reponse.status_code, 201, reponse.content)
        equipe = ProfilEquipe.objects.get(nom="Les Rapides")
        self.assertFalse(AnnonceEquipe.objects.get(profil=equipe).publique)
        self.assertTrue(equipe.logo.name.startswith("equipes/logos/"))  # la photo est ignoree
        self.assertEqual(Conversation.objects.get().sens_initial, "equipe_vers_equipier")


class ConnecteTests(Base):
    def setUp(self):
        super().setUp()
        self.profil = ProfilEquipierFactory(date_naissance=ans(30))
        self.client.force_login(self.profil.user)

    def test_etats(self):
        self.client.force_login(UserFactory(verifie=True))
        self.assertEqual(self.etat()["etat"], "sans_profil")
        self.client.force_login(self.profil.user)
        self.assertEqual(self.etat()["etat"], "sans_annonce")
        AnnonceEquipierFactory(profil=self.profil, course=self.course)
        self.assertEqual(self.etat()["etat"], "pret")

    def test_sans_annonce_puis_pret(self):
        refuse = self.candidater(message="x")
        self.assertIn("annonce.objectif", {e["loc"][-1] for e in refuse.json()["detail"]})
        reponse = self.candidater(annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 201, reponse.content)
        conversation = Conversation.objects.get(pk=reponse.json()["conversation_id"])
        self.assertFalse(conversation.annonce_equipier.publique)
        # Deuxieme fois : etat « pret », meme conversation.
        etat = self.etat()
        self.assertEqual((etat["etat"], etat["conversation_id"]), ("pret", conversation.pk))
        self.assertEqual(self.candidater().json()["conversation_id"], conversation.pk)
        self.assertEqual(conversation.messages.count(), 2)

    def test_refus(self):
        AnnonceEquipierFactory(profil=self.profil, course=self.course)
        Blocage.objects.create(user=self.cible.auteur, bloque=self.profil.user)
        reponse = self.candidater()
        self.assertEqual((reponse.status_code, reponse.json()["code"]), (409, "bloque"))
        self.client.force_login(self.cible.auteur)
        self.assertEqual(self.etat()["raison_refus"], "meme_compte")
        privee = AnnonceEquipeFactory(publique=False)
        self.assertEqual(self.client.get("/api/v1/candidatures/etat",
                                         {"annonce_equipe": privee.pk}).status_code, 404)

    def test_choix_du_profil_d_equipe(self):
        cible = AnnonceEquipierFactory(course=self.course)
        equipe = ProfilEquipeFactory(responsable=self.profil.user)
        etat = self.client.get("/api/v1/candidatures/etat",
                               {"annonce_equipier": cible.pk}).json()
        self.assertEqual(etat["etat"], "sans_annonce")
        self.assertEqual([p["id"] for p in etat["profils_equipe"]], [equipe.pk])
        reponse = poster(self.client, {
            "cible": {"type": "annonce_equipier", "id": cible.pk}, "profil_equipe_id": equipe.pk,
            "annonce": {"objectif": "fun", "places": 1}, "message": "Viens !"},
            logo=image("PNG"))
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertEqual(ProfilEquipe.objects.count(), 2)  # la cible + la mienne
        equipe.refresh_from_db()
        self.assertFalse(equipe.logo)  # profil existant : l'image est ignoree
