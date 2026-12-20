"""Schemas de la messagerie (fiche 3.2). Jamais d'e-mail, d'age ni de date de naissance : les
profils passent par les schemas de conversation de 2.3 bis."""
import datetime

from ninja import Schema

from annonces.schemas import (
    AnnonceEquipePublic,
    AnnonceEquipierPublic,
    EquipePublic,
    EquipierConversation,
)


class CourseResume(Schema):
    id: int
    nom: str
    uid: str


class AutrePartieResume(Schema):
    nom: str
    image: str | None
    membre_supprime: bool


class ConversationLigne(Schema):
    id: int
    course: CourseResume
    mon_role: str
    autre: AutrePartieResume
    extrait: str
    dernier_message_le: datetime.datetime
    non_lus: int
    archivee: bool
    lecture_seule: bool
    statut: str
    en_attente_de_moi: bool


class PageConversations(Schema):
    items: list[ConversationLigne]
    total: int
    page: int


class EquipeConversation(EquipePublic):
    """Identique au public (fiche 2.3 bis)."""


class AutrePartie(Schema):
    membre_supprime: bool
    equipier: EquipierConversation | None = None
    equipe: EquipeConversation | None = None
    annonce_equipier: AnnonceEquipierPublic | None = None
    annonce_equipe: AnnonceEquipePublic | None = None


class Droit(Schema):
    possible: bool
    code: str | None = None


class ConversationDetail(Schema):
    id: int
    course: CourseResume
    mon_role: str
    sens_initial: str
    statut: str
    autre: AutrePartie
    peut_ecrire: Droit
    peut_accepter: Droit
    peut_annuler_acceptation: Droit
    peut_refuser: Droit
    j_ai_accepte: bool
    l_autre_a_accepte: bool
    conclue_le: datetime.datetime | None
    refusee_le: datetime.datetime | None
    refusee_par_moi: bool
    places_restantes: int | None
    archivee: bool
    a_bloque: bool


class MessageOut(Schema):
    id: int
    moi: bool
    role_auteur: str
    auteur_supprime: bool
    corps: str
    source: str
    piece_jointe_ignoree: bool
    cree_le: datetime.datetime


class NouvelleConversationIn(Schema):
    course_id: int
    profil_equipe_id: int
    profil_equipier_id: int
    corps: str
    turnstile_token: str | None = None  # exige seulement pour une nouvelle conversation


class CorpsIn(Schema):
    corps: str


class IdOut(Schema):
    id: int


class BlocageOut(Schema):
    id: int
    nom: str
    cree_le: datetime.datetime


class NonLusOut(Schema):
    total: int
