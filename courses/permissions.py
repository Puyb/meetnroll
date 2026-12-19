"""Permissions metier des courses : 404 plutot que 403 (docs/api.md)."""
from django.shortcuts import get_object_or_404

from .models import Categorie, Course


def course_du_proprietaire(request, uid) -> Course:
    return get_object_or_404(
        Course.objects.select_related("dupliquee_de").prefetch_related("categories"),
        uid=uid, proprietaire=request.user,
    )


def categorie_du_proprietaire(request, id) -> Categorie:
    return get_object_or_404(Categorie, pk=id, course__proprietaire=request.user)
