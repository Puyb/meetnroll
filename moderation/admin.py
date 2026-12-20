"""File de traitement des signalements (fiche 4.2) et suspensions (4.3). Une conversation n'est
lisible par l'admin que depuis le signalement d'un de ses messages (vue journalisee)."""
from django.contrib import admin, messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.db.models import Count, OuterRef, Subquery
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from .admin_actions import demander_texte
from .bannissement import est_bannie
from .models import AdresseBannie, Signalement, Suspension
from .suspensions import lever_suspension, maintenir_suspension


@admin.register(Signalement)
class SignalementAdmin(admin.ModelAdmin):
    list_display = ("cree_le", "cible_type", "lien_cible", "course", "motif", "statut",
                    "nb_meme_cible", "auteur")
    list_filter = ("statut", "motif", "cible_type", ("course", admin.RelatedOnlyFieldListFilter))
    readonly_fields = ("auteur", "cible_type", "cible_id", "lien_cible", "course", "motif",
                       "commentaire", "cree_le", "traite_par", "traite_le", "apercu")
    fields = ("statut", "note_traitement", *readonly_fields)
    actions = ["marquer_fonde", "marquer_non_fonde"]

    def get_queryset(self, request):
        meme = (Signalement.objects.filter(cible_type=OuterRef("cible_type"),
                                           cible_id=OuterRef("cible_id"))
                .order_by().values("cible_type").annotate(n=Count("pk")).values("n"))
        return (super().get_queryset(request).select_related("cible_type", "course", "auteur")
                .annotate(nb=Subquery(meme)))

    def get_ordering(self, request):
        return ["-cree_le"]

    def has_add_permission(self, request):
        return False

    @admin.display(description="signalements sur la cible", ordering="nb")
    def nb_meme_cible(self, obj):
        return obj.nb

    @admin.display(description="cible")
    def lien_cible(self, obj):
        cible = obj.cible
        if cible is None:
            return "—"
        if obj.cible_type.model == "message":
            url = reverse("admin:moderation_conversation_signalee", args=[obj.pk])
            return format_html('<a href="{}">Lire la conversation</a>', url)
        meta = cible._meta
        url = reverse(f"admin:{meta.app_label}_{meta.model_name}_change", args=[cible.pk])
        return format_html('<a href="{}">{}</a>', url, str(cible))

    @admin.display(description="aperçu")
    def apercu(self, obj):
        cible = obj.cible
        if cible is None:
            return "—"
        texte = (getattr(cible, "message", "") or getattr(cible, "presentation", "")
                 or getattr(cible, "corps", ""))
        return texte[:2000] if obj.cible_type.model != "message" else "(voir la conversation)"

    def _traiter(self, request, queryset, statut):
        n = queryset.update(statut=statut, traite_par=request.user, traite_le=timezone.now())
        self.message_user(request, f"{n} signalement(s) mis à jour. Les actions sur l'annonce "
                                   "(suspendre, lever, bannir) sont dans sa fiche.",
                          messages.SUCCESS)

    @admin.action(description="Marquer fondé")
    def marquer_fonde(self, request, queryset):
        self._traiter(request, queryset, Signalement.Statut.FONDE)

    @admin.action(description="Marquer non fondé")
    def marquer_non_fonde(self, request, queryset):
        self._traiter(request, queryset, Signalement.Statut.NON_FONDE)

    def get_urls(self):
        return [path("<int:pk>/conversation/", self.admin_site.admin_view(self.conversation),
                     name="moderation_conversation_signalee"), *super().get_urls()]

    def conversation(self, request, pk):
        """Conversation entiere, en lecture seule, uniquement depuis un message signale."""
        if not request.user.is_superuser:
            raise PermissionDenied
        signalement = get_object_or_404(Signalement, pk=pk, cible_type__model="message")
        message = signalement.cible
        if message is None:
            raise PermissionDenied
        conversation = message.conversation
        LogEntry.objects.log_action(
            user_id=request.user.pk, content_type_id=ContentType.objects.get_for_model(
                Signalement).pk, object_id=signalement.pk, object_repr=str(signalement),
            action_flag=CHANGE, change_message=f"Lecture de la conversation {conversation.pk}")
        return render(request, "admin/moderation/conversation.html", {
            **self.admin_site.each_context(request), "signalement": signalement,
            "conversation": conversation, "messages_conversation": conversation.messages.all(),
            "message_signale": message, "title": f"Conversation {conversation.pk}",
        })


class AExaminerFilter(admin.SimpleListFilter):
    title = "à examiner"
    parameter_name = "a_examiner"

    def lookups(self, request, model_admin):
        return [("oui", "À examiner"), ("actives", "Actives")]

    def queryset(self, request, queryset):
        if self.value() == "oui":
            return queryset.a_examiner()
        if self.value() == "actives":
            return queryset.actives()
        return queryset


@admin.register(Suspension)
class SuspensionAdmin(admin.ModelAdmin):
    list_display = ("cree_le", "course", "annonce", "origine", "auteur", "levee_le",
                    "maintenue_le")
    list_filter = (AExaminerFilter, "origine", ("course", admin.RelatedOnlyFieldListFilter))
    readonly_fields = [f.name for f in Suspension._meta.fields]
    actions = ["lever", "maintenir"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Lever la suspension")
    def lever(self, request, queryset):
        note = demander_texte(self, request, queryset, "lever", "Lever les suspensions",
                              champ="note", obligatoire=False)
        if not isinstance(note, str):
            return note
        for suspension in queryset.actives():
            lever_suspension(suspension.annonce, request.user, note)
        self.message_user(request, "Suspension(s) levée(s).")

    @admin.action(description="Maintenir la suspension")
    def maintenir(self, request, queryset):
        note = demander_texte(self, request, queryset, "maintenir", "Maintenir les suspensions",
                              champ="note")
        if not isinstance(note, str):
            return note
        for suspension in queryset.actives():
            maintenir_suspension(suspension.annonce, request.user, note)
        self.message_user(request, "Suspension(s) maintenue(s).")


@admin.register(AdresseBannie)
class AdresseBannieAdmin(admin.ModelAdmin):
    """Empreintes seulement. « Vérifier une adresse » calcule l'empreinte sans rien stocker."""

    list_display = ("cree_le", "motif", "banni_par")
    readonly_fields = ("empreinte", "cree_le", "banni_par", "motif")
    change_list_template = "admin/moderation/adressebannie_liste.html"

    def has_add_permission(self, request):
        return False

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        # Retire le parametre avant la liste (sinon l'admin le prend pour un filtre inconnu).
        request.GET = request.GET.copy()
        adresse = (request.GET.pop("verifier", [""])[0] or "").strip()
        if adresse:
            extra_context["verification"] = {"adresse": adresse,
                                             "bannie": est_bannie(adresse)}
        return super().changelist_view(request, extra_context)
