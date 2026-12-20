from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserManager(DjangoUserManager):
    """Gestionnaire d'utilisateurs identifies par leur e-mail (pas de nom d'utilisateur)."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError(_("L'adresse e-mail est obligatoire."))
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Un superutilisateur doit avoir is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Un superutilisateur doit avoir is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    username = None
    email = models.EmailField(_("e-mail"), unique=True)
    majeur_certifie_le = models.DateTimeField(
        _("majorité certifiée le"), null=True, blank=True, editable=False,
        help_text=_("Case « Je certifie avoir 18 ans ou plus » cochée à l'inscription."),
    )
    langue = models.CharField(
        _("langue des e-mails"), max_length=5, choices=settings.LANGUAGES,
        default=settings.LANGUAGE_CODE,
    )

    # CGU et politique de confidentialite acceptees (fiche 4.4)
    cgu_version = models.CharField(_("version des CGU acceptée"), max_length=20, blank=True)
    cgu_acceptees_le = models.DateTimeField(_("CGU acceptées le"), null=True, blank=True)

    # Activite (fiche 4.5) : purge des comptes inactifs apres avertissement
    derniere_activite_le = models.DateTimeField(_("dernière activité"), null=True, blank=True)
    avertissement_inactivite_le = models.DateTimeField(_("averti d'inactivité le"), null=True,
                                                       blank=True)

    # Bannissement par l'admin (fiche 4.3)
    banni_le = models.DateTimeField(_("banni le"), null=True, blank=True)
    motif_bannissement = models.TextField(_("motif du bannissement"), blank=True)
    banni_par = models.ForeignKey("self", verbose_name=_("banni par"), null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")

    # Digest des suggestions (fiche 5.5)
    class Frequence(models.TextChoices):
        JAMAIS = "jamais", _("Jamais")
        HEBDOMADAIRE = "hebdomadaire", _("Chaque semaine")
        QUOTIDIENNE = "quotidienne", _("Chaque jour")

    frequence_suggestions = models.CharField(
        _("fréquence des suggestions par e-mail"), max_length=12, choices=Frequence.choices,
        default=Frequence.HEBDOMADAIRE)
    dernier_digest_le = models.DateTimeField(_("dernier digest le"), null=True, blank=True)
    # Fiche 8.4 : « la nouvelle edition de votre course est en ligne »
    emails_retour_course = models.BooleanField(_("e-mails de retour d'une course"),
                                               default=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        verbose_name = _("utilisateur")
        verbose_name_plural = _("utilisateurs")

    def __str__(self):
        return self.email

    def accepter_cgu(self, save=True):
        from django.utils import timezone

        self.cgu_version = settings.CGU_VERSION
        self.cgu_acceptees_le = timezone.now()
        if save:
            self.save(update_fields=["cgu_version", "cgu_acceptees_le"])

    @property
    def cgu_a_accepter(self):
        return self.cgu_version != settings.CGU_VERSION
