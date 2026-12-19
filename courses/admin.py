from django.contrib import admin

from .models import Categorie, Course


class CategorieInline(admin.TabularInline):
    model = Categorie
    extra = 0


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("nom", "uid", "proprietaire", "date_course", "active", "publiee")
    search_fields = ("nom", "uid", "organisateur", "proprietaire__email")
    inlines = [CategorieInline]


@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ("nom", "code", "course", "epreuve", "ordre")
    list_filter = ("course",)
    search_fields = ("nom", "code", "course__nom")
