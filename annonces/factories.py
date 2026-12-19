
import factory
from django.utils import timezone

from comptes.factories import UserFactory
from courses.factories import CourseFactory

from .models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier


def _il_y_a_ans(ans):
    jour = timezone.localdate()
    try:
        return jour.replace(year=jour.year - ans)
    except ValueError:  # 29 fevrier
        return jour.replace(year=jour.year - ans, day=28)


class ProfilEquipierFactory(factory.django.DjangoModelFactory):
    """Equipier de 30 ans, compte verifie."""

    class Meta:
        model = ProfilEquipier

    user = factory.SubFactory(UserFactory, verifie=True)
    pseudo = factory.Sequence(lambda n: f"Equipier{n}")
    date_naissance = factory.LazyFunction(lambda: _il_y_a_ans(30))
    sexe = "F"
    langues = factory.LazyFunction(lambda: ["fr"])
    pratiques = factory.LazyFunction(lambda: ["endurance"])
    niveau = "intermediaire"
    patins = "en_ligne"


class ProfilEquipeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ProfilEquipe

    responsable = factory.SubFactory(UserFactory, verifie=True)
    nom = factory.Sequence(lambda n: f"Équipe {n}")
    pays = "FR"
    langues_acceptees = factory.LazyFunction(lambda: ["fr", "en"])
    pratiques = factory.LazyFunction(lambda: ["endurance"])
    niveau = "intermediaire"


class AnnonceEquipierFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = AnnonceEquipier
        skip_postgeneration_save = True

    profil = factory.SubFactory(ProfilEquipierFactory)
    course = factory.SubFactory(CourseFactory)
    objectif = "performance"
    publique = True


class AnnonceEquipeFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = AnnonceEquipe
        skip_postgeneration_save = True

    profil = factory.SubFactory(ProfilEquipeFactory)
    course = factory.SubFactory(CourseFactory)
    objectif = "performance"
    publique = True
    places = 2


