"""Donnees personnelles (fiche 4.5) : export JSON en libre-service et suppression du compte."""
import base64
import mimetypes

from django.db import transaction
from django.utils import timezone

import mails
from meetnroll.api_outils import Conflit


def _image(champ):
    if not champ:
        return None
    try:
        with champ.open("rb") as fichier:
            contenu = fichier.read()
    except OSError:
        return None
    type_ = mimetypes.guess_type(champ.name)[0] or "image/jpeg"
    return f"data:{type_};base64,{base64.b64encode(contenu).decode()}"


def _champs(objet, noms):
    valeurs = {}
    for nom in noms:
        valeur = getattr(objet, nom)
        if hasattr(valeur, "isoformat"):
            valeur = valeur.isoformat()
        elif hasattr(valeur, "code"):  # pays
            valeur = valeur.code
        valeurs[nom] = valeur
    return valeurs


def _nom_autre(conversation, mon_role):
    if mon_role == "equipe":
        return conversation.profil_equipier.pseudo if conversation.profil_equipier else None
    return conversation.profil_equipe.nom if conversation.profil_equipe else None


def exporter(user) -> dict:
    """Tout ce qui concerne le membre ; les autres n'apparaissent que par pseudo ou nom
    d'equipe, jamais par leur e-mail."""
    from annonces.models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier
    from messagerie.models import Blocage, ParticipantConversation
    from moderation.models import Signalement

    profil = ProfilEquipier.objects.filter(user=user).first()
    donnees = {
        "genere_le": timezone.now().isoformat(),
        "compte": {
            "email": user.email, "inscrit_le": user.date_joined.isoformat(),
            "derniere_connexion": user.last_login.isoformat() if user.last_login else None,
            "langue": user.langue, "cgu_version": user.cgu_version,
            "cgu_acceptees_le": (user.cgu_acceptees_le.isoformat()
                                 if user.cgu_acceptees_le else None),
        },
        "profil_equipier": None, "profils_equipe": [], "annonces": [], "conversations": [],
    }
    champs_profil = ["pseudo", "date_naissance", "sexe", "langues", "pratiques", "niveau",
                     "patins", "club", "experience_endurance", "courses_passees",
                     "presentation"]
    if profil:
        donnees["profil_equipier"] = {**_champs(profil, champs_profil),
                                      "photo": _image(profil.photo)}
    for equipe in ProfilEquipe.objects.filter(responsable=user):
        donnees["profils_equipe"].append({**_champs(equipe, [
            "nom", "nom_capitaine_public", "pays", "ville", "region", "langues_acceptees",
            "site_web", "pratiques", "niveau", "experience_endurance", "courses_passees",
            "presentation"]), "logo": _image(equipe.logo)})
    champs_annonce = ["objectif", "participations_course", "meilleur_temps", "message",
                      "publique", "statut", "cree_le"]
    for modele, type_, chemin in ((AnnonceEquipier, "equipier", "profil__user"),
                                  (AnnonceEquipe, "equipe", "profil__responsable")):
        for annonce in modele.objects.filter(**{chemin: user}).select_related("course"):
            ligne = {"course": annonce.course.nom, "type": type_,
                     **_champs(annonce, champs_annonce),
                     "categories": [c.nom for c in annonce.categories.all()]}
            if type_ == "equipe":
                ligne["places"] = annonce.places
            donnees["annonces"].append(ligne)
    for participant in ParticipantConversation.objects.filter(user=user).select_related(
            "conversation__course", "conversation__profil_equipe",
            "conversation__profil_equipier"):
        c = participant.conversation
        donnees["conversations"].append({
            "course": c.course.nom, "avec": _nom_autre(c, participant.role),
            "creee_le": c.creee_le.isoformat(), "statut": c.statut,
            "conclue_le": c.conclue_le.isoformat() if c.conclue_le else None,
            "refusee_le": c.refusee_le.isoformat() if c.refusee_le else None,
            "messages": [{"de": "moi" if m.auteur_id == user.pk else "autre",
                          "le": m.cree_le.isoformat(), "source": m.source, "corps": m.corps}
                         for m in c.messages.all()],
        })
    donnees["signalements_effectues"] = [
        {"le": s.cree_le.isoformat(), "type_cible": s.cible_type.model, "motif": s.motif}
        for s in Signalement.objects.filter(auteur=user).select_related("cible_type")]
    from messagerie.lecture import nom_du_compte

    donnees["blocages"] = [{"bloque": nom_du_compte(b.bloque), "le": b.cree_le.isoformat()}
                           for b in Blocage.objects.filter(user=user).select_related("bloque")]
    donnees["preferences"] = {
        "frequence_suggestions": user.frequence_suggestions,
        "dernier_digest_le": (user.dernier_digest_le.isoformat()
                              if user.dernier_digest_le else None),
    }
    donnees["suggestions"] = _suggestions(user)
    from integration.models import TransfertEquipier

    donnees["transferts_enduroller"] = [
        {"course": t.conversation.course.nom, "nom": t.nom, "prenom": t.prenom,
         "consentement_le": t.consentement_le.isoformat(), "etat": t.etat}
        for t in TransfertEquipier.objects.filter(profil_equipier__user=user)
        .select_related("conversation__course")]
    return donnees


