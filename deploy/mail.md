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

## Délivrabilité (fiche 3.6)

### Enregistrements DNS

Valeurs indicatives pour `SITE_DOMAIN=meet.enduroller.fr` (à adapter au serveur réel ; à refaire pour un autre domaine) :

| Nom | Type | Valeur | Rôle |
|---|---|---|---|
| `meet.enduroller.fr` | TXT | `v=spf1 a:<hôte du serveur> -all` (`~all` au début) | SPF du domaine du `From` |
| `reply.meet.enduroller.fr` | MX | `10 <hôte du serveur>` | Réponses (3.4) et bounces (3.5) |
| `reply.meet.enduroller.fr` | TXT | `v=spf1 a:<hôte du serveur> -all` | SPF de l'enveloppe VERP `bounce+…@reply…` (c'est elle que SPF contrôle) |
| `mnr2027._domainkey.meet.enduroller.fr` | TXT | clé publique DKIM RSA 2048 **propre à Meet and Roll** | Signature `d=meet.enduroller.fr` |
| `_dmarc.meet.enduroller.fr` | TXT | `v=DMARC1; p=none; rua=mailto:<boîte de l'exploitant>; adkim=r; aspf=r` | DMARC propre, d'abord en observation (recommandé) |
| PTR de l'IP | PTR | `<hôte du serveur>`, cohérent avec le `HELO`/`EHLO` | Reverse DNS |

- **DMARC** : sans enregistrement propre, la politique d'`enduroller.fr` s'applique (son `sp=` ou son `p=`) et ses rapports arrivent chez enduroller. Un enregistrement propre garde les deux projets séparables. Passage à `p=quarantine` après 2 à 4 semaines de rapports propres (décision d'exploitation).
- **Alignement** : enveloppe en `reply.meet.enduroller.fr`, `From` en `meet.enduroller.fr` : accepté en alignement relaxé (`aspf=r`). La signature DKIM `d=meet.enduroller.fr` est toujours alignée. Ne jamais réutiliser la clé DKIM d'enduroller.
- **DKIM** : OpenDKIM, Rspamd… signent tout ce qui part avec `From: *@meet.enduroller.fr`. Sélecteur daté (`mnr2027`) pour pouvoir changer de clé.

### Serveur SMTP

- Compte SMTP authentifié dédié à Meet and Roll (STARTTLS ou TLS), autorisé à utiliser `notifications@<SITE_DOMAIN>` en `From` et `bounce+*@<REPLY_DOMAIN>` en enveloppe.
- IP absente des listes de blocage (vérifier régulièrement).
- Les e-mails partent en texte brut avec une partie HTML simple, sans pixel de suivi, avec un `Message-ID` sur le domaine d'envoi.

### Liste de vérification

`docker compose exec django ./manage.py envoie_mail_test <adresse>` envoie un e-mail **fictif** (ni donnée de membre, ni jeton réel), avec les mêmes en-têtes qu'une notification.

1. Envoyer un code de connexion, une notification (conversation de test) et un rappel à des comptes de test Gmail, Outlook.com et Orange : boîte de réception, `SPF=pass`, `DKIM=pass`, `DMARC=pass` dans « Afficher l'original ».
2. `envoie_mail_test` vers un outil d'évaluation (mail-tester…) : objectif 9/10 ou plus.
3. Répondre depuis ces trois messageries : la réponse doit revenir dans la conversation (3.4).
4. Quand les digests (5.5) existent : Gmail affiche le lien de désinscription natif.

### Déménagement ou changement de domaine

1. Refaire le tableau DNS pour le nouveau `SITE_DOMAIN` / `REPLY_DOMAIN`, nouvelle clé DKIM, PTR du nouveau serveur.
2. Changer les variables d'environnement (`SITE_DOMAIN`, `EMAIL_*`, `MAIL_IN_*`).
3. Garder quelques semaines l'ancien MX de `reply.…` pointé vers la boîte : des membres répondront encore à d'anciennes notifications.
