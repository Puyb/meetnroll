import json

from django.test import TestCase

from annonces.schemas import CHAMPS_INTERDITS
from annonces.tests.test_non_fuite import cles_et_valeurs
from comptes.factories import UserFactory
from courses.factories import CourseFactory
from meetnroll.tests_outils import date_figee
from messagerie import services
from messagerie.factories import ConversationFactory


class Base(TestCase):
    def setUp(self):
        self.conversation = ConversationFactory()
        self.equipe = self.conversation.profil_equipe.responsable
        self.equipier = self.conversation.profil_equipier.user
        self.client.force_login(self.equipe)

    def url(self, suite=""):
        return f"/api/v1/messagerie/conversations/{self.conversation.pk}{suite}"

    def post(self, chemin, donnees=None):
        return self.client.post(chemin, donnees or {}, content_type="application/json")


class ListeEtDetailTests(Base):
    def test_liste(self):
        services.envoyer_message(self.equipier, self.conversation, "Deuxième message")
        donnees = self.client.get("/api/v1/messagerie/conversations").json()
        ligne = donnees["items"][0]
        self.assertEqual(ligne["mon_role"], "equipe")
        self.assertEqual(ligne["autre"]["nom"], self.conversation.profil_equipier.pseudo)
        self.assertEqual(ligne["non_lus"], 2)
        self.assertEqual(ligne["extrait"], "Deuxième message")
        self.assertEqual(self.client.get("/api/v1/messagerie/non-lus").json(), {"total": 2})
        self.post(self.url("/lu"))
        self.assertEqual(self.client.get("/api/v1/messagerie/non-lus").json(), {"total": 0})

    def test_conversation_d_un_autre_404(self):
        self.client.force_login(UserFactory(verifie=True))
        for suite in ("", "/messages"):
            self.assertEqual(self.client.get(self.url(suite)).status_code, 404)
        self.assertEqual(self.post(self.url("/messages"), {"corps": "x"}).status_code, 404)

    def test_detail_sans_fuite(self):
        donnees = self.client.get(self.url()).json()
        self.assertEqual(donnees["autre"]["equipier"]["pseudo"],
                         self.conversation.profil_equipier.pseudo)
        self.assertTrue(donnees["peut_accepter"]["possible"])
        cles, valeurs = cles_et_valeurs(donnees)
        self.assertFalse(cles & CHAMPS_INTERDITS)
        texte = json.dumps(valeurs)
        self.assertNotIn(self.equipier.email, texte)
        self.assertNotIn(self.conversation.profil_equipier.date_naissance.isoformat(), texte)

    def test_messages_et_ecriture(self):
        reponse = self.post(self.url("/messages"), {"corps": "Bienvenue"})
        self.assertEqual(reponse.status_code, 201)
        messages = self.client.get(self.url("/messages")).json()
        self.assertEqual([m["corps"] for m in messages], ["Bienvenue", "Bonjour !"])
        self.assertTrue(messages[0]["moi"])
        plus_anciens = self.client.get(self.url("/messages"), {"avant": messages[0]["id"]})
        self.assertEqual([m["corps"] for m in plus_anciens.json()], ["Bonjour !"])
        self.assertEqual(self.post(self.url("/messages"), {"corps": "  "}).json()["code"],
                         "corps_vide")


