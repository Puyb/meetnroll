from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active", "date_joined")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Informations"), {"fields": ("first_name", "last_name")}),
        (
            _("Permissions"),
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        (_("Dates"), {"fields": ("last_login", "date_joined")}),
        (_("Bannissement"), {"fields": ("banni_le", "motif_bannissement", "banni_par")}),
    )
    readonly_fields = ("banni_le", "motif_bannissement", "banni_par")
    actions = ["bannir", "debannir"]
    list_filter = ("is_active", "is_staff", "banni_le")

    @admin.action(description="Bannir (motif obligatoire)")
    def bannir(self, request, queryset):
        from moderation.admin_actions import demander_texte
        from moderation.bannissement import bannir

        motif = demander_texte(self, request, queryset, "bannir", "Bannir les comptes")
        if not isinstance(motif, str):
            return motif
        for user in queryset.filter(banni_le__isnull=True).exclude(pk=request.user.pk):
            bannir(user, request.user, motif)
        self.message_user(request, "Compte(s) banni(s).")

    @admin.action(description="Débannir")
    def debannir(self, request, queryset):
        from moderation.bannissement import debannir

        for user in queryset.filter(banni_le__isnull=False):
            debannir(user)
        self.message_user(request, "Compte(s) débanni(s). Les annonces restent suspendues.")

    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),
    )
