"""Admin des courses : revue et activation (fiche 1.2), reaffectation du proprietaire (1.4)."""
from django.contrib import admin, messages
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext

from .models import AliasCourse, Categorie, Course, InvitationProprietaire, aujourd_hui


class PeriodeFilter(admin.SimpleListFilter):
    title = _("période")
    parameter_name = "periode"

    def lookups(self, request, model_admin):
        return Course.Periode.choices

    def queryset(self, request, queryset):
        jour = aujourd_hui()
        if self.value() == Course.Periode.OUVERTE:
            return queryset.filter(date_fermeture_inscriptions__gt=jour)
        if self.value() == Course.Periode.CLOSE:
            return queryset.filter(date_fermeture_inscriptions__lte=jour, date_course__gte=jour)
        if self.value() == Course.Periode.TERMINEE:
            return queryset.filter(date_course__lt=jour)
        return queryset


class ProprietaireFilter(admin.SimpleListFilter):
    """Une course sans proprietaire (compte supprime, fiche 4.5) peut etre reaffectee."""

    title = _("propriétaire")
    parameter_name = "proprietaire"

    def lookups(self, request, model_admin):
        return [("sans", _("Sans propriétaire")), ("avec", _("Avec propriétaire"))]

    def queryset(self, request, queryset):
        if self.value() == "sans":
            return queryset.filter(proprietaire__isnull=True)
        if self.value() == "avec":
            return queryset.filter(proprietaire__isnull=False)
        return queryset


class CategorieInline(admin.TabularInline):
    model = Categorie
    extra = 0
    fields = ("ordre", "epreuve", "nom", "code", "min_equipiers", "max_equipiers",
              "min_age", "max_age", "sexe", "patins")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("nom", "uid", "proprietaire", "organisateur", "lien_organisation",
                    "date_course", "date_fermeture_inscriptions", "active", "publiee", "cree_le")
    list_filter = ("active", "publiee", "lien_organisation", "modele", PeriodeFilter,
                   ProprietaireFilter)
    search_fields = ("nom", "uid", "organisateur", "proprietaire__email")
    ordering = ("active", "-cree_le")  # courses en attente d'activation d'abord
    date_hierarchy = "date_course"
    list_select_related = ("proprietaire",)
    readonly_fields = ("dupliquee_de", "cree_le", "modifie_le")
    # Reaffectation (passage de relais dans une association) : recherche par e-mail,
    # tracee par le journal de l'admin (LogEntry).
    autocomplete_fields = ["proprietaire"]
    inlines = [CategorieInline]
    actions = ["activer", "desactiver", "marquer_modele", "retirer_modele"]
    fieldsets = (
        (None, {"fields": ("nom", "uid", "proprietaire", "active", "publiee", "modele")}),
        (_("Organisation"), {"fields": ("organisateur", "lien_organisation", "ville", "pays",
                                        "url", "url_inscription", "logo", "description")}),
        (_("Dates"), {"fields": ("date_course", "date_fermeture_inscriptions", "date_age")}),
        (_("Technique"), {"fields": ("dupliquee_de", "enduroller_key", "cree_le", "modifie_le"),
                          "classes": ("collapse",)}),
    )

    def _basculer(self, request, queryset, active):
        # save() et non update() : c'est save() qui envoie l'e-mail au proprietaire.
        modifiees = 0
        for course in queryset.filter(active=not active):
            course.active = active
            course.save(update_fields=["active", "modifie_le"])
            modifiees += 1
        return modifiees

    @admin.action(description=_("Activer les courses sélectionnées"), permissions=["change"])
    def activer(self, request, queryset):
        n = self._basculer(request, queryset, True)
        self.message_user(request, ngettext("%d course activée.", "%d courses activées.", n) % n,
                          messages.SUCCESS)

    @admin.action(description=_("Désactiver les courses sélectionnées"), permissions=["change"])
    def desactiver(self, request, queryset):
        n = self._basculer(request, queryset, False)
        self.message_user(
            request, ngettext("%d course désactivée.", "%d courses désactivées.", n) % n,
            messages.SUCCESS,
        )


    @admin.action(description=_("Marquer comme modèle"))
    def marquer_modele(self, request, queryset):
        n = queryset.update(modele=True)
        self.message_user(request, ngettext("%d course proposée comme modèle.",
                                            "%d courses proposées comme modèles.", n) % n,
                          messages.SUCCESS)

    @admin.action(description=_("Retirer des modèles"))
    def retirer_modele(self, request, queryset):
        n = queryset.update(modele=False)
        self.message_user(request, ngettext("%d course retirée des modèles.",
                                            "%d courses retirées des modèles.", n) % n,
                          messages.SUCCESS)


@admin.register(AliasCourse)
class AliasCourseAdmin(admin.ModelAdmin):
    list_display = ("slug", "course", "cree_le")
    search_fields = ("slug", "course__nom")
    autocomplete_fields = ["course"]


@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ("nom", "code", "course", "epreuve", "ordre")
    list_filter = (("course", admin.RelatedOnlyFieldListFilter),)
    search_fields = ("nom", "code", "course__nom", "course__uid")
    list_select_related = ("course",)


@admin.register(InvitationProprietaire)
class InvitationProprietaireAdmin(admin.ModelAdmin):
    """Invitations envoyees depuis enduroller (fiche 7.2)."""

    list_display = ("email", "course", "cree_le", "expire_le", "acceptee_le")
    search_fields = ("email", "course__nom")
    readonly_fields = ("email", "course", "cree_le", "expire_le", "acceptee_le")

    def has_add_permission(self, request):
        return False


# --- Statistiques globales (fiche 8.5) : vue de l'admin, superutilisateurs seulement ---

def vue_statistiques(request):
    from django.core.exceptions import PermissionDenied
    from django.template.response import TemplateResponse

    from .statistiques import statistiques_globales, tableau_courses

    if not request.user.is_superuser:
        raise PermissionDenied
    return TemplateResponse(request, "admin/statistiques.html", {
        **admin.site.each_context(request), "title": _("Statistiques"),
        "stats": statistiques_globales(), "courses": tableau_courses()})


_urls_admin = admin.site.get_urls


def _get_urls():
    from django.urls import path

    return [path("statistiques/", admin.site.admin_view(vue_statistiques),
                 name="statistiques")] + _urls_admin()


admin.site.get_urls = _get_urls
admin.site.index_template = "admin/index_meetnroll.html"
