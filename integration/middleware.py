"""Journal des appels de l'API d'integration (fiche 7.1) : route, statut, duree, identifiant
metier ; jamais le corps de la requete ni de la reponse."""
import time

PREFIXE = "/api/v1/integration/"


class JournalIntegration:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(PREFIXE):
            return self.get_response(request)
        debut = time.monotonic()
        reponse = self.get_response(request)
        from .actif import integration_active

        if integration_active():
            from .models import AppelIntegration

            AppelIntegration.objects.create(
                methode=request.method, route=request.path[:200], statut=reponse.status_code,
                duree_ms=int((time.monotonic() - debut) * 1000),
                identifiant=getattr(request, "integration_identifiant", ""))
        return reponse
