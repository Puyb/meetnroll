"""Actions d'admin qui demandent un motif ou une note (fiche 4.3) : page intermediaire."""
from django.contrib.admin import helpers
from django.shortcuts import render


def demander_texte(modeladmin, request, queryset, action, titre, champ="motif",
                   obligatoire=True):
    """Affiche le formulaire, ou renvoie le texte saisi au deuxieme passage."""
    texte = (request.POST.get(champ) or "").strip()
    if request.POST.get("confirmer") and (texte or not obligatoire):
        return texte
    return render(request, "admin/moderation/motif.html", {
        **modeladmin.admin_site.each_context(request), "title": titre, "objets": queryset,
        "action": action, "champ": champ, "obligatoire": obligatoire,
        "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
        "opts": modeladmin.model._meta,
    })


def action_suspendre(modeladmin, request, queryset):
    from .models import Suspension
    from .suspensions import suspendre_annonce

    motif = demander_texte(modeladmin, request, queryset, "suspendre",
                           "Suspendre les annonces sélectionnées")
    if not isinstance(motif, str):
        return motif
    n = 0
    for annonce in queryset.select_related("course").filter(statut__in=["active",
                                                                         "desactivee"]):
        suspendre_annonce(annonce, Suspension.Origine.ADMIN, auteur=request.user, motif=motif)
        n += 1
    modeladmin.message_user(request, f"{n} annonce(s) suspendue(s).")


action_suspendre.short_description = "Suspendre (motif obligatoire)"
