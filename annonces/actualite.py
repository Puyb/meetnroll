"""Rappels d'actualite des annonces et liens d'action signes (fiche 2.8).

Les liens des e-mails ouvrent une page de la SPA qui demande une confirmation : l'action est
faite par un POST, jamais par le GET du lien (les scanners des messageries suivent les liens).
"""
import datetime

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.utils import timezone

from .choix import StatutAnnonce
from .models import AnnonceEquipe, AnnonceEquipier

ACTIONS = ("confirmer", "desactiver", "reactiver")
MODELES = {"equipier": AnnonceEquipier, "equipe": AnnonceEquipe}


def type_annonce(annonce) -> str:
    return "equipier" if isinstance(annonce, AnnonceEquipier) else "equipe"


def _sel(action):
    return f"annonces.actualite.{action}"


def jeton(annonce, action) -> str:
    """Jeton signe et horodate ; un sel par action."""
    return signing.dumps({"t": type_annonce(annonce), "id": annonce.pk, "a": action},
                         salt=_sel(action), compress=True)


class JetonInvalide(Exception):
    def __init__(self, expire=False):
        self.expire = expire
        super().__init__("expire" if expire else "invalide")


def lire_jeton(valeur):
    """-> (annonce, action). JetonInvalide si falsifie, inconnu ou expire."""
    duree = datetime.timedelta(days=settings.LIEN_ACTUALITE_VALIDITE_JOURS)
    expire = False
    for action in ACTIONS:
        try:
            donnees = signing.loads(valeur, salt=_sel(action), max_age=duree)
        except signing.SignatureExpired:
            expire = True
            continue
        except signing.BadSignature:
            continue
        modele = MODELES.get(donnees.get("t"))
        if donnees.get("a") != action or modele is None:
            break
        annonce = modele.objects.select_related("course").filter(pk=donnees.get("id")).first()
        if annonce is None:
            break
        return annonce, action
    raise JetonInvalide(expire=expire)


def executer(annonce, action):
    if action == "confirmer":
        from comptes.activite import noter

        annonce.confirmer_actualite()
        noter(annonce.auteur)
    elif action == "desactiver":
        annonce.desactiver(par="auteur")
    else:
        annonce.reactiver()


def envoyer_rappels(maintenant=None) -> dict:
    """Rappel apres RAPPEL_ACTUALITE_JOURS sans confirmation ; desactivation apres
    RAPPELS_AVANT_DESACTIVATION rappels sans reponse. Idempotent dans la journee."""
    from . import notifications

    maintenant = maintenant or timezone.now()
    seuil = maintenant - datetime.timedelta(days=settings.RAPPEL_ACTUALITE_JOURS)
    bilan = {"rappels": 0, "desactivees": 0}
    for modele in MODELES.values():
        candidates = modele.objects.filter(
            statut=StatutAnnonce.ACTIVE,
            course__date_fermeture_inscriptions__gt=timezone.localdate(),
            confirmee_le__lt=seuil,
        ).values_list("pk", flat=True)
        for pk in candidates:
            with transaction.atomic():
                annonce = (modele.objects.select_for_update().select_related("course")
                           .get(pk=pk))
                reference = max(annonce.confirmee_le, annonce.dernier_rappel_le
                                or annonce.confirmee_le)
                if annonce.statut != StatutAnnonce.ACTIVE or reference >= seuil:
                    continue
                if annonce.rappels_sans_reponse < settings.RAPPELS_AVANT_DESACTIVATION:
                    annonce.rappels_sans_reponse += 1
                    annonce.dernier_rappel_le = maintenant
                    annonce.save(update_fields=["rappels_sans_reponse", "dernier_rappel_le",
                                                "modifie_le"])
                    notifications.rappel_actualite(annonce)
                    bilan["rappels"] += 1
                else:
                    annonce.desactiver(par="rappels")
                    notifications.annonce_desactivee_auto(annonce)
                    bilan["desactivees"] += 1
    return bilan


def expirer_annonces() -> int:
    """Annonces actives ou desactivees d'une course aux inscriptions closes -> expirees."""
    total = 0
    for modele in MODELES.values():
        pks = modele.objects.filter(
            statut__in=[StatutAnnonce.ACTIVE, StatutAnnonce.DESACTIVEE],
            course__date_fermeture_inscriptions__lte=timezone.localdate(),
        ).values_list("pk", flat=True)
        for annonce in modele.objects.filter(pk__in=list(pks)):
            annonce.expirer()
            total += 1
    return total
