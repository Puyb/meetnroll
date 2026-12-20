from django.contrib import admin

from .models import AppelIntegration


@admin.register(AppelIntegration)
class AppelIntegrationAdmin(admin.ModelAdmin):
    list_display = ("cree_le", "methode", "route", "statut", "duree_ms", "identifiant")
    list_filter = ("statut", "methode")
    search_fields = ("route", "identifiant")
    readonly_fields = [f.name for f in AppelIntegration._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
