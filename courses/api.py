"""API des courses : lecture publique (fiche 1.5)."""
from django.shortcuts import get_object_or_404
from ninja import Router

from .models import Course
from .schemas import CourseCarteOut, CoursePublicOut, CourseTermineeOut
from .selecteurs import avec_compteurs, epreuves

router = Router(tags=["courses"])


@router.get("/courses", response=list[CourseCarteOut])
def liste_courses(request):
    """Courses visibles (activees, publiees, non terminees), par date croissante."""
    return list(avec_compteurs(Course.objects.visibles()))


@router.get("/courses/{uid}", response={200: CoursePublicOut, 410: CourseTermineeOut})
def detail_course(request, uid: str):
    """200 si la course est visible, 410 si elle est terminee, 404 sinon."""
    course = get_object_or_404(
        avec_compteurs(Course.objects.filter(active=True, publiee=True)), uid=uid
    )
    if course.terminee:
        return 410, course
    course.epreuves = epreuves(course.categories.all())
    return 200, course
