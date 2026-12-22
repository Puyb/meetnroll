from django.contrib import admin

from .models import AdresseSuspendue, MailLog


@admin.register(MailLog)
class MailLogAdmin(admin.ModelAdmin):
    list_display = ("cree_le", "destinataire", "type", "sujet", "statut")
    list_filter = ("statut", "type")
    search_fields = ("destinataire",)
    date_hierarchy = "cree_le"
    exclude = ("contenu",)  # corps de l'e-mail en attente d'envoi : jamais montre

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AdresseSuspendue)
class AdresseSuspendueAdmin(admin.ModelAdmin):
    """Supprimer une ligne leve la suspension (fiche 3.5)."""

    list_display = ("email", "raison", "depuis", "nb_bounces")
    search_fields = ("email",)
    readonly_fields = ("email", "raison", "depuis", "nb_bounces", "dernier_diagnostic")
    actions = ["lever"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Lever la suspension")
    def lever(self, request, queryset):
        queryset.delete()
