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


class MoiIn(Schema):
    langue: Literal["fr", "en"]
