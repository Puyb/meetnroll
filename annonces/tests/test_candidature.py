import json
import os
import re
import shutil
import tempfile

from allauth.account.models import EmailAddress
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
from messagerie.models import Blocage, Conversation, MessageEnAttente


def ans(n):
    jour = timezone.localdate()
    return str(jour.replace(year=jour.year - n))


PROFIL = {"pseudo": "Zoé", "date_naissance": ans(30), "sexe": "F", "langues": ["fr"],
          "pratiques": ["endurance"], "niveau": "confirme", "patins": "quad"}
EQUIPE = {"nom": "Les Rapides", "pays": "FR", "langues_acceptees": ["fr"],
          "pratiques": ["endurance"], "niveau": "confirme"}


def compte(email):
    return {"email": email, "certifie_majeur": True, "accepte_cgu": True}


def poster(client, corps, **fichiers):
    """multipart : partie JSON « donnees », plus « photo » ou « logo » facultatif."""
    return client.post("/api/v1/candidatures", {"donnees": json.dumps(corps), **fichiers})


def code_du_dernier_mail():
    return re.search(r"^\s{4}(\S+)\s*$", mail.outbox[-1].body, re.M).group(1)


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

    def fichiers_en_attente(self):
        dossier = os.path.join(self.medias, "candidatures")
        return os.listdir(dossier) if os.path.isdir(dossier) else []

    def code(self, valeur):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/v1/candidatures/code", {"code": valeur},
                                    content_type="application/json")


class AnonymeTests(Base):
    def test_parcours_complet_nouveau_compte(self):
        self.assertEqual(self.etat()["etat"], "anonyme")
        reponse = self.candidater(
            compte=compte("zoe@example.com"),
            profil_equipier=PROFIL,
            annonce={"objectif": "fun", "categories": [self.ouverte.pk], "publique": True})
        self.assertEqual(reponse.status_code, 202, reponse.content)
        self.assertEqual(reponse.json(), {"conversation_id": None, "verification_requise": True})
        annonce = AnnonceEquipier.objects.get()
        self.assertTrue(annonce.publique)
        self.assertNotIn(annonce, AnnonceEquipier.objects.listables())  # pas encore verifiee
        self.assertFalse(Conversation.objects.exists())
        self.assertEqual(MessageEnAttente.objects.count(), 1)
        self.assertIsNotNone(annonce.profil.user.majeur_certifie_le)

        self.assertEqual(self.code("FAUX00").status_code, 400)
        reponse = self.code(code_du_dernier_mail())
        self.assertEqual(reponse.status_code, 200, reponse.content)
        conversation = Conversation.objects.get()
        self.assertEqual(conversation.messages.get().corps, "Bonjour, je suis motivée !")
        self.assertFalse(MessageEnAttente.objects.exists())
        self.assertIn(annonce, AnnonceEquipier.objects.listables())
        self.assertEqual(self.client.get("/api/v1/moi").json()["email"], "zoe@example.com")

    def test_validations(self):
        reponse = self.candidater(
            compte={"email": "", "certifie_majeur": False},
            profil_equipier={**PROFIL, "date_naissance": ans(17)},
            annonce={"objectif": "fun"})
        erreurs = {e["loc"][-1] for e in reponse.json()["detail"]}
        self.assertEqual(reponse.status_code, 422)
        self.assertTrue({"compte.email", "compte.certifie_majeur"} <= erreurs)
        reponse = self.candidater(
            compte=compte("a@example.com"),
            profil_equipier={**PROFIL, "date_naissance": ans(17)},
            annonce={"objectif": "fun"})
        self.assertIn("profil_equipier.date_naissance",
                      {e["loc"][-1] for e in reponse.json()["detail"]})
        reponse = self.candidater(
            compte=compte("a@example.com"), profil_equipier=PROFIL,
            annonce={"objectif": "fun", "categories": [self.veteran.pk]})
        self.assertIn("annonce.categories", {e["loc"][-1] for e in reponse.json()["detail"]})
        self.assertFalse(ProfilEquipier.objects.exists())  # transaction annulee

    def test_adresse_deja_inscrite(self):
        existant = ProfilEquipierFactory(pseudo="Ancien", user=UserFactory(
            email="deja@example.com", verifie=True))
        reponse = self.candidater(
            compte=compte("DEJA@example.com"),
            profil_equipier=PROFIL, annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 202)
        self.assertEqual(reponse.json(), {"conversation_id": None, "verification_requise": True})
        self.assertEqual(ProfilEquipier.objects.count(), 1)  # rien n'est cree
        self.assertEqual(MessageEnAttente.objects.get().donnees["cote"], "equipier")
        reponse = self.code(code_du_dernier_mail())
        self.assertEqual(reponse.status_code, 200, reponse.content)
        conversation = Conversation.objects.get()
        self.assertEqual(conversation.profil_equipier, existant)  # profil existant conserve
        existant.refresh_from_db()
        self.assertEqual(existant.pseudo, "Ancien")
        self.assertTrue(AnnonceEquipier.objects.filter(profil=existant).exists())

    def test_attente_d_un_tiers_jamais_envoyee_a_une_autre_connexion(self):
        victime = UserFactory(email="victime@example.com", verifie=True)
        self.candidater(compte=compte("victime@example.com"),
                        profil_equipier=PROFIL, annonce={"objectif": "fun"})
        attente = MessageEnAttente.objects.get()
        # La victime se connecte plus tard, dans une autre session.
        from allauth.account.signals import user_logged_in
        from django.test import RequestFactory
        requete = RequestFactory().get("/")
        requete.session = {}
        with self.captureOnCommitCallbacks(execute=True):
            user_logged_in.send(sender=type(victime), request=requete, user=victime)
        self.assertTrue(MessageEnAttente.objects.filter(pk=attente.pk).exists())
        self.assertFalse(Conversation.objects.exists())

    def test_photo_nouveau_compte(self):
        reponse = self.candidater(fichiers={"photo": image(exif=True)},
                                  compte=compte("zoe@example.com"), profil_equipier=PROFIL,
                                  annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 202, reponse.content)
        photo = ProfilEquipier.objects.get().photo
        self.assertTrue(photo.name.startswith("profils/photos/"))
        self.assertTrue(os.path.exists(photo.path))
        self.assertEqual(self.fichiers_en_attente(), [])

    def test_image_invalide_avec_les_autres_erreurs(self):
        reponse = self.candidater(fichiers={"photo": image("GIF")},
                                  compte=compte("zoe@example.com"),
                                  profil_equipier={**PROFIL, "date_naissance": ans(17)},
                                  annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 422)
        erreurs = {e["loc"][-1] for e in reponse.json()["detail"]}
        self.assertTrue({"profil_equipier.photo", "profil_equipier.date_naissance"} <= erreurs)
        reponse = self.candidater(fichiers={"photo": image("GIF")},
                                  compte=compte("zoe@example.com"), profil_equipier=PROFIL,
                                  annonce={"objectif": "fun"})
        self.assertEqual({e["loc"][-1] for e in reponse.json()["detail"]},
                         {"profil_equipier.photo"})
        self.assertFalse(ProfilEquipier.objects.exists())

    def test_photo_adresse_deja_inscrite_sans_profil(self):
        UserFactory(email="deja@example.com", verifie=True)
        reponse = self.candidater(fichiers={"photo": image()}, compte=compte("deja@example.com"),
                                  profil_equipier=PROFIL, annonce={"objectif": "fun"})
        self.assertEqual(reponse.status_code, 202, reponse.content)
        self.assertFalse(ProfilEquipier.objects.exists())
        self.assertEqual(len(self.fichiers_en_attente()), 1)  # gardee jusqu'au code
        self.assertEqual(self.code(code_du_dernier_mail()).status_code, 200)
        profil = ProfilEquipier.objects.get()
        self.assertTrue(profil.photo.name.startswith("profils/photos/"))
        self.assertTrue(os.path.exists(profil.photo.path))
        self.assertTrue(Conversation.objects.exists())
        self.assertEqual(self.fichiers_en_attente(), [])  # supprimee avec l'attente

    def test_cote_equipe(self):
        cible = AnnonceEquipierFactory(course=self.course)
        reponse = self.client.get("/api/v1/candidatures/etat", {"annonce_equipier": cible.pk})
        self.assertEqual(reponse.json()["cote"], "equipe")
        with self.captureOnCommitCallbacks(execute=True):
            reponse = poster(self.client, {
                "cible": {"type": "annonce_equipier", "id": cible.pk},
                "compte": compte("capitaine@example.com"),
                "profil_equipe": EQUIPE,
                "annonce": {"objectif": "fun", "places": 2}, "message": "Rejoins-nous"},
                logo=image("PNG"), photo=image())
        self.assertEqual(reponse.status_code, 202, reponse.content)
        equipe = ProfilEquipe.objects.get(nom="Les Rapides")
        self.assertFalse(AnnonceEquipe.objects.get(profil=equipe).publique)
        self.assertTrue(equipe.logo.name.startswith("equipes/logos/"))  # la photo est ignoree
        self.assertEqual(self.code(code_du_dernier_mail()).status_code, 200)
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

    def test_compte_deja_connecte_refuse_le_bloc_compte(self):
        reponse = self.candidater(compte=compte("x@example.com"))
        self.assertEqual(reponse.status_code, 422)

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


