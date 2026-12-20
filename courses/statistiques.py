"""Tableau de bord du proprietaire d'une course (fiche 8.1) : agregats seulement, calcules a la
volee, sans aucun identifiant de profil, d'annonce ni d'utilisateur."""
import datetime
from collections import Counter, OrderedDict

from django.db.models import Count, Sum
from django.db.models.functions import TruncWeek

from annonces.choix import StatutAnnonce
from courses.eligibilite import date_reference, eligibilite


def _par_categorie_equipiers(course, categories):
    from annonces.models import AnnonceEquipier

    reference = date_reference(course)
    compte = Counter()
    publiques = privees = 0
    annonces = (AnnonceEquipier.objects.filter(course=course, statut=StatutAnnonce.ACTIVE)
                .select_related("profil").prefetch_related("categories"))
    for annonce in annonces:
        if annonce.publique:
            publiques += 1
        else:
            privees += 1
        visees = {c.pk for c in annonce.categories.all()}
        if not visees:  # « sans preference » : categories eligibles
            profil = annonce.profil
            visees = {c.pk for c in categories if eligibilite(
                c, date_naissance=profil.date_naissance, sexe=profil.sexe, patins=profil.patins,
                date_reference=reference).eligible}
        compte.update(visees)
    return compte, publiques, privees


def _par_categorie_equipes(course):
    from annonces.models import AnnonceEquipe

    lignes = (AnnonceEquipe.objects.filter(course=course, statut=StatutAnnonce.ACTIVE)
              .values("categories").annotate(n=Count("pk", distinct=True), places=Sum("places")))
    return {ligne["categories"]: (ligne["n"], ligne["places"] or 0) for ligne in lignes}


def _statuts(modele, course):
    compte = dict(modele.objects.filter(course=course).values_list("statut")
                  .annotate(n=Count("pk")))
    return {statut: compte.get(statut, 0) for statut in StatutAnnonce.values}


def _evolution(course):
    from annonces.models import AnnonceEquipe, AnnonceEquipier
    from messagerie.models import Conversation

    series = {
        "annonces_equipiers": AnnonceEquipier.objects.filter(course=course)
        .annotate(s=TruncWeek("cree_le")).values("s").annotate(n=Count("pk")),
        "annonces_equipes": AnnonceEquipe.objects.filter(course=course)
        .annotate(s=TruncWeek("cree_le")).values("s").annotate(n=Count("pk")),
        "conversations": Conversation.objects.filter(course=course)
        .annotate(s=TruncWeek("creee_le")).values("s").annotate(n=Count("pk")),
        "conclues": Conversation.objects.filter(course=course, conclue_le__isnull=False)
        .annotate(s=TruncWeek("conclue_le")).values("s").annotate(n=Count("pk")),
    }
    semaines = OrderedDict()
    for nom, qs in series.items():
        for ligne in qs:
            semaine = ligne["s"].date() if isinstance(ligne["s"], datetime.datetime) \
                else ligne["s"]
            semaines.setdefault(semaine, dict.fromkeys(series, 0))[nom] = ligne["n"]
    return [{"semaine": s, **valeurs} for s, valeurs in sorted(semaines.items())]


def statistiques(course) -> dict:
    from annonces.models import AnnonceEquipe, AnnonceEquipier
    from messagerie.models import Conversation, StatutConversation

    categories = list(course.categories.order_by("ordre", "nom"))
    equipiers, publiques, privees = _par_categorie_equipiers(course, categories)
    equipes = _par_categorie_equipes(course)
    conversations = Conversation.objects.filter(course=course)
    ouvertes = conversations.filter(statut=StatutConversation.OUVERTE)
    avec_reponse = ouvertes.annotate(
        auteurs=Count("messages__role_auteur", distinct=True)).filter(auteurs__gte=2).count()
    equipes_actives = AnnonceEquipe.objects.filter(course=course, statut=StatutAnnonce.ACTIVE)
    return {
        "annonces_equipiers": {"publiques": publiques, "privees": privees},
        "annonces_equipes": equipes_actives.count(),
        "places_offertes": equipes_actives.aggregate(t=Sum("places"))["t"] or 0,
        "equipes_en_formation": equipes_actives.filter(en_formation=True).count(),
        "conversations_ouvertes": ouvertes.count(),
        "conversations_avec_reponse": avec_reponse,
        "conversations_conclues": conversations.filter(
            statut=StatutConversation.CONCLUE).count(),
        "conversations_refusees": conversations.filter(
            statut=StatutConversation.REFUSEE).count(),
        "categories": [{
            "nom": c.nom, "epreuve": c.epreuve, "equipiers": equipiers.get(c.pk, 0),
            "equipes": equipes.get(c.pk, (0, 0))[0], "places": equipes.get(c.pk, (0, 0))[1],
        } for c in categories],
        "statuts_equipiers": _statuts(AnnonceEquipier, course),
        "statuts_equipes": _statuts(AnnonceEquipe, course),
        "evolution": _evolution(course),
    }


def en_csv(donnees) -> str:
    import csv
    import io

    sortie = io.StringIO()
    ecrire = csv.writer(sortie, delimiter=";").writerow
    ecrire(["indicateur", "valeur"])
    for cle in ("annonces_equipes", "places_offertes", "equipes_en_formation",
                "conversations_ouvertes", "conversations_avec_reponse",
                "conversations_conclues", "conversations_refusees"):
        ecrire([cle, donnees[cle]])
    ecrire(["annonces_equipiers_publiques", donnees["annonces_equipiers"]["publiques"]])
    ecrire(["annonces_equipiers_privees", donnees["annonces_equipiers"]["privees"]])
    for statut, n in donnees["statuts_equipiers"].items():
        ecrire([f"annonces_equipiers_{statut}", n])
    for statut, n in donnees["statuts_equipes"].items():
        ecrire([f"annonces_equipes_{statut}", n])
    ecrire([])
    ecrire(["epreuve", "categorie", "equipiers", "equipes", "places"])
    for c in donnees["categories"]:
        ecrire([c["epreuve"], c["nom"], c["equipiers"], c["equipes"], c["places"]])
    ecrire([])
    ecrire(["semaine", "annonces_equipiers", "annonces_equipes", "conversations", "conclues"])
    for s in donnees["evolution"]:
        ecrire([s["semaine"].isoformat(), s["annonces_equipiers"], s["annonces_equipes"],
                s["conversations"], s["conclues"]])
    return sortie.getvalue()
