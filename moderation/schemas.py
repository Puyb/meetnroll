from typing import Literal

from ninja import Schema

from .models import CIBLES, Signalement

TypeCible = Literal[tuple(CIBLES)]
Motif = Literal[tuple(Signalement.Motif.values)]


class SignalementIn(Schema):
    type_cible: TypeCible
    id_cible: int
    motif: Motif
    commentaire: str = ""


class SignalementOut(Schema):
    id: int
    cree: bool
