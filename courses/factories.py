import datetime

import factory
from django.utils import timezone

from comptes.factories import UserFactory

from .models import Categorie, Course


def _dans(jours):
    return timezone.localdate() + datetime.timedelta(days=jours)


class CourseFactory(factory.django.DjangoModelFactory):
    """Course active, publiee, inscriptions ouvertes (fermeture a J+60, course a J+90)."""

    class Meta:
        model = Course

    proprietaire = factory.SubFactory(UserFactory)
    nom = factory.Sequence(lambda n: f"Course {n}")
    uid = factory.Sequence(lambda n: f"course-{n}")
    organisateur = "Association des rollers"
    ville = "Le Mans"
    url = "https://exemple.org/course"
    date_course = factory.LazyFunction(lambda: _dans(90))
    date_fermeture_inscriptions = factory.LazyFunction(lambda: _dans(60))
    active = True
    publiee = True

    class Params:
        inactive = factory.Trait(active=False)
        brouillon = factory.Trait(publiee=False)
        close = factory.Trait(
            date_fermeture_inscriptions=factory.LazyFunction(lambda: _dans(-1)),
            date_course=factory.LazyFunction(lambda: _dans(10)),
        )
        terminee = factory.Trait(
            date_fermeture_inscriptions=factory.LazyFunction(lambda: _dans(-30)),
            date_course=factory.LazyFunction(lambda: _dans(-1)),
        )


class CategorieFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Categorie

    course = factory.SubFactory(CourseFactory)
    nom = factory.Sequence(lambda n: f"Catégorie {n}")
    code = factory.Sequence(lambda n: f"C{n}")
    min_equipiers = 2
    max_equipiers = 10
