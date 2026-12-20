from typing import Literal

from ninja import Schema


class SanteOut(Schema):
    ok: bool


class MoiOut(Schema):
    """Le seul schema qui contient une adresse e-mail : celle du compte connecte."""

    id: int
    email: str
    email_verifie: bool
    langue: str
    est_admin: bool
    email_suspendu: bool = False
    cgu_a_accepter: bool = False


class PreferencesOut(Schema):
    frequence_suggestions: str
    emails_retour_course: bool


class PreferencesIn(Schema):
    frequence_suggestions: Literal["jamais", "hebdomadaire", "quotidienne"] | None = None
    emails_retour_course: bool | None = None


class MoiIn(Schema):
    langue: Literal["fr", "en", "de", "it"]


class CodeIn(Schema):
    code: str


class OkOut(Schema):
    ok: bool


class ConfirmationIn(Schema):
    confirmation: str