def _suggestions(user):
    """Suggestions recues (fiche 5.5) ; l'autre partie par son nom public seulement."""
    from matchmaking.models import Suggestion

    lignes = []
    for s in (Suggestion.objects.filter(annonce_equipe__profil__responsable=user)
              .select_related("annonce_equipe__course", "annonce_equipier__profil")):
        lignes.append({"course": s.annonce_equipe.course.nom, "pour": "equipe",
                       "avec": s.annonce_equipier.profil.pseudo, "score": s.score,
                       "ecartee": s.ecartee_par_equipe, "creee_le": s.creee_le.isoformat()})
    for s in (Suggestion.objects.filter(annonce_equipier__profil__user=user)
              .select_related("annonce_equipier__course", "annonce_equipe__profil")):
        lignes.append({"course": s.annonce_equipier.course.nom, "pour": "equipier",
                       "avec": s.annonce_equipe.profil.nom, "score": s.score,
                       "ecartee": s.ecartee_par_equipier, "creee_le": s.creee_le.isoformat()})
    return lignes


def courses_bloquantes(user):
    from courses.models import Course

    return list(Course.objects.de(user).non_terminees())


@transaction.atomic
def supprimer_compte(user, motif="demande"):
    """Refusee (409) si le membre possede une course non terminee. Les conversations restent
    chez l'autre partie (« membre supprime »)."""
    from annonces.models import ProfilEquipe, ProfilEquipier
    from mails.models import AdresseSuspendue, MailLog
    from messagerie.models import (
        Blocage,
        Conversation,
        Message,
        MessageEnAttente,
        ParticipantConversation,
    )
    from moderation.models import Signalement

    bloquantes = courses_bloquantes(user)
    if bloquantes:
        raise Conflit("course_non_terminee",
                      "Vous êtes propriétaire d'une course qui n'est pas encore terminée. "
                      "Demandez à l'admin de la réaffecter à un autre compte.",
                      courses=[{"uid": c.uid, "nom": c.nom} for c in bloquantes])
    adresse, langue = user.email, user.langue
    for profil in ProfilEquipier.objects.filter(user=user):
        if profil.photo:
            profil.photo.delete(save=False)
    for equipe in ProfilEquipe.objects.filter(responsable=user):
        if equipe.logo:
            equipe.logo.delete(save=False)
    conversations = list(Conversation.objects.filter(participants__user=user)
                         .values_list("pk", flat=True))
    ProfilEquipier.objects.filter(user=user).delete()
    ProfilEquipe.objects.filter(responsable=user).delete()
    Message.objects.filter(auteur=user).update(auteur=None)
    ParticipantConversation.objects.filter(user=user).delete()
    MessageEnAttente.objects.filter(expediteur=user).delete()
    Blocage.objects.filter(user=user).delete()
    Blocage.objects.filter(bloque=user).delete()
    Signalement.objects.filter(auteur=user).update(auteur=None)
    MailLog.objects.filter(utilisateur=user).delete()
    MailLog.objects.filter(destinataire__iexact=adresse).delete()
    AdresseSuspendue.lever(adresse)
    user.delete()  # adresses allauth et sessions en cascade ; l'empreinte bannie reste
    # Conversation dont les deux parties sont parties : supprimee entierement.
    Conversation.objects.filter(pk__in=conversations, participants__isnull=True).delete()

    def confirmation():
        maillog = mails.envoyer(destinataire=adresse, sujet="Meet and Roll",
                                gabarit="compte/compte_supprime",
                                contexte={"motif": motif}, type="compte", langue=langue)
        # Aucune trace de l'adresse apres l'envoi.
        MailLog.objects.filter(pk=maillog.pk).update(destinataire="supprime@invalid")

    transaction.on_commit(confirmation)
