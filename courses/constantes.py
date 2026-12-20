"""Constantes des courses, des categories et des profils (fiche 1.1, reprises en 2.1)."""
from django.utils.translation import gettext_lazy as _

# Sexe d'un equipier (profil, fiche 2.1)
SEXE_CHOICES = [
    ("H", _("Homme")),
    ("F", _("Femme")),
]

# Mixite d'une categorie : memes codes qu'enduroller
MIXITE_CHOICES = [
    ("H", _("Hommes")),
    ("F", _("Femmes")),
    ("HX", _("Hommes ou mixte")),
    ("FX", _("Femmes ou mixte")),
    ("X", _("Mixte")),
    ("", _("Sans critère")),
]

PATINS_CHOICES = [
    ("indifferent", _("Indifférent")),
    ("en_ligne", _("En ligne")),
    ("quad", _("Quad")),
]

LIEN_ORGANISATION_CHOICES = [
    ("officiel", _("Organisateur officiel")),
    ("benevole", _("Bénévole ou fan")),
    ("autre", _("Autre")),
]

# Age minimum pour utiliser Meet and Roll (§9.2)
AGE_MAJORITE = 18

# uid de course interdits : ils entreraient en collision avec les routes de Django
# (meetnroll/urls.py, PREFIXES_RESERVES) ou de la SPA (frontend/src/router).
UID_RESERVES = frozenset({
    "api", "admin", "static", "media", "_allauth", "compte", "connexion", "inscription",
    "mes-courses", "mon-espace", "messages", "nouvelle",
})
# Les alias sont a la racine du site (fiche 8.3) : ils ne peuvent reprendre aucune route de la
# SPA (frontend/src/router/index.ts).
ALIAS_RESERVES = UID_RESERVES | frozenset({
    "moi", "courses", "annonces", "desinscription", "integration", "cgu", "confidentialite",
    "mentions-legales", "edition-a-venir", "__debug__",
})
