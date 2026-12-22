# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## État du dépôt

Meet and Roll v2 : un site qui met en relation des équipiers sans équipe et des équipes de roller (courses d'endurance) qui ont des places à pourvoir. Le projet est porté par l'organisateur des 24h du Mans, et les 24h du Mans sont la course cible du MVP.

Livré : les lots 0 à 8 (une branche `tache/lot-<n>-…` par lot, un commit par tâche). Le lot 7 n'est fait que côté Meet and Roll : 7.0 et 7.4, ainsi que les parties enduroller de 7.1 à 7.6 (page d'arrivée, liens signés, envoi des places), restent à faire dans le dépôt enduroller, sauf la 7.2 et le client HTTP de la 7.1 (branche enduroller `feature/meetnroll-course`, `inscriptions/meetnroll.py`). Les traductions DE et IT (8.2) sont des brouillons à faire relire ; les pages légales (4.4) sont des brouillons avec des champs entre crochets à compléter par le porteur. La conception :

La conception :

- `docs/specification.md` : la spécification. **Elle fait foi.** Toutes les décisions du porteur sont tracées au §11 (Q1 à Q33), avec les sections concernées.
- `docs/taches/README.md` : conventions du code, gabarit des fiches et index des tâches avec leurs dépendances.
- `docs/taches/<id>-<slug>.md` : une fiche par tâche du §12 (lots 0 à 8 ; le MVP correspond aux lots 0 à 4). Chaque fiche donne les modèles, l'API, les écrans, les critères d'acceptation et les tests.
- `docs/recherche IA pour DEV site meet and roll.docx` : le cahier des charges d'origine (v1, conçu pour Wix). Il est largement dépassé par la spec.

Le travail se fait **tâche par tâche** : lire la fiche, puis les sections de la spec qu'elle cite, et livrer sur une branche `tache/<id>-<slug>`. La fiche 0.1 (squelette) doit être faite en premier. Je conseille de prototyper tôt la réception des e-mails (3.4) : c'est le point le plus risqué.

**Quand une décision change** : mettre à jour la spec (section concernée et tableau du §11), toutes les fiches touchées (les trouver par `grep` dans `docs/taches/`) et l'index si les dépendances bougent. Une fiche ne doit jamais contredire la spec.

## Commandes

```
cp .env.example .env
cp docker-compose.override.yml.dist docker-compose.override.yml   # dev : code monté + serveur Vite (VITE_DEV=True)
docker compose up --build                         # django, worker, cron, db, redis (+ vite avec l'override)
docker compose exec django ./manage.py createsuperuser --email moi@exemple.fr   # sans mot de passe
scripts/test.sh                                   # tests backend dans Docker (vrai PostgreSQL) ; échoue aussi si une migration manque
scripts/test.sh comptes.tests.test_comptes        # un module, une classe ou une méthode
scripts/node.sh npm run test                      # Vitest (Node tourne dans un conteneur : rien à installer sur l'hôte)
scripts/node.sh npm run lint                      # ESLint ; aussi : type-check, build
scripts/api-check.sh --ecrire                     # après toute modification d'API : regénère frontend/openapi.json et src/api/schema.d.ts (à committer)
scripts/test-e2e.sh                               # Playwright + Mailpit dans Docker (base meetnroll_e2e neuve) ; options de pytest acceptées (-k, -x)
```

Lint Python : `ruff check .` (config `ruff.toml`). La CI (`.github/workflows/ci.yml`) lance backend, frontend, `api-check` et le build de l'image. Production : `docker-compose.prod.yml` et `deploy/README.md`.

Le service `mail-in` (relève IMAP, fiche 3.4, `deploy/mail.md`) ne démarre qu'avec le profil compose `mail-in` ; `releve_mails --fichier x.eml` traite un e-mail sans IMAP. Les tâches planifiées sont des commandes `manage.py` lancées par le service `cron` (supercronic + `deploy/crontab`).

Pièges déjà rencontrés : les erreurs 422 du code métier passent par `ErreurMetier` (`erreur_champ`, `erreurs_en_422`) pour garder leur message, les autres erreurs Pydantic reçoivent un message générique traduit ; un `ModelSchema` de django-ninja écrase les annotations des classes mélangées et rend facultatifs la clé primaire et les champs `blank=True` (déclarer les types exacts dans la classe même) ; `ngettext` sur une chaîne source française exige un catalogue `fr` (sinon règle anglaise : « 0 équipiers ») ; `docker compose up --build` qui ne reconstruit pas toujours l'image avant de répondre (vérifier le code dans le conteneur en cas de comportement « ancien ») ; redis-py est épinglé en 5.2 (la v8 casse channels_redis) ; PrimeVue est épinglé en 4.5 (MIT ; la v5 est sous licence commerciale PrimeUI) ; TypeScript reste en 5.x (la v7 casse l'outillage) ; dans les tests Vitest, `fetch` est simulé par `simulerFetch` (`tests/aides.ts`, via `vi.stubGlobal` : le client openapi-fetch le résout à chaque appel), et `tests/setup.ts` fournit `matchMedia` et `ResizeObserver`, absents de jsdom mais utilisés par PrimeVue ; le Select de PrimeVue traite la valeur `''` comme « aucune sélection » (passer par une valeur sentinelle).