class PurgeTests(Base):
    def test_compte_jamais_verifie_purge_avec_son_attente(self):
        self.candidater(compte=compte("fantome@example.com"),
                        profil_equipier=PROFIL, annonce={"objectif": "fun"})
        from django.contrib.auth import get_user_model
        get_user_model().objects.filter(email="fantome@example.com").update(
            date_joined=timezone.now() - timezone.timedelta(days=8))
        from django.core.management import call_command
        call_command("purge_comptes_non_verifies", stdout=open("/dev/null", "w"))
        self.assertFalse(MessageEnAttente.objects.exists())
        self.assertFalse(EmailAddress.objects.filter(email="fantome@example.com").exists())


class PurgeAttentesTests(Base):
    def test_attente_de_compte_existant_expiree(self):
        UserFactory(email="deja@example.com", verifie=True)
        self.candidater(compte=compte("deja@example.com"),
                        profil_equipier=PROFIL, annonce={"objectif": "fun"})
        MessageEnAttente.objects.update(cree_le=timezone.now() - timezone.timedelta(days=2))
        from django.core.management import call_command
        call_command("purge_comptes_non_verifies", stdout=open("/dev/null", "w"))
        self.assertFalse(MessageEnAttente.objects.exists())

    def test_image_supprimee_avec_l_attente(self):
        UserFactory(email="deja@example.com", verifie=True)
        self.candidater(fichiers={"photo": image()}, compte=compte("deja@example.com"),
                        profil_equipier=PROFIL, annonce={"objectif": "fun"})
        self.assertEqual(len(self.fichiers_en_attente()), 1)
        MessageEnAttente.objects.update(cree_le=timezone.now() - timezone.timedelta(days=2))
        from django.core.management import call_command
        with self.captureOnCommitCallbacks(execute=True):
            call_command("purge_comptes_non_verifies", stdout=open("/dev/null", "w"))
        self.assertEqual(self.fichiers_en_attente(), [])