class DecisionsTests(Base):
    def test_acceptation_conclusion(self):
        donnees = self.post(self.url("/accepter")).json()
        self.assertTrue(donnees["j_ai_accepte"])
        self.assertTrue(donnees["peut_annuler_acceptation"]["possible"])
        self.client.force_login(self.equipier)
        donnees = self.client.get(self.url()).json()
        self.assertTrue(donnees["l_autre_a_accepte"])
        lignes = self.client.get("/api/v1/messagerie/conversations").json()["items"]
        self.assertTrue(lignes[0]["en_attente_de_moi"])
        donnees = self.post(self.url("/accepter")).json()
        self.assertEqual(donnees["statut"], "conclue")
        self.assertEqual(donnees["places_restantes"], 1)
        self.assertTrue(donnees["peut_ecrire"]["possible"])
        self.assertFalse(donnees["peut_refuser"]["possible"])

    def test_accepter_impossible_avec_code(self):
        annonce = self.conversation.annonce_equipe
        type(annonce).objects.filter(pk=annonce.pk).update(statut="pourvue", places=0)
        donnees = self.client.get(self.url()).json()
        self.assertEqual(donnees["peut_accepter"], {"possible": False, "code": "annonce_close"})
        self.assertEqual(self.post(self.url("/accepter")).json()["code"], "annonce_close")

    def test_refus(self):
        donnees = self.post(self.url("/refuser")).json()
        self.assertEqual(donnees["statut"], "refusee")
        self.assertTrue(donnees["refusee_par_moi"])
        self.client.force_login(self.equipier)
        donnees = self.client.get(self.url()).json()
        self.assertFalse(donnees["refusee_par_moi"])
        self.assertEqual(donnees["peut_ecrire"]["code"], "conversation_refusee")
        self.assertEqual(self.post(self.url("/archiver")).json()["archivee"], True)

    def test_blocage_et_deblocage(self):
        donnees = self.post(self.url("/bloquer")).json()
        self.assertTrue(donnees["a_bloque"])
        self.assertEqual(donnees["peut_ecrire"]["code"], "bloque")
        blocages = self.client.get("/api/v1/messagerie/blocages").json()
        self.assertEqual(blocages[0]["nom"], self.conversation.profil_equipier.pseudo)
        self.client.force_login(self.equipier)
        self.assertEqual(self.client.get(self.url()).json()["peut_ecrire"]["code"], "bloque")
        self.client.force_login(self.equipe)
        self.assertEqual(self.client.delete(
            f"/api/v1/messagerie/blocages/{blocages[0]['id']}").status_code, 204)
        self.assertTrue(self.client.get(self.url()).json()["peut_ecrire"]["possible"])

    def test_archivage_propre_a_chaque_participant(self):
        self.post(self.url("/archiver"))
        self.assertEqual(self.client.get("/api/v1/messagerie/conversations").json()["total"], 0)
        archivees = self.client.get("/api/v1/messagerie/conversations", {"archivees": True})
        self.assertEqual(archivees.json()["total"], 1)
        services.envoyer_message(self.equipier, self.conversation, "Réveil")
        self.assertEqual(self.client.get("/api/v1/messagerie/conversations").json()["total"], 1)

    def test_lecture_seule_apres_la_course(self):
        with date_figee(self.conversation.course.date_course):
            self.assertTrue(self.client.get(self.url()).json()["peut_ecrire"]["possible"])
        lendemain = self.conversation.course.date_course.toordinal() + 1
        import datetime
        with date_figee(datetime.date.fromordinal(lendemain)):
            donnees = self.client.get(self.url()).json()
        self.assertEqual(donnees["peut_ecrire"]["code"], "conversation_lecture_seule")

    def test_membre_supprime(self):
        services.envoyer_message(self.equipier, self.conversation, "Avant suppression")
        self.equipier.delete()
        donnees = self.client.get(self.url()).json()
        self.assertTrue(donnees["autre"]["membre_supprime"])
        messages = self.client.get(self.url("/messages")).json()
        self.assertTrue(messages[0]["auteur_supprime"])
        self.assertTrue(self.client.get("/api/v1/messagerie/conversations").json()["items"][0][
            "autre"]["membre_supprime"])

    def test_ouvrir_par_api(self):
        from annonces.factories import AnnonceEquipierFactory, ProfilEquipierFactory
        course = self.conversation.course
        profil = ProfilEquipierFactory()
        AnnonceEquipierFactory(course=course, profil=profil)
        reponse = self.post("/api/v1/messagerie/conversations", {
            "course_id": course.pk, "profil_equipe_id": self.conversation.profil_equipe_id,
            "profil_equipier_id": profil.pk, "corps": "On vous propose une place"})
        self.assertEqual(reponse.status_code, 201, reponse.content)
        self.assertTrue(CourseFactory)
