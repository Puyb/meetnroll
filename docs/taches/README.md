# Tâches Meet and Roll v2

Une fiche par tâche du §12 de la [spécification](../specification.md). La spécification fait foi. Une fiche précise une tâche ; elle ne change pas une décision de la spec. Si une fiche et la spec se contredisent, il faut corriger la fiche, ou faire valider un changement de la spec.

## Conventions communes à toutes les tâches

### Structure du dépôt

```
manage.py
meetnroll/              # projet Django : settings/, urls.py, asgi.py, api.py (NinjaAPI), routing.py
comptes/                # User personnalisé (connexion par e-mail), intégration allauth, préférences
courses/                # Course, Categorie, éligibilité
annonces/               # ProfilEquipier, ProfilEquipe, AnnonceEquipier, AnnonceEquipe
messagerie/             # Conversation, ParticipantConversation, Message, MessageEnAttente, Blocage, réception des mails
matchmaking/            # Suggestion, moteur de score, digests
moderation/             # Signalement, suspensions, limites de débit
mails/                  # MailLog, envoi asynchrone (canal Channels `mail`), gabarits d'e-mails
integration/            # enduroller : liens signés, API serveur à serveur
frontend/               # Vue 3 + Vite + TypeScript (SPA)
e2e/                    # Playwright (pytest-playwright)
scripts/                # test.sh, test-e2e.sh, etc.
deploy/                 # crontab, configuration du reverse proxy, documentation de déploiement
docs/                   # spécification et fiches de tâches
```

### Règles

- **Langue du code** : les noms métier sont en français, comme dans enduroller (`Course`, `date_fermeture_inscriptions`, `ProfilEquipier`). Le code technique générique peut rester en anglais. Les textes d'interface passent par vue-i18n (FR et EN) côté frontend et par `gettext` côté Django (e-mails).
- **Modèle utilisateur** : `comptes.User` personnalisé dès la première migration (connexion par e-mail, sans `username`), créé en 0.1.
- **API** : une seule instance `NinjaAPI` dans `meetnroll/api.py`, montée sur `/api/v1/`, avec un routeur par app (`<app>/api.py`) et des schémas dans `<app>/schemas.py`. Authentification par cookie de session et CSRF, sans JWT. allauth headless est monté sur son préfixe par défaut (`/_allauth/browser/v1/`).
- **Confidentialité** : l'âge, la date de naissance et l'e-mail ne figurent **jamais** dans un schéma de sortie public (voir 2.3 bis).
- **Dates** : fuseau `Europe/Paris`. Utiliser `django.utils.timezone.localdate()` plutôt que `date.today()`.
- **E-mails** : toujours en asynchrone via `mails.envoyer(...)` (canal Channels `mail`, voir 0.5), jamais `send_mail` directement dans une requête.
- **Tâches planifiées** : commandes `manage.py`, lancées par le service `cron` du compose (supercronic + `deploy/crontab`, voir 0.1). Pas de Celery.
- **Tests** : `scripts/test.sh` lance les tests backend dans Docker, sur une vraie base PostgreSQL, avec des données construites par factory_boy (`<app>/factories.py`). Vitest pour le frontend, Playwright pour les parcours de bout en bout.
- **Git** : une branche par tâche, `tache/<id>-<slug>` (par exemple `tache/1.3-ecrans-proprietaire`).
- **Définition de « terminé »** : tous les critères d'acceptation sont cochés, les tests sont écrits et passent, et la documentation est mise à jour si besoin (README, `.env.example`, `deploy/`).

### Gabarit d'une fiche

```
# [id] Titre

| Lot | Taille | Dépend de | Débloque | Spec |
|---|---|---|---|---|

## Objectif
## Contexte
## Périmètre (Inclus / Exclu)
## Spécification détaillée
## Critères d'acceptation   (cases à cocher)
## Tests
## Points d'attention
```

## Index

Les tâches marquées **MVP** doivent être livrées avant l'ouverture publique (avant l'ouverture des inscriptions aux 24h du Mans).

### Lot 0 : Socle (MVP)

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 0.1 | [Dépôt, Docker Compose, settings, tests](0.1-socle-depot-docker.md) | M | — |
| 0.2 | [Comptes : allauth headless](0.2-comptes-allauth.md) | M | 0.1, 0.5 |
| 0.3 | [API django-ninja et client TypeScript](0.3-api-ninja.md) | S | 0.1 |
| 0.4 | [Frontend Vue 3](0.4-frontend-vue.md) | M | 0.1, 0.3 |
| 0.5 | [Envoi de mails asynchrone](0.5-mails-asynchrones.md) | S | 0.1 |
| 0.6 | [Intégration continue et déploiement](0.6-ci-deploiement.md) | M | 0.1 à 0.5 |

