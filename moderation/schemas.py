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


# --- Moderation par le proprietaire de la course (fiche 4.3) : ni e-mail, ni age, ni auteur
# de signalement, ni commentaire, ni message ---

class MotifIn(Schema):
    motif: str


class NoteIn(Schema):
    note: str = ""


class SuspensionResume(Schema):
    origine: str
    motif: str
    par_moi: bool
    cree_le: str
    levee_le: str | None
    maintenue_le: str | None
    a_examiner: bool
    peut_reviser: bool


class ElementModeration(Schema):
    type: str
    annonce_equipier: dict | None = None
    annonce_equipe: dict | None = None
    statut: str
    signalements_actifs: int
    motifs: dict[str, int]
    suspension: SuspensionResume | None = None
    historique: list[SuspensionResume]


class ModerationCourseOut(Schema):
    a_traiter: int
    signalees: list[ElementModeration]
    a_examiner: list[ElementModeration]
    suspendues: list[ElementModeration]
