"""Schemas de l'API des courses. Un schema par niveau de visibilite (docs/api.md).

Jamais dans un schema public : ``lien_organisation``, ``proprietaire``, ``active``,
``publiee``, ``modele``, ``enduroller_key`` (fiche 1.5).
"""
import datetime
from typing import Literal

from ninja import Schema

Periode = Literal["ouverte", "close", "terminee"]


def url_logo(course) -> str | None:
    return course.logo.url if course.logo else None


class CategoriePublicOut(Schema):
    nom: str
    code: str
    min_equipiers: int
    max_equipiers: int
    min_age: int | None
    max_age: int | None
    sexe: str
    patins: str
    description: str


class EpreuveOut(Schema):
    nom: str
    categories: list[CategoriePublicOut]


class CourseCarteOut(Schema):
    uid: str
    nom: str
    logo: str | None
    date_course: datetime.date
    ville: str
    pays: str
    periode: Periode
    nb_equipiers: int
    nb_equipes: int

    @staticmethod
    def resolve_logo(course):
        return url_logo(course)

    @staticmethod
    def resolve_pays(course):
        return course.pays.code or ""


class CoursePublicOut(CourseCarteOut):
    organisateur: str
    url: str
    url_inscription: str
    description: str
    date_fermeture_inscriptions: datetime.date
    epreuves: list[EpreuveOut]


class CourseTermineeOut(Schema):
    uid: str
    nom: str
    date_course: datetime.date
    periode: Periode
