"""Preremplissage d'une equipe apres son inscription sur enduroller (fiche 7.3). Le lien est
signe par enduroller (usage prefill-equipe) ; il ne contient pas de donnee personnelle
sensible, seulement l'e-mail du gerant, prerempli et modifiable."""
from courses.models import Course

from .actif import integration_active
from .signature import JetonInvalide, verifier


def lire(jeton, user=None) -> dict:
    """Valeurs de preremplissage ; JetonInvalide (ou JetonExpire), Course.DoesNotExist."""
    donnees = verifier("prefill-equipe", jeton)
    course = Course.objects.get(enduroller_key=donnees.get("course", ""))
    categorie = course.categories.filter(code=donnees.get("categorie", "")).first()
    places = donnees.get("places")
    profils = []
    if user is not None and user.is_authenticated:
        from annonces.models import ProfilEquipe

        profils = list(ProfilEquipe.objects.filter(
            responsable=user, nom__iexact=(donnees.get("nom") or "").strip())
            .values_list("pk", flat=True))
    return {
        "course": {"uid": course.uid, "nom": course.nom, "visible": course.visible,
                   "periode": course.periode},
        "nom": donnees.get("nom", ""),
        "pays": donnees.get("pays", ""),
        "email": donnees.get("email", ""),
        "categorie": categorie.pk if categorie else None,
        "places": max(int(places), 1) if isinstance(places, int) else None,
        "composition_h": donnees.get("composition_h"),
        "composition_f": donnees.get("composition_f"),
        "profils_existants": profils,
    }


def equipe_enduroller(jeton, course) -> dict:
    """Champs du lien avec l'equipe enduroller a memoriser sur l'annonce (numero, et nombre
    d'equipiers pour 7.6), si le jeton vaut pour la course ; un jeton invalide est ignore
    (l'annonce se cree normalement)."""
    if not integration_active():
        return {}
    try:
        donnees = verifier("prefill-equipe", jeton)
    except JetonInvalide:
        return {}
    if donnees.get("course") != course.enduroller_key:
        return {}
    nombre = donnees.get("nombre")
    return {"enduroller_equipe": str(donnees.get("equipe", ""))[:50],
            "enduroller_nombre_au_lien": nombre if isinstance(nombre, int) else None}
