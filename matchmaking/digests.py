"""Digests des suggestions par e-mail (fiche 5.5). Seulement s'il y a des suggestions nouvelles
pour le membre ; l'explication reprend les codes de 5.4, jamais l'age."""
import datetime
from collections import OrderedDict

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone, translation
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

import mails
from comptes.desinscription import entetes, lien_page
from comptes.models import User
from mails.models import AdresseSuspendue

from .models import Suggestion
from .services import suggestions_visibles

PAR_ANNONCE = 5
MARGE = datetime.timedelta(hours=4)
INTERVALLES = {
    User.Frequence.QUOTIDIENNE: datetime.timedelta(days=1) - MARGE,
    User.Frequence.HEBDOMADAIRE: datetime.timedelta(days=7) - MARGE,
}
LIBELLES = {
    "objectif.identique": _("Même objectif"),
    "objectif.proche": _("Objectifs proches"),
    "objectif.eloigne": _("Objectifs différents"),
    "niveau.identique": _("Même niveau"),
    "niveau.proche": _("Niveau proche"),
    "niveau.eloigne": _("Niveaux différents"),
    "experience.identique": _("Expérience similaire"),
    "experience.proche": _("Expérience proche"),
    "experience.eloigne": _("Expériences différentes"),
}


def _nouvelles(user):
    """Suggestions visibles et pas encore notifiees, du cote du membre."""
    return suggestions_visibles(user).filter(
        Q(annonce_equipe__profil__responsable=user, notifiee_equipe_le__isnull=True)
        | Q(annonce_equipier__profil__user=user, notifiee_equipier_le__isnull=True))


def candidats(maintenant=None):
    """Comptes qui peuvent recevoir un digest maintenant (conditions 1 a 3, plus un prefiltre
    sur les suggestions non notifiees ; la condition 4 exacte est verifiee par compte)."""
    from allauth.account.models import EmailAddress

    maintenant = maintenant or timezone.now()
    cote_equipe = Suggestion.objects.filter(compatible=True, notifiee_equipe_le__isnull=True
                                            ).values("annonce_equipe__profil__responsable")
    cote_equipier = Suggestion.objects.filter(compatible=True,
                                              notifiee_equipier_le__isnull=True
                                              ).values("annonce_equipier__profil__user")
    echeance = Q(dernier_digest_le__isnull=True)
    for frequence, intervalle in INTERVALLES.items():
        echeance |= Q(frequence_suggestions=frequence,
                      dernier_digest_le__lte=maintenant - intervalle)
    from .invitations import annonces_concernees

    verifies = EmailAddress.objects.filter(verified=True).values("user")
    invitables = annonces_concernees().values("profil__user")  # fiche 6.3
    qs = (User.objects.filter(is_active=True, banni_le__isnull=True, pk__in=verifies)
          .exclude(frequence_suggestions=User.Frequence.JAMAIS)
          .filter(echeance)
          .filter(Q(pk__in=cote_equipe) | Q(pk__in=cote_equipier) | Q(pk__in=invitables)))
    return [u for u in qs if not AdresseSuspendue.est_suspendue(u.email)]


def _lien_fiche(annonce, type_):
    chemin = "equipes" if type_ == "equipe" else "equipiers"
    return f"{settings.SITE_URL}/courses/{annonce.course.uid}/{chemin}/{annonce.pk}"


def _element(suggestion, camp, categories):
    if camp == "equipe":  # le responsable voit des equipiers
        cible, type_ = suggestion.annonce_equipier, "equipier"
        nom = cible.profil.pseudo
    else:
        cible, type_ = suggestion.annonce_equipe, "equipe"
        nom = cible.profil.nom
    details = suggestion.details or {}
    return {
        "nom": nom,
        "categories": [categories[i].nom for i in details.get("categories_communes", [])
                       if i in categories],
        "explication": [str(LIBELLES[cle]) for c in details.get("criteres", [])
                        if (cle := f"{c['critere']}.{c['proximite']}") in LIBELLES],
        "lien": _lien_fiche(cible, type_),
    }


