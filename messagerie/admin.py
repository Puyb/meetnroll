"""Admin en lecture seule. Le corps des messages n'y figure jamais (§9.3) : l'admin ne lit une
conversation que depuis un signalement (fiche 4.2)."""
from django.contrib import admin

from .models import Blocage, Conversation, MailEntrant, ParticipantConversation


class LectureSeule(admin.ModelAdmin):
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ParticipantInline(admin.TabularInline):
    model = ParticipantConversation
    fields = ("user", "role", "lu_jusqua", "archivee", "jeton_revoque_le")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Conversation)
class ConversationAdmin(LectureSeule):
    list_display = ("pk", "course", "profil_equipe", "profil_equipier", "statut", "sens_initial",
                    "creee_le", "dernier_message_le")
    list_filter = ("statut", "sens_initial")
    search_fields = ("course__nom", "profil_equipe__nom", "profil_equipier__pseudo")
    fields = ("course", "profil_equipe", "profil_equipier", "annonce_equipe", "annonce_equipier",
              "initiateur", "sens_initial", "statut", "creee_le", "dernier_message_le",
              "acceptee_equipe_le", "acceptee_equipier_le", "conclue_le", "refusee_le",
              "refusee_par")
    readonly_fields = fields
    inlines = [ParticipantInline]


@admin.register(Blocage)
class BlocageAdmin(LectureSeule):
    list_display = ("user", "bloque", "cree_le")


@admin.register(MailEntrant)
class MailEntrantAdmin(LectureSeule):
    """Sans le corps des e-mails : seulement le resultat du traitement."""

    list_display = ("recu_le", "statut", "raison", "participant", "message_id")
    list_filter = ("statut", "raison")
    search_fields = ("message_id",)
