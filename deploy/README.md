# Déploiement de Meet and Roll

Meet and Roll tourne d'abord sur le serveur d'enduroller, **sans rien partager avec lui** : compose, base PostgreSQL, Redis, médias, sauvegardes et boîte mail sont propres à Meet and Roll. Le seul élément commun est le reverse proxy, configuré par nom de domaine. Les deux sites ne communiquent que par leurs URL publiques. Déménager revient donc à déplacer le compose, restaurer la base et les médias, puis changer le DNS.

Les commandes ci-dessous supposent que l'on est dans le dossier du dépôt et que :

```
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
```

## 1. Prérequis

- Docker avec le plugin Compose.
- Accès au DNS du domaine Meet and Roll : `meet.enduroller.fr` pour l'instant, c'est la valeur de `SITE_DOMAIN`.
- Un certificat TLS pour ce nom (Let's Encrypt).
- La boîte mail dédiée et les enregistrements mail (MX de `reply.`, SPF, DKIM, DMARC) : voir les fiches 3.4 et 3.6.

## 2. Première installation

```
git clone <dépôt> /srv/meetnroll && cd /srv/meetnroll
cp .env.example .env
```

Dans `.env`, au minimum :

| Variable | Valeur de production |
|---|---|
| `SECRET_KEY` | longue chaîne aléatoire (`python3 -c "import secrets; print(secrets.token_urlsafe(50))"`) |
| `DEBUG` | `False` |
| `DEV_SERVER` | `False` |
| `VITE_DEV` | `False` |
| `SITE_DOMAIN` | `meet.enduroller.fr` |
| `HTTPS` | `True` (cookies `Secure` et préfixe `__Host-`) |
| `SITE_URL`, `ALLOWED_HOSTS`, `REPLY_DOMAIN`, `DEFAULT_FROM_EMAIL` | **vides** : ils sont déduits de `SITE_DOMAIN` |
| `DB_PASSWORD` | mot de passe aléatoire |
| `EMAIL_*`, `SERVER_EMAIL`, `ADMIN_EMAILS` | SMTP sortant ; `ADMIN_EMAILS` reçoit les erreurs 500 |
| `BANNISSEMENT_CLE` | chaîne aléatoire, **à ne jamais changer** ensuite (fiche 4.3) |

Puis :

```
docker compose up -d --build
docker compose exec django ./manage.py createsuperuser --email admin@exemple.fr
```

Le superutilisateur n'a pas de mot de passe : il se connecte par code reçu par e-mail sur `/connexion`, puis accède à `/admin/`.

Services lancés : `django` (uwsgi, port 8000 lié à `127.0.0.1` seulement), `worker` (e-mails), `cron` (tâches planifiées), `db`, `redis`. Le service `mail-in` (relève des réponses par e-mail) s'active, une fois la fiche 3.4 livrée, avec `COMPOSE_PROFILES=mail-in`.

## 3. Mise à jour

```
git pull
docker compose up -d --build
```

Les migrations et `collectstatic` sont joués au démarrage par `docker-start.sh`. La SPA est construite dans l'image (étage Node du `Dockerfile`) : aucun serveur Node ne tourne en production.

## 4. Reverse proxy

Exemple de vhost nginx : [`nginx-meetnroll.conf`](nginx-meetnroll.conf), avec redirection HTTP → HTTPS, en-têtes `X-Forwarded-*` et taille maximale d'upload. Certificat propre à ce nom :

```
certbot --nginx -d meet.enduroller.fr
```

Côté Django, avec `HTTPS=True` : `SECURE_PROXY_SSL_HEADER` (en-tête `X-Forwarded-Proto`), `CSRF_TRUSTED_ORIGINS` déduit de `SITE_URL`, cookies `__Host-mnr_session` et `__Host-mnr_csrf`. HSTS est actif **sans** `includeSubDomains`, avec une durée réglable par `HSTS_SECONDES` (1 jour par défaut, à porter à un an une fois le HTTPS stable). Sur `meet.enduroller.fr`, HSTS ne couvre que ce nom ; il n'engage pas le reste d'`enduroller.fr`.

**IP du client** : Django la lit dans la dernière entrée de `X-Forwarded-For`, celle qu'ajoute nginx (`$proxy_add_x_forwarded_for`). Les limites de débit d'allauth (demandes de code, inscriptions) et Turnstile s'en servent. `PROXIES_DE_CONFIANCE` donne le nombre de proxies devant Django : 1 par défaut avec `HTTPS=True`, à passer à 2 si un CDN est placé devant nginx. Une valeur trop basse ferait compter toutes les requêtes sur l'IP du CDN, une valeur trop haute laisserait le client choisir son IP. Les compteurs sont dans le cache Redis (base 1), partagé par tous les processus uwsgi.

**Isolation des cookies** : le vhost ne doit **ni réécrire ni ajouter d'attribut `Domain`** aux cookies (`proxy_cookie_domain` interdit), ni transmettre les cookies d'enduroller par une configuration commune.

## 5. Vérifications après déploiement

```
curl -fsS https://meet.enduroller.fr/api/v1/sante      # {"ok": true}
curl -fsS -o /dev/null -w "%{http_code}\n" https://meet.enduroller.fr/   # 200
curl -sI https://meet.enduroller.fr/ | grep -i set-cookie      # __Host-mnr_csrf ; Secure ; aucun Domain=
curl -s -o /dev/null -w "%{http_code}\n" https://meet.enduroller.fr/api/v1/docs   # 404 (DEBUG=False)
```

## 6. Sauvegardes

[`sauvegarde.sh`](sauvegarde.sh) produit un `pg_dump` (format custom) et une archive du volume `media`. Il supprime les sauvegardes de plus de `RETENTION_JOURS` jours (14 par défaut), uniquement les fichiers `meetnroll-*` de son dossier, puis copie les nouvelles hors du serveur si `COPIE_DISTANTE` est défini (rsync). À planifier par le cron de l'hôte :

```
15 3 * * * cd /srv/meetnroll && COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml COPIE_DISTANTE=sauvegarde@autre-serveur:meetnroll/ deploy/sauvegarde.sh /srv/sauvegardes/meetnroll
```

### Restauration

[`restauration.sh`](restauration.sh) **remplace** la base et les médias :

```
deploy/restauration.sh /srv/sauvegardes/meetnroll/meetnroll-db-AAAA-MM-JJ_HHMMSS.dump \
                       /srv/sauvegardes/meetnroll/meetnroll-media-AAAA-MM-JJ_HHMMSS.tar.gz
```

Procédure testée le 19/12/2026 sur des volumes neufs (projet Compose séparé) : sauvegarde de la pile de développement, restauration, puis vérification que les comptes et les fichiers médias sont revenus.

## 7. Déménagement ou changement de domaine

1. Sauvegarde (§6) sur l'ancien serveur, puis copie des deux fichiers.
2. Nouveau serveur : installation (§2) avec le même `.env`, en adaptant `SITE_DOMAIN` si le domaine change. Garder `SECRET_KEY` et `BANNISSEMENT_CLE`.
3. `docker compose up -d db redis`, puis `deploy/restauration.sh …`.
4. DNS web vers le nouveau serveur, vhost et certificat pour le nom.
5. Enregistrements mail du domaine (SPF, DKIM, DMARC, MX de `reply.<SITE_DOMAIN>`) : fiche 3.6.
6. Vérifications (§5).

Les sessions en cours sont perdues lors d'un changement de domaine : les cookies sont liés au nom d'hôte. Les membres se reconnectent par code.

## 8. Intégration avec enduroller (facultative, lot 7)

Meet and Roll fonctionne sans enduroller. L'intégration ne s'active que si `ENDUROLLER_URL`, `INTEGRATION_SECRET` et `INTEGRATION_API_KEY` sont définis dans `.env` ; sinon ses routes (`/api/v1/integration/…`) répondent 404 et aucun lien n'est affiché.

- `INTEGRATION_SECRET` : secret partagé de signature des liens, au moins 32 octets aléatoires, identique des deux côtés.
- `INTEGRATION_SECRET_ANCIENS` : secrets précédents, séparés par des virgules, encore acceptés en vérification. Pour changer de secret : placer l'ancien ici, mettre le nouveau dans `INTEGRATION_SECRET` des deux côtés, puis retirer l'ancien une fois les liens en circulation expirés (30 jours au plus).
- `INTEGRATION_API_KEY` : clé qu'enduroller envoie (`Authorization: Bearer …`), distincte du secret.

Vérification : `curl -H "Authorization: Bearer $INTEGRATION_API_KEY" https://<domaine>/api/v1/integration/ping` répond `{"ok": true}`. Les appels sont journalisés dans l'admin (« Appels d'intégration »), sans données personnelles.