### Lot 1 : Courses et catégories (MVP)

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 1.1 | [Modèles Course et Categorie](1.1-modeles-course-categorie.md) | M | 0.1 |
| 1.2 | [Activation des courses par l'admin](1.2-admin-activation.md) | S | 1.1, 0.5 |
| 1.3 | [Écrans propriétaire de course](1.3-ecrans-proprietaire.md) | L | 1.1, 0.2, 0.3, 0.4 |
| 1.4 | [Activation d'office et réaffectation](1.4-activation-office-reaffectation.md) | S | 1.2, 1.3 |
| 1.5 | [Accueil et page de course](1.5-accueil-page-course.md) | M | 1.1, 0.4 |

### Lot 2 : Profils et annonces (MVP)

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 2.1 | [Modèles profils et annonces](2.1-modeles-profils-annonces.md) | M | 1.1 |
| 2.2 | [Éligibilité individuelle](2.2-eligibilite.md) | S | 1.1, 2.1 |
| 2.3 | [Formulaires de profil](2.3-formulaires-profils.md) | M | 2.1, 0.4 |
| 2.3 bis | [Schémas d'API par visibilité](2.3b-schemas-visibilite.md) | S | 2.1, 0.3 |
| 2.4 | [Formulaire d'annonce](2.4-formulaire-annonce.md) | M | 2.2, 2.3 |
| 2.5 | [Listes et filtres](2.5-listes-filtres.md) | L | 2.3 bis, 1.5 |
| 2.6 | [Fiches détaillées](2.6-fiches-detaillees.md) | M | 2.3 bis |
| 2.7 | [Mon espace](2.7-mon-espace.md) | M | 2.4 |
| 2.8 | [Tâches planifiées des annonces](2.8-taches-planifiees-annonces.md) | M | 2.1, 0.5 |
| 2.9 | [Candidature en une étape](2.9-candidature-une-etape.md) | L | 2.4, 3.1, 0.2 |

### Lot 3 : Messagerie (MVP)

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 3.1 | [Modèles de messagerie](3.1-modeles-messagerie.md) | M | 2.1 |
| 3.2 | [Interface de messagerie](3.2-interface-messagerie.md) | L | 3.1, 0.4 |
| 3.3 | [Notifications sortantes](3.3-notifications-sortantes.md) | M | 3.1, 0.5 |
| 3.4 | [Réception des réponses par e-mail](3.4-reception-mails.md) | L | 3.3 |
| 3.5 | [Bounces (VERP)](3.5-bounces.md) | S | 3.4 |
| 3.6 | [Délivrabilité](3.6-delivrabilite.md) | S | 0.5 |

### Lot 4 : Modération, anti-abus, RGPD (MVP)

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 4.1 | [Turnstile et limites de débit](4.1-turnstile-limites.md) | S | 2.9, 3.1 |
| 4.2 | [Signalements](4.2-signalements.md) | M | 3.1 |
| 4.3 | [Suspension et bannissement](4.3-suspension-bannissement.md) | S | 4.2 |
| 4.4 | [Pages légales](4.4-pages-legales.md) | S | 0.4 |
| 4.5 | [Export, suppression, purge](4.5-export-suppression-purge.md) | M | 3.1 |
| 4.6 | [Parcours de bout en bout](4.6-e2e-playwright.md) | M | lots 1 à 3 |

### Lot 5 : Matchmaking

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 5.1 | [Moteur de score](5.1-moteur-score.md) | M | 2.2 |
| 5.2 | [Compatibilité de composition](5.2-composition.md) | M | 5.1 |
| 5.3 | [Suggestions et recalcul](5.3-suggestions-calcul.md) | M | 5.1 |
| 5.4 | [Onglet Suggestions](5.4-onglet-suggestions.md) | M | 5.3 |
| 5.5 | [Digests](5.5-digests.md) | M | 5.3, 0.5 |

### Lot 6 : Équipes en formation

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 6.1 | [Compteurs de groupes compatibles](6.1-compteurs-groupes.md) | S | 5.3 |
| 6.2 | [Lancer une équipe en formation](6.2-equipe-en-formation.md) | M | 6.1 |
| 6.3 | [Suggestion ciblée de formation](6.3-suggestion-formation.md) | S | 6.2, 5.5 |

### Lot 7 : Intégration enduroller

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 7.0 | [Préalable : ajout d'équipiers après inscription](7.0-prealable-enduroller.md) | M à L | — |
| 7.1 | [Liens signés et API serveur à serveur](7.1-liens-signes-api.md) | M | MVP |
| 7.2 | [Création de course depuis enduroller](7.2-creation-course-enduroller.md) | M | 7.1 |
| 7.3 | [Préremplissage après inscription](7.3-preremplissage-inscription.md) | S | 7.1 |
| 7.4 | [Liens « Pas d'équipe ? »](7.4-liens-pas-d-equipe.md) | S | 7.2 |
| 7.5 | [Transfert de l'équipier](7.5-transfert-equipier.md) | M | 7.0, 7.1 |
| 7.6 | [Webhook des places (facultatif)](7.6-webhook-places.md) | S | 7.1 |

### Lot 8 : Extensions

| # | Fiche | Taille | Dépend de |
|---|---|---|---|
| 8.1 | [Tableau de bord du propriétaire](8.1-tableau-de-bord.md) | M | MVP |
| 8.2 | [Traductions DE et IT](8.2-traductions-de-it.md) | S | MVP |
| 8.3 | [Modèles de course et alias d'URL](8.3-modeles-alias.md) | M | 1.3 |
| 8.4 | [Prévenir les anciens participants](8.4-prevenir-anciens.md) | S | 1.3, 0.5 |
| 8.5 | [Statistiques globales de l'admin](8.5-statistiques-admin.md) | S | 8.1 |
