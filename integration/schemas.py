"""Schemas de l'API d'integration (fiche 7.2)."""
import datetime

from ninja import Schema


class CategorieEndurollerIn(Schema):
    code: str
    nom: str
    description: str = ""
    min_equipiers: int
    max_equipiers: int
    min_age: int | None = None
    sexe: str = ""


class CourseEndurollerIn(Schema):
    nom: str
    organisateur: str
    ville: str
    pays: str = ""
    url: str
    url_inscription: str = ""
    logo_url: str = ""
    description: str = ""
    date_course: datetime.date
    date_fermeture_inscriptions: datetime.date
    date_age: datetime.date | None = None
    enduroller_active: bool = False
    email_invitation: str
    categories: list[CategorieEndurollerIn] = []


class CourseEndurollerOut(Schema):
    uid: str
    url: str
    statut: str  # invitation_envoyee, proprietaire_existant ou mise_a_jour
    categories_orphelines: list[str]


class JetonIn(Schema):
    jeton: str


class CoursePrefillOut(Schema):
    uid: str
    nom: str
    visible: bool
    periode: str


class PrefillEquipeOut(Schema):
    course: CoursePrefillOut
    nom: str
    pays: str
    email: str
    categorie: int | None
    places: int | None
    composition_h: int | None
    composition_f: int | None
    profils_existants: list[int]


class TransfertIn(Schema):
    nom: str = ""
    prenom: str = ""
    consentement: bool = False


class TransfertResumeOut(Schema):
    etat: str
    consentement_le: datetime.datetime
    expire_le: datetime.datetime


class EtatTransfertOut(Schema):
    possible: bool
    equipe: str
    course: str
    transfert: TransfertResumeOut | None = None


class DonneesTransfertOut(Schema):
    nom: str
    prenom: str
    sexe: str
    date_de_naissance: datetime.date
    course: str


class EquipeEndurollerIn(Schema):
    nombre: int
    composition_h: int
    composition_f: int
    categorie: str = ""


class EquipeEndurollerOut(Schema):
    places: int
    statut: str
