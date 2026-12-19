# Conventions de l'API

API REST django-ninja, montée sur `/api/v1/` (instance unique `meetnroll/api.py`). Le schéma est publié sur `/api/v1/openapi.json`. La documentation interactive `/api/v1/docs` n'est servie que si `DEBUG`.

## Organisation

- Un routeur par app : `<app>/api.py` expose `router = Router(tags=["<app>"])`, ajouté dans `meetnroll/api.py`.
- Schémas dans `<app>/schemas.py` : suffixe `In` pour les entrées, `Out` pour les sorties. Il y a un schéma de sortie par niveau de visibilité quand c'est nécessaire (`…PublicOut`, `…ConversationOut`, `…ProprietaireOut`, fiche 2.3 bis). **L'âge, la date de naissance et l'e-mail n'apparaissent dans aucun schéma utilisé par une route publique.** Seul `MoiOut` contient un e-mail : celui du compte connecté.
- Chemins en français, au pluriel, en kebab-case (`/courses/{uid}`, `/mes-courses`). Les courses sont désignées par leur `uid` (slug), les autres objets par leur `id`.

## Authentification et permissions (`meetnroll/api_outils.py`)

- Par défaut (`public`) : lecture ouverte à tous. Le jeton CSRF est exigé sur les méthodes modifiantes (POST, PUT, PATCH, DELETE), même pour un visiteur anonyme.
- `auth=session` : membre connecté par cookie de session, avec CSRF sur les méthodes modifiantes.
- `@membre_verifie` : refuse (403) un compte dont l'e-mail n'est pas vérifié.
- `auth=None` : aucune vérification. À réserver aux routes en lecture seule qui doivent répondre sans aucun cookie (par exemple `/sante`).
- Permissions métier vérifiées dans la vue, avec des fonctions utilitaires par app (par exemple `courses.permissions.est_proprietaire`). On répond **404 plutôt que 403** quand l'existence de l'objet ne doit pas être révélée.
- Le client envoie le jeton dans l'en-tête `X-CSRFToken`. Le nom du cookie CSRF (`__Host-mnr_csrf` en production, `mnr_csrf` en HTTP) est injecté dans la page par Django : il n'est jamais écrit en dur côté frontend.

## Erreurs, pagination, formats

- Format standard `{"detail": …}`. Erreur de validation métier : 422 avec `{"detail": [{"loc": ["body", "<champ>"], "msg": "...", "type": "..."}]}`, produite par `raise erreur_champ(champ, message)`, pour que le frontend l'associe au champ. Conflit métier : 409 avec `{"detail": …, "code": "<code>"}`, produit par `raise Conflit(code, message)` ou par une `TransitionInterdite` des annonces (`inscriptions_closes`, `annonce_existante`…). Les services métier valident par `full_clean()` et lèvent une `ValidationError` de Django ; la vue les appelle dans `with erreurs_en_422():`, qui produit le même format (`__all__` pour une erreur non rattachée à un champ).
- Pagination `PageNumberPagination` (`page`, `page_size` ; 20 par défaut, 100 au maximum).
- Dates en ISO 8601. Les datetimes sont en UTC dans l'API, affichées en `Europe/Paris` par le frontend.
- Fichiers : `multipart/form-data`, par des endpoints dédiés (`POST …/logo`, `POST …/photo`).

## Client TypeScript

`frontend/openapi.json` est exporté depuis l'API, puis `npm run api:generate` produit `frontend/src/api/schema.d.ts` (openapi-typescript), utilisé par le client `openapi-fetch` (`frontend/src/api/client.ts`). Après une modification d'API, lancer `scripts/api-check.sh --ecrire` et committer les deux fichiers. La CI vérifie qu'ils sont à jour.
