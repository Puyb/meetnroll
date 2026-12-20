from django.contrib import admin

from moderation.admin_actions import action_suspendre

from .models import AnnonceEquipe, AnnonceEquipier, ProfilEquipe, ProfilEquipier


@admin.register(ProfilEquipier)
class ProfilEquipierAdmin(admin.ModelAdmin):
    # date_naissance est visible : l'admin n'est accessible qu'aux superutilisateurs.
    list_display = ("pseudo", "user", "sexe", "niveau", "patins", "cree_le")
    search_fields = ("pseudo", "user__email")
    list_filter = ("sexe", "niveau", "patins")
    raw_id_fields = ("user",)


@admin.register(ProfilEquipe)
class ProfilEquipeAdmin(admin.ModelAdmin):
    list_display = ("nom", "responsable", "pays", "niveau", "cree_le")
    search_fields = ("nom", "responsable__email")
    list_filter = ("niveau",)
    raw_id_fields = ("responsable",)


class AnnonceAdmin(admin.ModelAdmin):
    actions = [action_suspendre]
    list_filter = ("statut", "publique", ("course", admin.RelatedOnlyFieldListFilter))
    list_select_related = ("profil", "course")
    raw_id_fields = ("profil",)
    filter_horizontal = ("categories",)
    readonly_fields = ("publiee_le", "cree_le", "modifie_le")


@admin.register(AnnonceEquipier)
class AnnonceEquipierAdmin(AnnonceAdmin):
    list_display = ("profil", "course", "statut", "publique", "objectif", "cree_le")
    search_fields = ("profil__pseudo", "profil__user__email", "course__nom")


@admin.register(AnnonceEquipe)
class AnnonceEquipeAdmin(AnnonceAdmin):
    list_display = ("profil", "course", "places", "statut", "publique", "cree_le")
    search_fields = ("profil__nom", "profil__responsable__email", "course__nom")
