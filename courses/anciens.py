"""« La nouvelle edition est en ligne » (fiche 8.4) : un e-mail par participant de l'edition
precedente (origine directe), avec un bouton par profil concerne."""
from django.conf import settings
from django.utils import translation

import mails
from comptes.desinscription import entetes, lien_page
from mails.models import AdresseSuspendue


def destinataires(course) -> dict:
    """{user: [profils]} pour les membres qui avaient une annonce sur l'origine directe."""
    from allauth.account.models import EmailAddress

    from annonces.models import AnnonceEquipe, AnnonceEquipier

    origine = course.dupliquee_de
    if origine is None:
        return {}
    deja = (set(AnnonceEquipier.objects.filter(course=course)
                .values_list("profil__user_id", flat=True))
            | set(AnnonceEquipe.objects.filter(course=course)
                  .values_list("profil__responsable_id", flat=True)))
    verifies = set(EmailAddress.objects.filter(verified=True).values_list("user_id", flat=True))
    resultat = {}

    def ajouter(user, profil):
        if (user.pk in deja or user.pk == course.proprietaire_id or not user.is_active
                or user.banni_le or not user.emails_retour_course or user.pk not in verifies
                or AdresseSuspendue.est_suspendue(user.email)):
            return
        profils = resultat.setdefault(user, [])
        if profil not in profils:
            profils.append(profil)

    for annonce in AnnonceEquipier.objects.filter(course=origine).select_related("profil__user"):
        ajouter(annonce.profil.user, annonce.profil)
    for annonce in (AnnonceEquipe.objects.filter(course=origine)
                    .select_related("profil__responsable")):
        ajouter(annonce.profil.responsable, annonce.profil)
    return resultat


def _boutons(course, profils):
    from annonces.models import ProfilEquipe

    boutons = []
    for profil in profils:
        if isinstance(profil, ProfilEquipe):
            boutons.append({"equipe": profil.nom, "lien": f"{settings.SITE_URL}/courses/"
                            f"{course.uid}/publier/equipe?equipe={profil.pk}"})
        else:
            boutons.append({"equipe": None,
                            "lien": f"{settings.SITE_URL}/courses/{course.uid}/publier/equipier"})
    return boutons


def prevenir(course) -> int:
    n = 0
    for user, profils in destinataires(course).items():
        with translation.override(user.langue):
            sujet = translation.gettext("%(course)s est en ligne sur Meet and Roll") % {
                "course": course.nom}
        mails.envoyer(
            destinataire=user.email, utilisateur=user, langue=user.langue, sujet=sujet,
            gabarit="courses/retour_course", type="retour_course",
            entetes=entetes(user, "retour_course"),
            contexte={"course": course, "boutons": _boutons(course, profils),
                      "lien_preferences": f"{settings.SITE_URL}/compte#emails",
                      "lien_desinscription": lien_page(user, "retour_course")})
        n += 1
    return n
