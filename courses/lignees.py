"""Lignees de courses (chaine dupliquee_de) et resolution des alias (fiche 8.3)."""
from .models import AliasCourse, Course, aujourd_hui


def racine(course):
    vues = set()
    while course.dupliquee_de_id and course.pk not in vues:
        vues.add(course.pk)
        course = course.dupliquee_de
    return course


def descendants(course) -> list:
    """La course et toutes celles dont la chaine dupliquee_de remonte jusqu'a elle."""
    lignee, a_voir = [course], [course.pk]
    vus = {course.pk}
    while a_voir:
        enfants = list(Course.objects.filter(dupliquee_de_id__in=a_voir).exclude(pk__in=vus))
        a_voir = [c.pk for c in enfants]
        vus.update(a_voir)
        lignee += enfants
    return lignee


def lignee_complete(course):
    return descendants(racine(course))


def alias_de_la_lignee(course):
    ids = [c.pk for c in lignee_complete(course)]
    return AliasCourse.objects.filter(course_id__in=ids).select_related("course").first()


def resoudre(alias):
    """(course visible la plus proche a venir, derniere course de la lignee)."""
    lignee = descendants(alias.course)
    aujourd = aujourd_hui()
    visibles = [c for c in lignee if c.active and c.publiee and c.date_course >= aujourd]
    prochaine = min(visibles, key=lambda c: c.date_course, default=None)
    derniere = max(lignee, key=lambda c: c.date_course)
    return prochaine, derniere
