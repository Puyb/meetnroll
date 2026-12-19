"""createsuperuser sans mot de passe : le compte se connecte uniquement par code (fiche 0.2)."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email


class Command(BaseCommand):
    help = "Cree un superutilisateur (e-mail seul, connexion par code envoye par e-mail)."

    def add_arguments(self, parser):
        parser.add_argument("--email", help="Adresse e-mail du superutilisateur")
        parser.add_argument("--noinput", "--no-input", action="store_false", dest="interactive")

    def handle(self, *args, email=None, interactive=True, **options):
        if not email:
            if not interactive:
                raise CommandError("--email est obligatoire en mode non interactif.")
            email = input("Adresse e-mail : ").strip()
        try:
            validate_email(email)
        except ValidationError as erreur:
            raise CommandError("Adresse e-mail invalide.") from erreur
        User = get_user_model()
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError("Un compte existe deja avec cette adresse.")
        user = User.objects.create_superuser(email=email, password=None)
        from allauth.account.models import EmailAddress

        EmailAddress.objects.create(user=user, email=user.email, primary=True, verified=True)
        self.stdout.write(self.style.SUCCESS(
            f"Superutilisateur {email} cree. Connexion par code reçu par e-mail, sur /connexion."
        ))
