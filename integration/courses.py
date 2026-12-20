"""Creation ou mise a jour d'une course depuis enduroller (fiche 7.2), idempotente par
``enduroller_key``. Une mise a jour ne touche jamais ``uid``, ``publiee``, le proprietaire ni
les champs propres a Meet and Roll des categories (epreuve, max_age, patins)."""
import datetime
import logging
import urllib.request
from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from django_countries import countries

from comptes.models import User
from courses import notifications
from courses.models import Categorie, Course, InvitationProprietaire, valide_uid_course

logger = logging.getLogger(__name__)

CHAMPS_COURSE = ("nom", "organisateur", "ville", "url", "url_inscription", "description",
                 "date_course", "date_fermeture_inscriptions", "date_age")
CHAMPS_CATEGORIE = ("nom", "description", "min_equipiers", "max_equipiers", "min_age", "sexe")
DUREE_INVITATION = datetime.timedelta(days=30)
LOGO_TAILLE_MAX = 5 * 1024 * 1024


def code_pays(valeur: str) -> str:
    """Ville.pays d'enduroller est un texte libre : code ISO, nom francais ou anglais, sinon
    FR."""
    valeur = (valeur or "").strip()
    if len(valeur) == 2 and valeur.upper() in dict(countries):
        return valeur.upper()
    for langue in ("fr", "en"):
        code = countries.by_name(valeur, language=langue) if valeur else ""
        if code:
            return code
    return "FR"


def uid_disponible(cle: str) -> str:
    base = slugify(cle.replace("/", "-"))[:90].strip("-") or "course"
    candidat, n = base, 1
    while True:
        try:
            valide_uid_course(candidat)
            if not Course.objects.filter(uid=candidat).exists():
                return candidat
        except ValidationError:
            pass
        n += 1
        candidat = f"{base}-{n}"


def telecharger_logo(course, url):
    """Logo public d'enduroller ; un echec n'empeche jamais la synchronisation."""
    if not url or urlparse(url).scheme not in ("http", "https"):
        return
    try:
        with urllib.request.urlopen(url, timeout=10) as reponse:  # noqa: S310 (schema verifie)
            if not reponse.headers.get_content_type().startswith("image/"):
                return
            donnees = reponse.read(LOGO_TAILLE_MAX + 1)
        if len(donnees) > LOGO_TAILLE_MAX:
            return
        course.logo.save(f"{course.uid}{_extension(url)}", ContentFile(donnees), save=True)
    except Exception:  # noqa: BLE001 (reseau, image invalide : on garde la course sans logo)
        logger.warning("Logo enduroller non recupere pour %s", course.uid, exc_info=True)


def _extension(url):
    chemin = urlparse(url).path.lower()
    for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        if chemin.endswith(ext):
            return ext
    return ".png"


def _erreurs(erreur, prefixe=""):
    return {f"{prefixe}{champ}": [str(m) for m in messages]
            for champ, messages in erreur.message_dict.items()}


def _synchroniser_categories(course, categories):
    """Rapprochement par code : ajout et mise a jour ; une categorie absente cote enduroller est
    supprimee, sauf si des annonces y font reference (elle est alors signalee)."""
    codes = []
    for ordre, donnees in enumerate(categories):
        codes.append(donnees["code"])
        categorie = (Categorie.objects.filter(course=course, code=donnees["code"]).first()
                     or Categorie(course=course, code=donnees["code"]))
        for champ in CHAMPS_CATEGORIE:
            valeur = donnees.get(champ)
            setattr(categorie, champ, "" if valeur is None and champ in ("description", "sexe")
                    else valeur)
        categorie.ordre = ordre
        try:
            categorie.full_clean(exclude=["course"])
        except ValidationError as erreur:
            raise ValidationError(_erreurs(erreur, f"categories.{donnees['code']}.")) from erreur
        categorie.save()
    orphelines = []
    for categorie in course.categories.exclude(code__in=codes):
        if _utilisee(categorie):
            orphelines.append(categorie.code)
        else:
            categorie.delete()
    return orphelines


def _utilisee(categorie):
    from annonces.models import AnnonceEquipe, AnnonceEquipier

    return (AnnonceEquipier.objects.filter(categories=categorie).exists()
            or AnnonceEquipe.objects.filter(categories=categorie).exists())


def _proprietaire(course, email):
    """Compte existant : proprietaire et e-mail ; sinon invitation (course sans proprietaire)."""
    email = (email or "").strip().lower()
    user = User.objects.filter(email__iexact=email).first()
    if user is not None:
        course.proprietaire = user
        course.save(update_fields=["proprietaire"])
        transaction.on_commit(lambda: notifications.course_creee_enduroller(course))
        return "proprietaire_existant"
    invitation = InvitationProprietaire.objects.create(
        email=email, course=course, expire_le=timezone.now() + DUREE_INVITATION)
    transaction.on_commit(lambda: notifications.invitation_proprietaire(invitation))
    return "invitation_envoyee"


@transaction.atomic
def synchroniser(cle, donnees) -> tuple[Course, bool, dict]:
    """(course, creee, corps de reponse). ValidationError si les donnees sont incoherentes."""
    course = Course.objects.select_for_update().filter(enduroller_key=cle).first()
    creee = course is None
    if creee:
        course = Course(enduroller_key=cle, uid=uid_disponible(cle), lien_organisation="officiel",
                        publiee=False)
        course._sans_proprietaire = True
    for champ in CHAMPS_COURSE:
        valeur = donnees.get(champ)
        setattr(course, champ, valeur if valeur is not None or champ == "date_age" else "")
    course.pays = code_pays(donnees.get("pays", ""))
    activer = donnees.get("enduroller_active", False)
    if creee:
        course.active = bool(activer)
    elif activer and not course.active and not course.activation_office_refusee:
        course.active = True
    course._activation_enduroller = True
    try:
        course.full_clean(exclude=["proprietaire", "logo"])
    except ValidationError as erreur:
        raise ValidationError(_erreurs(erreur)) from erreur
    course.save()
    orphelines = _synchroniser_categories(course, donnees.get("categories", []))
    corps = {"uid": course.uid, "url": course_url(course),
             "categories_orphelines": orphelines}
    if creee:
        corps["statut"] = _proprietaire(course, donnees["email_invitation"])
        transaction.on_commit(lambda: telecharger_logo(course, donnees.get("logo_url", "")))
    else:
        corps["statut"] = "mise_a_jour"
        if not course.logo:
            transaction.on_commit(lambda: telecharger_logo(course, donnees.get("logo_url", "")))
    from matchmaking.services import notifier_changement

    notifier_changement(course)
    return course, creee, corps


def course_url(course):
    from django.conf import settings

    return f"{settings.SITE_URL}/courses/{course.uid}"


def attribuer_invitations(user):
    """A la verification de l'adresse : les courses en attente pour cet e-mail deviennent les
    siennes (invitations non expirees)."""
    maintenant = timezone.now()
    invitations = InvitationProprietaire.objects.filter(
        email__iexact=user.email.strip(), acceptee_le__isnull=True,
        expire_le__gt=maintenant, course__proprietaire__isnull=True).select_related("course")
    for invitation in invitations:
        invitation.course.proprietaire = user
        invitation.course.save(update_fields=["proprietaire"])
        invitation.acceptee_le = maintenant
        invitation.save(update_fields=["acceptee_le"])