## Pile et projet de référence

Même pile backend qu'**enduroller** (`../enduroller`, branche `feature/course-edition-v2`) : Python 3.12, Django 5.2, PostgreSQL, Redis, Channels 4 avec un worker `mail`. On reprend aussi ses habitudes : noms métier en français, factory_boy plutôt que des fixtures, tests toujours dans Docker. Quelques différences voulues :

- **API** : django-ninja sous `/api/v1/`, une seule `NinjaAPI` dans `meetnroll/api.py` et un routeur par app. Le frontend est une SPA Vue 3 + TypeScript + PrimeVue, servie par Django (django-vite). Django injecte les balises meta et Open Graph côté serveur.
- **Authentification** : django-allauth headless, **connexion uniquement par code e-mail, sans aucun mot de passe** (y compris pour l'admin Django). Session et CSRF par cookie, sans JWT.
- **Configuration** : tous les secrets sont dans `.env`, jamais dans `docker-compose.yml`. Le domaine est paramétrable (`SITE_DOMAIN`, `meet.enduroller.fr` par défaut, et `REPLY_DOMAIN` qui en découle).
- **Indépendance vis-à-vis d'enduroller** : base, Redis, fichiers et boîte mail séparés. Le seul canal entre les deux projets est HTTP : liens signés HMAC et API serveur à serveur (lot 7). Meet and Roll doit fonctionner sans enduroller.
- **Cookies** : *host-only* (jamais d'attribut `Domain`), avec des noms propres (`__Host-mnr_session` et `__Host-mnr_csrf` en production). Ils ne doivent jamais être partagés avec enduroller, même sous le même domaine parent.

Les apps Django (`comptes`, `courses`, `annonces`, `messagerie`, `matchmaking`, `moderation`, `mails`, `integration`) et leurs règles sont décrites dans `docs/taches/README.md`.

## Règles métier transverses (à connaître avant de toucher au code)

- **Course à un seul niveau** : pas d'« édition ». On recrée une course chaque année par duplication (`dupliquee_de`). Chaque course a un **propriétaire unique**, sans système d'accréditation, et doit être activée par l'admin du site. Les bornes de dates suivent la règle d'enduroller : inscriptions fermées **à partir du jour** de `date_fermeture_inscriptions`, course visible le jour de la course puis invisible le lendemain.
- **Profils et annonces** : un profil (d'équipier, ou d'équipe) est permanent, alors qu'une annonce vaut pour une seule course. Une annonce peut être **publique ou privée**. Un profil suffit pour contacter : profil, annonce et message tiennent dans un seul formulaire (fiche 2.9), réservé aux membres connectés ; un visiteur sans compte passe d'abord par la page de création de compte, puis revient sur le formulaire (Q33). Les champs propres à une course (`participations_course`, `meilleur_temps`) vont dans l'annonce, pas dans le profil.
- **Confidentialité** : seuls **l'âge (et la date de naissance) et l'e-mail** sont masqués. La règle est appliquée par des schémas de sortie distincts dans l'API (fiche 2.3 bis), pas seulement dans l'interface. Aucun filtre ni aucune explication de score ne doit permettre de retrouver l'âge. Le service est réservé aux majeurs.
- **Éligibilité aux catégories** : uniquement des règles déclaratives évaluées côté serveur (âge, sexe, patins). La fonction de validation JavaScript des catégories d'enduroller n'est pas reprise.
- **Messagerie** : chaque conversation relie un profil d'équipe et un profil d'équipier, pour une course. Elle fonctionne par **double acceptation** : quand les deux parties ont accepté, l'équipe perd une place, et les annonces passent « pourvue » quand il le faut. Refuser ferme la conversation. Une conversation conclue accepte toujours des messages.
- **E-mails relayés** : les adresses ne sont jamais exposées. Les notifications portent un `Reply-To` du type `r+<jeton>@<REPLY_DOMAIN>`, et les réponses sont relevées en IMAP sur le serveur mail existant. Tout envoi passe en asynchrone par `mails.envoyer(...)` (canal Channels `mail`). Les e-mails ne contiennent que des liens, jamais une action déclenchée par un GET.
- **Matchmaking** : score sans aucun critère géographique (objectif, niveau, expérience). Une annonce privée reçoit des suggestions mais n'est suggérée à personne. Une paire qui a déjà une conversation n'est plus jamais suggérée.

## Langue

La documentation, les noms métier et les messages de commit sont en français. L'interface est en FR et EN au MVP, puis en DE et IT.
