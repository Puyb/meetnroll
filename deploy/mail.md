# Messagerie relayée : configuration mail

Meet and Roll relaie les échanges par e-mail sans jamais dévoiler les adresses (fiches 3.3 à 3.6).

## Envoi

- `From` des notifications : `notifications@<SITE_DOMAIN>` (`DEFAULT_FROM_EMAIL`), SMTP sortant `EMAIL_*`.
- Chaque notification porte `Reply-To: r+<jeton>@<REPLY_DOMAIN>` (`REPLY_DOMAIN` vaut `reply.<SITE_DOMAIN>` par défaut). Les enregistrements SPF, DKIM et DMARC sont décrits par la fiche 3.6.

## Réception (`releve_mails`, service compose `mail-in`)

1. DNS : `MX reply.<SITE_DOMAIN> → <serveur mail>`.
2. Une boîte **dédiée** à Meet and Roll (par exemple `in@reply.<SITE_DOMAIN>`) reçoit tout ce qui est adressé à `r+*@reply.<SITE_DOMAIN>` et `bounce+*@reply.<SITE_DOMAIN>` : sous-adressage (délimiteur `+`) ou boîte « fourre-tout » du sous-domaine. L'adresse complète doit rester lisible dans `Delivered-To` ou `X-Original-To`. Même si le serveur est partagé avec enduroller, la boîte est propre à Meet and Roll (déménagement indépendant).
3. Les messages adressés à `notifications@<SITE_DOMAIN>` sont redirigés vers la même boîte ; ils y sont ignorés (`destinataire_inconnu`) et journalisés.
4. `.env` : `MAIL_IN_HOST`, `MAIL_IN_PORT` (993, IMAPS), `MAIL_IN_USER`, `MAIL_IN_PASSWORD`, `MAIL_IN_DOSSIER` (`INBOX`), `MAIL_IN_DOSSIER_TRAITES` (`traites`), `MAIL_IN_DOSSIER_REJETES` (`rejetes`), `MAIL_IN_INTERVALLE` (60 s, si le serveur ne gère pas IDLE).
5. Démarrage : `COMPOSE_PROFILES=mail-in docker compose up -d`. La commande crée les dossiers `traites` et `rejetes`, traite tout `INBOX` puis attend (IDLE, relancé toutes les 25 minutes).

Chaque e-mail est journalisé dans `MailEntrant` (admin Django, sans le corps) : accepté, ignoré (doublon, automatique, destinataire inconnu), rejeté (jeton inconnu, autre expéditeur, conversation close, vide) ou erreur. Les rejets vont dans `rejetes`.

```
docker compose exec mail-in ./manage.py releve_mails --une-fois            # une passe
docker compose exec mail-in ./manage.py releve_mails --dossier rejetes     # retraiter après correction
docker compose exec django ./manage.py releve_mails --fichier message.eml  # sans IMAP (diagnostic)
```