def contenu(user, suggestions):
    """Groupes par course puis par annonce, au plus PAR_ANNONCE suggestions chacun."""
    courses = OrderedDict()
    for s in sorted(suggestions, key=lambda s: -s.score):
        camp = "equipe" if s.annonce_equipe.profil.responsable_id == user.pk else "equipier"
        annonce = s.annonce_equipe if camp == "equipe" else s.annonce_equipier
        course = courses.setdefault(annonce.course_id, {
            "course": annonce.course, "annonces": OrderedDict(),
            "categories": {c.pk: c for c in annonce.course.categories.all()}})
        groupe = course["annonces"].setdefault((camp, annonce.pk), {
            "titre": annonce.profil.nom if camp == "equipe" else str(_("Mon annonce")),
            "suggestions": [], "autres": 0})
        if len(groupe["suggestions"]) < PAR_ANNONCE:
            groupe["suggestions"].append(_element(s, camp, course["categories"]))
        else:
            groupe["autres"] += 1
    resultat = []
    for c in courses.values():
        equipier = any(camp == "equipier" for camp, _pk in c["annonces"])
        resultat.append({"course": c["course"], "annonces": list(c["annonces"].values()),
                         "groupes": resume_groupes(c["course"]) if equipier else []})
    return resultat


def _nom_langue(code):
    try:
        return str(translation.get_language_info(code)["name_translated"]).lower()
    except KeyError:
        return code


def resume_groupes(course, nombre=3):
    """Lignes « 9 equipiers cherchent en Prestige mixte (dont 6 parlent francais) » (fiche
    6.1), pour les equipiers seulement ; n'est jamais a lui seul une raison d'ecrire."""
    from .groupes import compteurs_affiches

    compteurs = sorted(compteurs_affiches(course), key=lambda x: -x[1].nb_equipiers)[:nombre]
    lignes = []
    for categorie, c in compteurs:
        ligne = ngettext("%(n)s équipier cherche en %(categorie)s",
                         "%(n)s équipiers cherchent en %(categorie)s", c.nb_equipiers) % {
            "n": c.nb_equipiers, "categorie": categorie.nom}
        if c.langue_principale:
            ligne += ngettext(" (dont %(m)s parle %(langue)s)",
                              " (dont %(m)s parlent %(langue)s)", c.nb_langue_principale) % {
                "m": c.nb_langue_principale, "langue": _nom_langue(c.langue_principale)}
        lignes.append(ligne)
    return lignes


def sujet(n, courses):
    if len(courses) == 1:
        return ngettext("%(n)s nouvelle suggestion pour %(course)s",
                        "%(n)s nouvelles suggestions pour %(course)s", n) % {
            "n": n, "course": courses[0]["course"].nom}
    return str(_("Nouvelles suggestions sur Meet and Roll"))


def _phrase_invitation(invitation):
    return ngettext(
        "%(n)s équipier comme vous cherche en %(categorie)s et parle %(langue)s.",
        "%(n)s équipiers comme vous cherchent en %(categorie)s et parlent %(langue)s.",
        invitation["autres"]) % {"n": invitation["autres"],
                                 "categorie": invitation["categorie"].nom,
                                 "langue": _nom_langue(invitation["langue"])}


def envoyer_digest(user, dry_run=False, cache=None) -> int:
    """Envoie le digest du membre ; renvoie le nombre de suggestions et d'invitations
    annoncees (0 : rien a envoyer). Une invitation a lancer une equipe (fiche 6.3) suffit."""
    from . import invitations as module_invitations

    with transaction.atomic():
        suggestions = list(_nouvelles(user).select_related(
            "annonce_equipe__profil", "annonce_equipe__course",
            "annonce_equipier__profil", "annonce_equipier__course"))
        invitations = module_invitations.invitations_pour(user, cache)
        if not suggestions and not invitations:
            return 0
        if dry_run:
            return len(suggestions) + len(invitations)
        with translation.override(user.langue):
            courses = contenu(user, suggestions)
            if suggestions:
                objet = sujet(len(suggestions), courses)
            else:
                objet = str(_("Il ne manque peut-être qu'un capitaine"))
            for invitation in invitations:
                invitation["phrase"] = _phrase_invitation(invitation)
        mails.envoyer(
            destinataire=user.email, utilisateur=user, langue=user.langue,
            type="digest_suggestions", sujet=objet,
            gabarit="matchmaking/digest", entetes=entetes(user),
            contexte={"courses": courses, "frequence": user.frequence_suggestions,
                      "invitations": invitations,
                      "lien_suggestions": f"{settings.SITE_URL}/moi/suggestions",
                      "lien_preferences": f"{settings.SITE_URL}/compte",
                      "lien_desinscription": lien_page(user)})
        maintenant = timezone.now()
        ids = [s.pk for s in suggestions]
        Suggestion.objects.filter(pk__in=ids, annonce_equipe__profil__responsable=user
                                  ).update(notifiee_equipe_le=maintenant)
        Suggestion.objects.filter(pk__in=ids, annonce_equipier__profil__user=user
                                  ).update(notifiee_equipier_le=maintenant)
        User.objects.filter(pk=user.pk).update(dernier_digest_le=maintenant)
        module_invitations.enregistrer(invitations)
    return len(suggestions) + len(invitations)
