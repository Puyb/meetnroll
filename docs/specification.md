# Meet and Roll v2 : spécification

> Statut : **proposition, à valider**. Les décisions du 19/12/2026 sont intégrées (récapitulatif au §11) : questions Q1 à Q13, propriétaire unique par course, course sans niveau « édition », pas de critère géographique, pas de connexion par compte externe, double acceptation dans les conversations, connexion sans mot de passe, domaine paramétrable. Plus aucune question n'est ouverte (Q14 tranchée : seuls l'âge et l'e-mail sont masqués).
>
> Porteur du projet : **l'organisateur des 24h du Mans** (24h Rollers). Course cible du MVP : **24h du Mans**.
>
> Sources : brouillon du créateur (`docs/recherche IA pour DEV site meet and roll.docx`, ci-après « le cahier »), demande du 19/12/2026, code d'enduroller (branche `feature/course-edition-v2`).

---

## 1. Objectif et périmètre

Meet and Roll met en relation, pour une **course de roller en équipe**. Une course est un événement daté : on en recrée une chaque année, par duplication de la précédente.

- des **équipiers** qui veulent courir mais n'ont pas d'équipe ;
- des **équipes** qui ont des places à pourvoir.

Changements par rapport au cahier, qui visait un module Wix dédié aux 24h du Mans :

| Cahier (v1, Wix) | v2 |
|---|---|
| Une seule course (24h du Mans), catégories écrites en dur | **Plusieurs courses**, créées par leurs organisateurs, activées par l'admin du site, avec des catégories configurables |
| Module intégré à 24rollers.com | **Site autonome**, une page par course (lien direct utilisable depuis le site de la course) |
| Il faut une annonce pour exister | **Un profil suffit** pour candidater auprès d'une équipe, dans un seul formulaire (après la création du compte, Q33). Publier une annonce est facultatif |
| Contact par e-mail *ou* messagerie privée : deux mécanismes | **Un seul mécanisme** : une conversation stockée sur le site, notifiée par e-mail, à laquelle on peut répondre par e-mail. Les adresses restent masquées |
| Consultation manuelle uniquement | En plus : **suggestions automatiques** (matchmaking) et e-mails périodiques |
| — | **Intégration optionnelle avec enduroller** |

Ce que la v2 ne cherche pas à faire : gérer les inscriptions ou les paiements (rôle d'enduroller ou du site de la course), servir de forum communautaire (voir §7.4), gérer des mineurs (§9.2) ou s'intégrer techniquement au site Wix des 24h (hors périmètre pour l'instant : un simple lien suffit).

---

## 2. Acteurs et rôles

| Acteur | Peut |
|---|---|
| **Visiteur** (non connecté) | Voir la page d'accueil, les courses à venir, les listes d'annonces et les fiches (avec les restrictions du §9.2) |
| **Membre** (compte **majeur** avec e-mail vérifié, §9.2) | Gérer son profil d'équipier, ses profils d'équipe et ses annonces ; contacter et échanger ; recevoir des suggestions |
| **Propriétaire de course** (le membre qui l'a créée) | Créer, dupliquer et modifier ses courses, définir les catégories, voir les statistiques de ses courses, suspendre une annonce publiée sur ses courses |
| **Admin du site** (superuser) | Activer les courses, modérer (signalements, suspensions, bannissements), voir les statistiques globales |

Il n'y a **pas de système d'accréditation**. Une course a **un seul propriétaire**, son créateur (`Course.proprietaire`). Un même compte peut à la fois posséder des courses, avoir un profil d'équipier et gérer des profils d'équipe. Rien de tout cela ne demande d'autorisation, sauf l'activation d'une nouvelle course par l'admin (§3.1). En cas de passage de relais dans une association, l'admin réaffecte la course à un autre compte depuis l'admin Django. Des co-gestionnaires pourront être ajoutés plus tard si le besoin apparaît.

---

## 3. Parcours principaux

### 3.1 Propriétaire : créer une course

1. Un membre ouvre « Créer une course ». Il part d'une page vierge ou **d'une course existante** : la sienne de l'an dernier, ou plus tard un modèle proposé par le site (§4.2). Il renseigne :
   - le nom, l'organisateur, le lieu, le site web, le logo, la description, le lien avec l'organisation officielle ;
   - la **date de la course** et la **date de fermeture des inscriptions** ;
   - le lien vers les inscriptions officielles.
2. Il définit les **catégories** (§4.3). Elles sont déjà copiées si la course a été dupliquée.
3. La course est créée **inactive**. L'admin reçoit un e-mail, l'active depuis l'admin Django, et le propriétaire est prévenu par e-mail (même mécanisme qu'enduroller : `Course.save()`).
   - Exception proposée : une course que son propriétaire duplique à partir d'une de ses courses **déjà activées** est **activée d'office**, et l'admin est simplement notifié. Sinon, les 24h du Mans attendraient chaque année une validation déjà donnée.
4. Le propriétaire **publie** la course quand elle est prête. Elle apparaît sur l'accueil si elle est activée **et** publiée, jusqu'à la date de la course. Après cette date, elle n'est plus visible (§4.1).

### 3.2 Visiteur : page d'accueil

- Une carte par course visible, triée par date : logo, nom, date, lieu, compteurs (« 14 équipiers cherchent une équipe · 6 équipes ont des places »).
- Sur chaque carte : un lien vers la page de la course et deux boutons :
  - **« Je veux participer, mais je n'ai pas d'équipe »** ;
  - **« J'ai une équipe qui propose des places »**.
- Le bouton « Je veux participer » mène à la **liste des équipes** de la course, d'où l'on candidate (§3.3), avec en évidence la possibilité de « Publier mon annonce sans contacter d'équipe ». Le bouton « J'ai une équipe » mène symétriquement à la liste des équipiers et à « Publier l'annonce de mon équipe ».

### 3.3 Équipier : candidater en un formulaire, publier une annonce si on veut

**Principe (Q5)** : pour contacter une équipe, il faut un **profil**, pas une annonce publiée. Le premier contact tient en **un seul formulaire** (profil, annonce et message).

**Il faut un compte (Q33)** : un visiteur sans compte qui clique sur « Candidater » (ou « Contacter », côté équipe) arrive sur la page commune « créer un compte / se connecter » (§8.3, Q30), comme pour « Publier mon annonce ». Après la saisie du code, il revient directement sur le formulaire de contact. Aucun compte, profil ni message n'est donc créé pour une adresse saisie dans le formulaire de contact : une adresse ne peut pas recevoir de candidature ou de code de connexion à l'initiative d'un tiers.

**Candidater depuis la fiche d'une équipe** : le bouton « Candidater » ouvre un formulaire unique, qui dépend de l'état du membre.

| État du membre | Le formulaire contient |
|---|---|
| Compte sans profil d'équipier | **Profil d'équipier** (§4.4) + **annonce pour cette course** : catégories visées (seules les catégories éligibles sont proposées, §5), objectif, participations à cette course, meilleur temps (§4.6) + **message** à l'équipe + case **« Publier aussi mon annonce pour cette course »** |
| Profil, mais rien sur cette course | Annonce pour cette course (préremplie depuis son annonce sur la course d'origine si celle-ci a été dupliquée, sinon objectif repris de sa dernière annonce), message, case « Publier aussi mon annonce » |
| Profil et annonce (publique ou non) sur cette course | Le message seul |

À l'envoi, le profil et l'annonce pour cette course sont créés au besoin (l'annonce est **privée** si la case n'est pas cochée, §4.6), puis le message part et la conversation s'ouvre (§3.5).

**Ensuite, depuis son profil**, le membre peut :

- contacter d'autres équipes, de cette course ou d'une autre. Pour une autre course, le formulaire de contact demande les catégories visées et l'objectif, ce qui crée l'annonce (privée par défaut) pour cette course ;
- **publier** son annonce (elle devient visible dans la liste des équipiers et suggérée aux équipes), la modifier, la **désactiver** (la masquer, avec possibilité de la réactiver), la marquer **« j'ai trouvé une équipe »** ou la supprimer.

Le profil est permanent et resservira d'une course et d'une année à l'autre, comme le cahier le demandait.

**Publier une annonce sans contacter personne** reste possible depuis la page de la course : même formulaire, sans message, avec la publication cochée.

### 3.4 Équipe : même principe

Symétrique de §3.3. Pour contacter un équipier, il faut un **profil d'équipe** (un membre peut en gérer plusieurs), créé dans le même formulaire que le premier message si besoin, avec la case « Publier aussi notre annonce ».

L'annonce d'équipe contient les catégories, le **nombre de places**, le profil recherché (sexe facultatif), la composition actuelle (facultative, §5.2), l'objectif et un message. Si une équipe cherche pour plusieurs catégories, elle peut cocher plusieurs catégories dans une même annonce. Le cahier prévoyait plusieurs annonces pour ce cas ; une annonce multi-catégories le couvre plus simplement.

### 3.5 Échanger

1. Le premier message crée une **conversation** entre un profil d'équipe et un profil d'équipier, pour une course (§4.7).
2. Le destinataire voit d'où vient le message : « Les Rouleurs · 2 places en Prestige mixte » d'un côté ; de l'autre, la fiche de l'équipier (tout sauf l'âge et l'e-mail, §9.2) et son annonce pour la course, même si elle est privée.
3. Le destinataire reçoit un e-mail qui contient le message ; il répond sur le site ou **directement par e-mail** (§7).
4. Dans « Mes messages », chaque participant peut archiver la conversation, **bloquer** l'autre membre ou **signaler** un message.
5. **Double acceptation**. Seul le responsable de l'équipe décide des places, et seul l'équipier retire son annonce. Dans le fil de la conversation, chacun dispose donc de deux boutons, tant que la conversation est ouverte :
   - **« Accepter »** (côté équipe : « Accepter dans l'équipe » ; côté équipier : « Rejoindre cette équipe »). On peut annuler sa propre acceptation tant que l'autre n'a pas accepté. Quand **les deux** ont accepté, la conversation est **conclue** et tout s'automatise :
     - l'équipe perd une place ; à 0 place, son annonce passe « pourvue » ;
     - l'annonce de l'équipier passe « pourvue » ;
     - les acceptations en attente devenues sans objet sont annulées, et les personnes concernées sont prévenues (autres équipes de cet équipier, autres équipiers d'une équipe désormais complète) ;
     - si l'intégration enduroller est active, on propose à l'équipier de transmettre ses informations (§10.4).
     
     Les messages restent possibles après la conclusion, pour s'organiser.
   - **« Refuser »** met fin à la conversation : plus aucun message, ni sur le site ni par e-mail. L'autre partie reçoit une notification neutre. La conversation reste lisible et archivable, et la paire n'est plus jamais suggérée.
   
   Il n'y a pas de retour automatique après une conclusion. En cas d'erreur, le responsable remonte ses places à la main et l'équipier réactive son annonce. Les e-mails de notification contiennent des liens vers la conversation, jamais un bouton qui agirait directement.

### 3.6 Suggestions (matchmaking)

- Dans « Mon espace », un onglet **Suggestions** classe les annonces publiques compatibles (§6). Un équipier dont l'annonce est privée reçoit quand même des suggestions d'équipes, mais il n'est pas suggéré aux équipes. Chaque suggestion propose deux actions : « Contacter » et « Pas intéressé » (la suggestion est alors masquée).
- Un **e-mail périodique** liste les **nouvelles** suggestions. Fréquence au choix : jamais, hebdomadaire (par défaut) ou quotidienne. L'e-mail n'est envoyé que s'il y a du nouveau, et il contient un lien de désinscription en un clic.

### 3.7 Rappels d'actualité

Le problème classique des bourses d'annonces, c'est que les annonces périmées s'accumulent. Pour l'éviter :

- toutes les **3 semaines** (valeur réglable), un e-mail demande « Votre annonce est-elle toujours d'actualité ? » avec deux liens, « Oui » et « Non, désactiver » ;
- sans réponse après deux rappels, l'annonce est **désactivée automatiquement**, et son auteur peut la réactiver en un clic ;
- à la **date de fermeture des inscriptions**, les annonces passent en statut **expirée** (§4.1).

---

## 4. Modèle de données

Il s'inspire d'enduroller (`Categorie`, envoi des mails) en le simplifiant : **un seul niveau `Course`**, sans séparation course / édition (on recrée une course chaque année, par duplication), et **pas d'`Accreditation`** (un seul propriétaire par course). Une course Meet and Roll correspond à une *édition* enduroller.

```
User (allauth) ─1:1─ ProfilEquipier ──┬─1:n─ AnnonceEquipier (publique | privée)
     │                                └──────────┐
     │                                           ├─ Conversation (par course) ─ Message
     │                                ┌──────────┘        │
     └─1:n─ ProfilEquipe ─────────────┴─1:n─ AnnonceEquipe  ParticipantConversation
User ─1:n─ Course (propriétaire) ─1:n─ Categorie
Suggestion(annonce_equipe, annonce_equipier, score, …)
Signalement, Blocage, MailLog
```

### 4.1 Course (un seul niveau)

`proprietaire` (FK user), `nom`, `uid` (slug unique ; par convention avec l'année, comme `24h-du-mans-2027`), `organisateur`, `ville`, `pays`, `url`, `url_inscription`, `logo`, `description`, `lien_organisation` (choix : organisateur officiel / bénévole ou fan / autre, pour aider l'admin à décider), **`date_course`**, **`date_fermeture_inscriptions`** (≤ `date_course`), `date_age` (facultative : date de calcul des âges, par défaut `date_course`, comme dans enduroller), `active` (validée par l'admin), `publiee` (par le propriétaire), `dupliquee_de` (FK vers une course, facultatif), `modele` (booléen : proposée comme modèle), `enduroller_key` (facultatif, clé `course/edition` côté enduroller).

Comportement selon la période. Les bornes sont celles d'enduroller : les inscriptions sont fermées **à partir du jour** de `date_fermeture_inscriptions` (le dernier jour ouvert est la veille), et la course reste visible le jour de la course, puis disparaît le lendemain.

| Période | Course visible | Nouvelles annonces et candidatures | Conversations existantes | Suggestions et digests |
|---|---|---|---|---|
| Avant la fermeture des inscriptions | oui | oui | oui | oui |
| Entre la fermeture et la date de course | oui, avec la mention « inscriptions closes » | non | oui (utile pour un remplacement de dernière minute) | non |
| Après la date de course | **non**, ni sur l'accueil ni par son URL (page « course terminée ») | non | lecture seule dans « Mes messages » | non |

### 4.2 Duplication et modèles

- « Créer à partir de… » copie toute la course **sauf** les dates, l'`uid`, les annonces et les conversations. Les catégories sont copiées.
- Les profils d'équipier et d'équipe sont permanents : rien n'est perdu d'une année sur l'autre. Seule l'annonce est à refaire, en quelques clics.
- **Modèles** (lot 8) : l'admin peut marquer une course comme modèle (`modele=True`), proposé à tous à la création (« 24h en équipe », « 6h en équipe », etc.).
- **Conséquence à connaître** : l'URL change chaque année, donc le lien depuis le site des 24h doit être mis à jour à chaque édition. Si c'est gênant, un alias stable (`/24h-du-mans/`) pourra rediriger vers la course la plus récente de la même lignée (`dupliquee_de`, lot 8).

### 4.3 Categorie : règles déclaratives uniquement

| Champ | Usage |
|---|---|
| `course` (FK), `nom`, `code`, `ordre` | |
| `epreuve` (texte, facultatif) | Regroupe les catégories à l'affichage. Le cahier distingue 24h, 12h et 6h au sein d'un même événement : `epreuve="24h"`, `nom="Prestige mixte"`, etc. |
| `min_equipiers`, `max_equipiers` | Contrôle de cohérence côté équipe (places + composition ≤ max) |
| `min_age`, `max_age` (nouveau, facultatif) | **Éligibilité individuelle** : âge à `date_age` |
| `sexe` (mêmes choix qu'enduroller : H, F, HX, FX, X, sans critère) | Pour un individu, H et F excluent l'autre sexe. HX, FX et X sont des règles **d'équipe**, utilisées par le calcul de composition (§5.2) |
| `patins` (indifférent / en ligne / quad) | Pour les catégories « Quads » du cahier |
| `description` | Règles complémentaires en texte libre (âge moyen, etc.) |

**Point contesté : pas de fonction de validation JavaScript.** Dans enduroller, `Categorie.validation` s'exécute **uniquement dans le navigateur**, pendant l'inscription. Le matchmaking, lui, a besoin de règles évaluables **côté serveur**, en tâche de fond, pour des centaines de paires. Les règles déclaratives ci-dessus couvrent toutes les catégories du cahier. Les règles plus fines (âge moyen, « au moins un adulte ») restent en texte dans la description : l'inscription officielle les vérifiera de toute façon.

Les catégories sont facultatives. Une course sans catégorie fonctionne tout de même, ce qui ménage l'évolution « randonnées / voyages roller 2027-2028 » du cahier sans la construire maintenant.

### 4.4 ProfilEquipier (1 par compte)

Règle de visibilité (Q4 et Q14, détail au §9.2) : la fiche publique d'un équipier montre **tous les champs sportifs, sexe compris** (il détermine les catégories), plus les **catégories possibles** (calculées, §5.1) et son annonce pour la course. **Seuls l'âge (et la date de naissance) et l'e-mail sont masqués.**

**Obligatoire**

| Champ | Fiche publique | Remarque |
|---|---|---|
| `pseudo` | oui | |
| `date_naissance` | **non**, ni la date ni l'âge | Sert à l'éligibilité. La date complète facilite aussi le transfert vers enduroller (§10.4). **Refusée si le membre a moins de 18 ans** à la date de saisie (§9.2) |
| `sexe` (H/F) | oui | Libellé : « Sexe (au sens du règlement sportif) ». Nécessaire aux catégories, qui sont binaires dans les règlements |
| `langues` (codes ISO 639-1, liste) | oui | Liste fermée, avec les langues les plus courantes en tête (fr, en, de, it, nl, es, pt, …) |
| `pratiques` (multi : loisir/rando, course loisir, vitesse, endurance, autre) | oui | |
| `niveau` (débutant, intermédiaire, confirmé, compétition) | oui | |
| `patins` (en ligne, quad, les deux) | oui | **Ajout** (catégories Quads) |

**Facultatif** (tous affichés) :

- `club` ;
- **pas de pays, de code postal ni de ville** : sans critère géographique (§6.2), ces données ne serviraient à rien. On ne les demande donc pas (minimisation RGPD) ;
- `experience_endurance` (aucune, 1 à 2 courses, plusieurs), `courses_passees` (texte libre, toutes courses confondues), `presentation` (texte) ;
- `photo` : **une seule photo, facultative** (Q11), redimensionnée et signalable, affichée publiquement.

Champs du cahier **déplacés dans l'annonce** : « expérience aux 24h » et « temps au tour au Mans » sont propres à une course. Quelqu'un peut avoir fait trois fois les 24h du Mans et jamais les 6h de Paris. Ils deviennent donc des champs génériques de l'annonce, `participations_course` et `meilleur_temps` (§4.6). Le profil ne garde que l'expérience générale.

### 4.5 ProfilEquipe (n par compte)

`nom`, `responsable` (FK user ; plusieurs co-gérants possibles plus tard), `nom_capitaine_public` (facultatif), `pays`, `ville`/`region` (affichés à titre informatif, jamais utilisés par le matchmaking), `langues_acceptees` (liste ISO), `site_web`, `logo` (une seule image, facultative), `pratiques`, `niveau`, `experience_endurance`, `courses_passees`, `presentation`. L'expérience de l'équipe sur la course précise est dans son annonce (§4.6).

Une équipe n'est pas une personne : sa fiche est entièrement publique, sauf le responsable. Comme dans le cahier, il n'y a pas de champ « e-mail de contact » : c'est l'e-mail du compte, jamais affiché.

### 4.6 Annonces

L'annonce représente **l'intention de participer à une course** (catégories, objectif, message). Elle existe dès qu'un membre candidate ou publie (§3.3), et sa **visibilité** est indépendante de son statut :

- `publique = True` : visible dans les listes, suggérée à l'autre camp ;
- `publique = False` (**annonce privée**) : visible uniquement des profils avec qui une conversation est ouverte. Le membre reçoit quand même des suggestions, mais n'est suggéré à personne.

Champs communs (base abstraite) : `course`, `categories` (M2M ; vide = « sans préférence », c'est-à-dire toutes les catégories éligibles), `objectif` (fun / performance / classement), **`participations_course`** (participations précédentes à **cette** course : aucune / 1 à 2 / 3 ou plus), **`meilleur_temps`** (texte libre facultatif sur cette course : temps au tour, distance parcourue, classement…), `message`, `publique`, `statut`, `publiee_le`, `confirmee_le` (dernier « toujours d'actualité »), `rappels_sans_reponse`.

- **AnnonceEquipier** : `profil` (FK ProfilEquipier). **Une seule** annonce non close par profil et par course.
- **AnnonceEquipe** : `profil` (FK ProfilEquipe), `places` (≥ 1 tant qu'elle est active), `sexe_recherche` (indifférent / H / F), `composition_h`, `composition_f` (facultatifs, nombre d'équipiers déjà présents, §5.2).

Cycle de vie :

```
active ⇄ désactivée (par l'auteur ou faute de réponse aux rappels)
   │            │
   ├──► pourvue (« j'ai trouvé », places = 0, ou conversation conclue) ──► active (« Rouvrir », manuel)
   ├──► expirée (date de fermeture des inscriptions passée)
   └──► suspendue (modération) ──► active (levée par l'admin)
```

« Rouvrir » une annonce pourvue est une action manuelle de son auteur. Elle n'est possible que si les inscriptions sont encore ouvertes et s'il n'existe pas d'autre annonce non close du même profil sur la course ; côté équipe, il faut aussi indiquer au moins une place. C'est le moyen de corriger une conclusion par erreur.

Une annonce est listée publiquement si elle est `active` **et** `publique`. Les rappels « toujours d'actualité » (§3.7) concernent toutes les annonces actives, privées comprises.

### 4.7 Messagerie

- **Conversation** : `course`, `profil_equipe`, `profil_equipier` (unique par triplet), `annonce_equipe` et `annonce_equipier` (FK vers les annonces de cette course, utilisées pour le contexte et la double acceptation. Une annonce existe toujours des deux côtés, éventuellement privée : le formulaire du premier contact la crée si besoin, §3.3 et §3.4), `statut` (ouverte / conclue / refusee), `acceptee_equipe_le`, `acceptee_equipier_le`, `conclue_le`, `refusee_le`, `refusee_par`, `creee_le`.
- **ParticipantConversation** : `conversation`, `user`, `jeton_reponse` (aléatoire, 128 bits, révocable), `lu_jusqua`, `archivee`.
- **Message** : `conversation`, `auteur`, `corps` (texte brut), `source` (web / e-mail), `cree_le`, `message_id_entrant` (déduplication).
- **Blocage** (`user`, `bloque`) ; **Signalement** (`auteur`, cible générique annonce / message / profil, `motif`, `statut`, `traite_par`).

### 4.8 Suggestion

`annonce_equipe`, `annonce_equipier`, `score`, `details` (JSON : pourquoi ça correspond), `calculee_le`, `notifiee_equipe_le`, `notifiee_equipier_le`, `ecartee_par_equipe`, `ecartee_par_equipier`. Ce modèle permet de n'envoyer que les nouveautés et de respecter les « pas intéressé ».

### 4.9 MailLog

Journal des e-mails sortants (destinataire, type, sujet, statut, erreur, bounce), sur le modèle de `Mail` dans enduroller. Le corps des messages, lui, n'est stocké durablement que dans `Message` : le `MailLog` ne garde l'e-mail que le temps de l'envoi, pour pouvoir le renvoyer s'il se perd, et l'efface dès que l'envoi aboutit ou échoue définitivement.

---

## 5. Éligibilité aux catégories

### 5.1 Éligibilité individuelle (côté serveur, une seule fonction Python partagée par l'API et le matchmaking)

Un équipier est éligible à une catégorie si :

- `min_age ≤ âge(date_naissance, course.date_age or course.date_course) ≤ max_age` ;
- `categorie.sexe == 'H'` ⇒ sexe H, et `categorie.sexe == 'F'` ⇒ sexe F ;
- `categorie.patins == 'quad'` ⇒ patins ∈ {quad, les deux} (et de même pour « en ligne »).

Le formulaire d'annonce n'affiche que les catégories éligibles. Les autres apparaissent grisées, avec la raison (« âge minimum 18 ans »).

### 5.2 Compatibilité de composition (côté équipe, facultative)

Si l'équipe a renseigné sa composition (`composition_h`, `composition_f`) et ses `places`, on vérifie pour chaque catégorie visée qu'un candidat de sexe *s* laisse encore **une issue possible** :

- X (mixte) : il faut au final au moins un H et une F. Avec 5 H et une seule place, seule une F est compatible ;
- HX : pas « que des femmes » ; FX : pas « que des hommes » ;
- `composition + places ≤ max_equipiers`.

Cette fonction pure, testée unitairement, alimente le filtre « sexe recherché » de manière automatique. Sans composition renseignée, seul `sexe_recherche` s'applique.

---

## 6. Matchmaking

### 6.1 Filtres éliminatoires

Pour une paire (annonce d'équipe *E*, annonce d'équipier *I*) :

1. même course, les deux annonces actives, *E* avec `places ≥ 1`. Une suggestion n'est **montrée** à un membre que si l'annonce de l'autre camp est publique : une annonce privée reçoit des suggestions, mais n'est proposée à personne ;
2. catégories : `cat(E) ∩ cat(I) ∩ éligibles(I) ≠ ∅` (une liste vide vaut toutes les catégories) et compatibilité de composition (§5.2) ;
3. au moins une langue commune entre `langues_acceptees(E)` et `langues(I)` ;
4. `sexe_recherche` respecté ;
5. aucun blocage entre les deux comptes, suggestion non écartée, aucune conversation existante entre les deux profils sur la course, quel que soit son statut.

### 6.2 Score (0 à 100), pondérations réglables dans les settings

| Critère | Poids indicatif | Calcul |
|---|---|---|
| Objectif (fun, perf, classement) | 50 | identique 50, voisin 25, opposé 0 |
| Niveau | 35 | écart 0 : 35, écart 1 : 15, écart 2 ou plus : 0 |
| Expérience d'endurance | 15 | écart 0 : 15, écart 1 : 7 |

Aucun critère géographique (décision du 19/12/2026).

Ces poids sont un **point de départ à calibrer** avec les premiers utilisateurs, pas une vérité. Une explication du score est affichée (« même objectif, niveau proche ») : l'utilisateur comprend pourquoi on lui propose cette annonce et peut corriger son profil. Cette explication ne révèle jamais l'âge.

### 6.3 Exécution

- Une commande `manage.py calcule_suggestions` (horaire, via cron) recalcule les paires des courses dont les inscriptions sont encore ouvertes. Le volume attendu (quelques centaines d'annonces par course au plus) permet un calcul complet sans optimisation particulière.
- Un recalcul ciblé est déclenché à la création ou à la modification d'une annonce : l'onglet Suggestions est donc à jour immédiatement.
- `manage.py envoie_digests` (quotidienne) envoie un e-mail à chaque membre dont la fréquence est atteinte et qui a des suggestions non notifiées.

### 6.4 Équipes en formation (dernière phase, valeur à confirmer)

L'idée de « proposer à plusieurs équipiers de créer leur équipe » est séduisante, mais elle me paraît la plus fragile du lot :

- former une équipe entre inconnus suppose que quelqu'un endosse le rôle de capitaine (inscription, paiement, logistique) ;
- avec quelques dizaines d'équipiers par course, les regroupements compatibles (même catégorie, langue commune, objectif proche) seront rares ;
- une version « groupe » exigerait des conversations à plusieurs, donc une messagerie plus complexe.

**Proposition minimale** :

1. Sur la page de la course et dans le digest : « 9 équipiers cherchent en Prestige mixte (dont 6 francophones) ».
2. Un bouton **« Je lance une équipe en formation »** transforme l'annonce d'équipier en annonce d'équipe : un profil d'équipe est créé, avec `composition` = soi-même et `places` = max − 1, et une mention « équipe en formation » s'affiche.
3. Le matchmaking standard fait le reste : les autres équipiers voient cette équipe dans leurs suggestions.
4. Pour amorcer, le digest suggère ce bouton aux équipiers d'un groupe compatible (même course, même catégorie, une langue commune) d'au moins `min_equipiers` personnes.

Cette version ne demande ni conversations de groupe ni nouvel algorithme de regroupement.

---

## 7. Messagerie et e-mails relayés

### 7.1 Principe

- Chaque message est **stocké** et affiché sur le site, dans un fil par conversation.
- À chaque nouveau message, le destinataire reçoit un e-mail avec :
  - `From: "Les Rouleurs via Meet and Roll" <notifications@domaine>` ;
  - `Reply-To: r+<jeton_reponse>@reply.domaine` ;
  - le message, une ligne de coupure `—— Répondez au-dessus de cette ligne ——`, l'historique récent et un lien vers la conversation ;
  - les en-têtes `In-Reply-To`/`References` pour que la conversation reste groupée dans sa messagerie.
- **Aucune adresse e-mail n'est jamais exposée**, ni dans les pages ni dans les e-mails.
- Regroupement : au plus un e-mail toutes les 10 minutes par conversation et par destinataire. Les messages arrivés pendant ce délai partent ensemble.

### 7.2 Réception des réponses par e-mail

1. Le mail arrive sur `r+<jeton>@reply.domaine`.
2. Traitement :
   - on retrouve le `ParticipantConversation` par son jeton (inconnu : rejet silencieux) ;
   - on vérifie que l'expéditeur correspond à l'e-mail du compte (après normalisation). Si ce n'est pas le cas, le message est rejeté et un e-mail explicatif part à l'adresse du compte (pas à l'expéditeur). Une notification transférée ne permet donc pas à un tiers d'écrire au nom du membre ;
   - **anti-boucle** : on ignore les messages qui portent `Auto-Submitted`, `X-Autoreply`, `Precedence: bulk/auto_reply` ou qui sont des réponses d'absence ;
   - on coupe le texte à la ligne de coupure, puis on applique un nettoyeur de citations multilingue (bibliothèque `mail-parser-reply`) en secours ;
   - pièces jointes : non transmises, et le message porte la mention « (pièce jointe non transmise) » ;
   - déduplication par `Message-ID`.
3. Le message est créé (`source = email`) et notifié normalement à l'autre partie.

Limite à signaler dans l'e-mail : une signature qui contient un téléphone ou une adresse sera transmise telle quelle. C'est le choix de l'utilisateur, mais il doit en être averti.

### 7.3 Infrastructure mail : serveur existant (décidé)

Le serveur mail existant (le même type d'installation que `mail.enduroller.fr`) gère le sous-adressage. On l'utilise donc pour l'envoi **et** pour la réception, sans prestataire :

- **Réception** : une boîte dédiée reçoit `r+<jeton>@reply.domaine` (sous-domaine dédié, MX pointant vers le serveur). Une commande Django `releve_mails` la relève en **IMAP** : IDLE si le serveur le permet, sinon toutes les minutes. Elle tourne dans un conteneur `mail-in` en boucle, comme le worker d'enduroller. C'est le même principe que `bounce-service`, mais en Python, pour éviter un second service Node. Les messages traités sont déplacés dans un dossier `traites/` (ou `rejetes/`), jamais supprimés tout de suite, pour pouvoir rejouer en cas de bug.
- **Bounces** : relevés dans la même boîte (adresse d'enveloppe `bounce+<id>@reply.domaine`, VERP), puis marqués dans `MailLog`.
- **Délivrabilité** : c'est le point à surveiller, puisqu'il n'y a pas de prestataire. Il faut SPF, DKIM et DMARC sur le domaine d'envoi, un reverse DNS cohérent et un en-tête `List-Unsubscribe` (RFC 8058) sur les digests. Les volumes restent faibles (quelques centaines de membres), ce qui limite le risque.

### 7.4 Faut-il utiliser Discourse ? Non pour la mise en relation, peut-être plus tard pour une communauté

Discourse est très bon dans son domaine (forum, modération, réponse par e-mail éprouvée), mais il ne convient pas ici :

- **Il ne supprime pas le point difficile.** La réponse par e-mail de Discourse exige elle aussi de recevoir des mails (relève POP3 ou conteneur `mail-receiver`) : la question d'infrastructure du §7.3 reste entière.
- **Il ajoute une seconde application à exploiter** : Rails, Sidekiq, sa propre base PostgreSQL et son propre Redis, au moins 2 Go de RAM, une installation imposée par leur Docker et des mises à jour fréquentes. C'est lourd pour un projet bénévole qui comptera quelques centaines d'utilisateurs par an.
- **Il casse le parcours.** On quitte l'application Vue pour une autre interface, avec un second compte à relier en SSO (DiscourseConnect). Créer un message privé lié à une annonce, savoir qui a contacté qui (pour le matchmaking : « pas de conversation déjà ouverte ») ou gérer la double acceptation demanderait des appels d'API et des webhooks dans les deux sens.
- **Ce dont on a besoin est réduit** : des conversations à deux, liées à une paire d'annonces, avec trois modèles et une poignée d'écrans. Le code spécifique tient surtout à la réception des e-mails, qui serait nécessaire de toute façon.

Les autres solutions toutes faites (Matrix/Element, Zulip, Rocket.Chat) présentent le même défaut : une pile entière pour un besoin minuscule.

Discourse redevient pertinent **si** l'évolution 2027-2028 du cahier (une communauté roller plus ouverte : sorties, voyages, discussions publiques) se concrétise. Il viendrait alors **à côté** de Meet and Roll, avec Meet and Roll comme fournisseur d'identité (DiscourseConnect), sans remplacer la messagerie de mise en relation.

---

## 8. Architecture technique

### 8.1 Backend : même pile qu'enduroller (`feature/course-edition-v2`)

- Python 3.12, **Django 5.2 LTS**, PostgreSQL, Redis, **Channels 4** avec un worker `mail` (même mécanisme `send_mail` → canal `mail` → `MailConsumer`, enrichi des en-têtes `Reply-To`, `References` et `List-Unsubscribe`), `django-countries`, `django-resized`, `django-turnstile`.
- Docker Compose (`django`, `worker`, `mail-in`, `db`, `redis`). Les secrets vont dans `.env`, **pas** en dur dans `docker-compose.yml` comme c'est le cas aujourd'hui dans enduroller.
- Tâches planifiées : commandes `manage.py` lancées par cron (ou une boucle dans le script de démarrage, comme le worker d'enduroller). Pas de Celery.
- Tests : base PostgreSQL réelle dans Docker, factory_boy, `scripts/test.sh`, comme dans enduroller.
- **API** : `django-ninja` (schémas typés, OpenAPI généré automatiquement, d'où un client TypeScript généré par `openapi-typescript`). DRF fonctionnerait aussi ; ninja est plus léger pour une API de cette taille. L'admin Django ne sert qu'à l'admin du site (activation, modération).
- **Confidentialité appliquée dans l'API** : des schémas de sortie distincts (`EquipierPublic`, `EquipierConversation`, `EquipierProprietaire`) garantissent qu'un champ masqué (§9.2) ne quitte jamais le serveur. Masquer seulement dans l'interface ne suffit pas, puisque l'API est lisible par n'importe qui. Les tests vérifient l'absence de ces champs dans les réponses publiques.

### 8.1 bis Hébergement : même serveur qu'enduroller, mais séparable (Q8)

Au départ, Meet and Roll tourne sur le serveur d'enduroller. Il doit pouvoir être déplacé sur un autre serveur sans changer de code. Concrètement :

- **dépôt, image Docker et `docker-compose.yml` propres**, sans service partagé avec enduroller ;
- **base PostgreSQL et Redis dédiés**, sur des conteneurs ou des instances séparés. Aucune requête SQL d'un projet vers l'autre, même sur le même serveur ;
- **pas de système de fichiers partagé** : médias, logs et sauvegardes propres à Meet and Roll ;
- **tout est configurable par l'environnement** : domaine, URL d'enduroller, secret partagé, paramètres SMTP et IMAP. La boîte de réception des réponses est dédiée à Meet and Roll, même si elle est hébergée sur le même serveur mail ;
- **seul canal entre les deux projets : HTTP** (API et liens signés, §10), via les URL publiques ;
- reverse proxy et certificats configurés par domaine. Déménager revient à déplacer le compose, restaurer la base et les médias, puis changer le DNS.

**Domaine** : `meet.enduroller.fr` pour l'instant, **paramétrable** par l'environnement (`SITE_DOMAIN`), pour passer au vrai nom de domaine sans changer de code. Le domaine de réception des réponses en découle par défaut (`reply.meet.enduroller.fr`) et reste surchargeable.

**Aucun cookie partagé avec enduroller**, malgré le domaine parent commun :
- tous les cookies sont *host-only*, jamais d'attribut `Domain` (`SESSION_COOKIE_DOMAIN = CSRF_COOKIE_DOMAIN = None`) ;
- leurs noms diffèrent de ceux d'enduroller : `__Host-mnr_session` et `__Host-mnr_csrf` en production, `mnr_session` et `mnr_csrf` en développement HTTP (le préfixe `__Host-` exige HTTPS). Si enduroller posait un jour un cookie avec `Domain=.enduroller.fr`, il serait envoyé aussi à `meet.enduroller.fr` ; des noms distincts évitent toute collision ;
- un test vérifie qu'aucun cookie n'a d'attribut `Domain`.

### 8.2 Frontend : Vue 3

- **Vue 3 + Vite + TypeScript**, Vue Router, Pinia, **vue-i18n**, bibliothèque de composants **PrimeVue** (sélections multiples, calendrier et formulaires prêts à l'emploi : l'essentiel de l'interface, ce sont des formulaires et des listes filtrées).
- **SPA servie par Django** (même domaine) : authentification par cookie de session et CSRF, sans JWT ni CORS. L'intégration Vite passe par `django-vite`.
- **Partage et référencement** : les pages de course seront partagées sur Facebook et dans les groupes roller, dont les robots n'exécutent pas le JavaScript. Django injecte donc les balises `title`/`description`/Open Graph dans le gabarit HTML selon la route (accueil, course, fiche équipe). C'est simple, et ça évite Nuxt/SSR et un serveur Node en production.
- Tests : Vitest pour les composants, **Playwright** pour les parcours de bout en bout (enduroller utilise déjà pytest-playwright, qu'on peut reprendre).

### 8.3 Authentification

**django-allauth en mode headless**, fait pour les SPA. Ce choix diffère d'enduroller, qui utilise `django-user-accounts`, côté templates.

- **Connexion uniquement par code envoyé par e-mail** (« login by code »), **sans mot de passe**, ni à l'inscription ni ensuite : les membres se connectent quelques fois par an et oublieraient leur mot de passe. Les fonctions de changement et de réinitialisation du mot de passe sont désactivées.
- **L'adresse e-mail d'un compte ne se change pas** (Q32) : sans mot de passe, changer l'adresse revient à prendre le compte. Les points d'entrée d'allauth qui gèrent les adresses sont désactivés.
- Vérification obligatoire de l'e-mail avant toute publication : c'est la « double validation des e-mails » demandée dans le cahier.
- Case obligatoire « Je certifie avoir 18 ans ou plus » à l'inscription (§9.2).
- **Créer un compte et se connecter sur une même page** (Q30) : la plupart des visiteurs arrêtés par un bouton (« Publier mon annonce »…) n'ont pas de compte. La page montre les deux blocs côte à côte (empilés sur mobile), la création de compte en premier, sauf si l'on vient du lien « Se connecter » de l'en-tête. Après la saisie du code, on revient **directement à la page demandée**. C'est aussi le cas quand on se trompe de bloc : l'e-mail « cette adresse a déjà un compte » mène à la connexion, et celui « aucun compte pour cette adresse » à l'inscription, chacun avec la page demandée. Ces e-mails gardent la même réponse d'API qu'un cas normal, pour ne pas révéler quelles adresses ont un compte.
- Turnstile sur l'inscription, la création d'annonce et le premier message d'une conversation.
- **Pas de connexion par un compte externe** (Google, Facebook) : décision du 19/12/2026. allauth le permettrait plus tard sans refonte.

### 8.4 Internationalisation

Interface en FR et EN dès le MVP, avec DE et IT ensuite (Q7, validé). Les contenus saisis par les membres ne sont pas traduits : le filtre de langues sert justement à mettre en relation des gens qui se comprennent.

---

## 9. Modération, sécurité, RGPD

### 9.1 Anti-abus (à livrer **avant** l'ouverture publique)

- E-mail vérifié avant l'envoi de tout message (le premier message attend la vérification, §3.3) et Turnstile (§8.3).
- Limites : 3 annonces par jour et par compte, 10 nouvelles conversations par jour, 3 seulement pour un compte de moins de 48 h.
- Bouton « Signaler » sur les annonces, profils et messages, avec une file de traitement dans l'admin.
- **Suspension automatique** d'une annonce à partir de **3 signalements distincts** (valeur réglable). Elle est ensuite **revue par l'admin ou par le propriétaire de la course**, qui la lève ou la maintient.
- **Suspension manuelle possible à tout moment** par l'admin ou par le propriétaire de la course : dès le premier signalement, ou sans signalement (Q10). Chaque action est tracée, l'admin et l'auteur en sont notifiés, et le propriétaire n'a accès ni aux messages ni aux adresses e-mail.
- Le bannissement d'un compte reste réservé à l'admin. Les adresses bannies sont conservées sous forme d'empreinte (HMAC-SHA256 de l'adresse normalisée, avec une clé secrète) et vérifiées à l'inscription : un membre banni qui supprime son compte ne peut pas se réinscrire avec la même adresse.
- Blocage entre membres : plus de messages, plus de suggestions mutuelles.

### 9.2 Visibilité publique

- **Tout est consultable librement, sans compte** (Q4) : page d'accueil, courses, listes et fiches.
- **Fiches d'équipe** : entièrement publiques, sauf le responsable et son e-mail.
- **Fiches d'équipier** : pseudo, **tous les champs sportifs, sexe compris** (langues, pratiques, niveau, patins, club, expérience, courses passées, présentation), photo, catégories possibles et annonce pour la course (catégories visées, objectif, participations à la course, meilleur temps, message). **Seuls l'âge (et la date de naissance) et l'e-mail sont masqués.** Le nom réel n'est pas collecté (sauf au transfert vers enduroller, §10.4, jamais affiché). Balise `noindex`.
- **Filtres de la liste des équipiers** : catégorie, sexe, langue, niveau, pratique, patins, objectif, expérience d'endurance, participations à la course. **Pas de filtre sur l'âge** : il permettrait de le retrouver par recoupement.
- **Dans une conversation**, l'autre partie voit la même chose que le public, plus l'annonce privée de l'équipier s'il en a une et ce que chacun écrit. L'âge n'est jamais montré : les catégories possibles suffisent à un capitaine pour savoir si le candidat peut entrer dans son équipe.
- Le propriétaire d'une course ne voit pas plus que le public, à part des statistiques agrégées sur sa course (Q10).
- **Service réservé aux majeurs** (décidé), avec deux contrôles : la case « 18 ans ou plus » à l'inscription et la date de naissance du profil d'équipier (refusée si elle donne moins de 18 ans). Les CGU l'indiquent, et un compte signalé comme mineur est fermé. Il n'y a aucune gestion de profils de mineurs, ni par un parent.
- Conséquence sur les catégories : une catégorie dont l'âge maximum est inférieur à 18 ans (les « Jeunes 13-18 ans » du cahier) n'aura pas d'équipiers éligibles. L'éditeur de catégories le signale (« aucun membre ne peut être éligible ») et le propriétaire peut simplement ne pas la créer sur Meet and Roll.

### 9.3 RGPD

- Politique de confidentialité propre au service (le cahier le demandait). **Responsable du traitement : l'organisateur des 24h du Mans.** Si l'hébergement et le serveur mail sont fournis par un tiers (par exemple le développeur d'enduroller), ce tiers est sous-traitant au sens du RGPD (art. 28) : la relation est à formaliser par écrit.
- Droits : export JSON et suppression du compte en libre-service. Lors d'une suppression, les messages déjà envoyés restent affichés chez l'autre partie sous la mention « membre supprimé ». La suppression est **refusée tant que le membre possède une course non terminée** : il doit d'abord demander à l'admin de la réaffecter. Ses courses terminées restent en base sans propriétaire.
- Durées de conservation proposées : annonces et conversations supprimées **12 mois** après la date de la course ; comptes inactifs depuis **3 ans** supprimés, après un e-mail d'avertissement. Ces durées sont à valider par le porteur.
- Les e-mails de suggestions font partie du service demandé, mais ils restent désactivables à tout moment, en un clic.
- L'admin ne lit le contenu d'une conversation qu'en cas de signalement. La politique de confidentialité doit le préciser.

---

## 10. Intégration avec enduroller (optionnelle, dernière phase)

**Principe** (Q9, validé) : chaque site garde ses propres comptes. On ne met pas en place de SSO, mais :

- un **secret partagé** pour signer des liens (HMAC, avec date d'expiration) ;
- une **petite API serveur à serveur** authentifiée par clé.

Meet and Roll doit rester **entièrement utilisable sans enduroller** : les 24h du Mans, la course d'origine, n'utilisent pas enduroller. Les deux sites peuvent aussi être sur des serveurs différents (§8.1 bis) : ils ne se parlent que par leurs URL publiques.

### 10.1 Créer la course Meet and Roll depuis enduroller

Dans l'admin d'une édition enduroller, un bouton « Ouvrir une bourse Meet and Roll » envoie un appel API qui crée ou met à jour la course correspondante côté Meet and Roll, avec ses catégories. Une édition enduroller devient une course Meet and Roll, et la date de course et la date de fermeture des inscriptions sont reprises (correspondance de `min/max_equipiers`, `min_age` et `sexe` ; `validation` en JS n'est **pas** transférée, voir §4.3).

- L'organisateur reçoit sur Meet and Roll une invitation à prendre possession de la course (création de compte avec l'e-mail prérempli ; il devient propriétaire de la course).
- La course est **activée d'office si la course correspondante est déjà activée dans enduroller** (validée par l'admin d'enduroller). Sinon, elle suit l'activation normale par l'admin de Meet and Roll.

### 10.2 Proposer une annonce après l'inscription

Sur la page de confirmation et dans l'e-mail d'inscription enduroller : « Il vous manque des équipiers ? Créez le profil de votre équipe sur Meet and Roll ». Le lien signé transmet la course, le nom de l'équipe, la catégorie, le nombre de places et la composition H/F. Le formulaire Meet and Roll (profil d'équipe et annonce, case « publier » cochée par défaut) est alors **prérempli**, et l'e-mail du compte aussi.

### 10.3 Liens pour ceux qui cherchent une équipe

Sur la page d'une édition enduroller qui a une course Meet and Roll associée : « Pas encore d'équipe ? Trouvez-en une sur Meet and Roll ». Ce n'est qu'un lien, il suffit qu'enduroller connaisse l'URL.

### 10.4 Ajouter l'équipier trouvé sur enduroller

1. Quand une conversation est conclue par double acceptation, Meet and Roll propose à l'équipier : « Transmettre mes informations à l'équipe pour l'inscription ». Il complète alors son **nom** et son **prénom**, qui ne sont pas dans son profil, puis donne son consentement explicite.
2. Le capitaine reçoit un lien signé qui ouvre la page de modification de son équipe sur enduroller, avec un nouvel équipier prérempli (nom, prénom, sexe, date de naissance). Il valide, puis complète le justificatif comme d'habitude.
3. Facultatif : un webhook enduroller → Meet and Roll met à jour les places restantes quand l'équipe ajoute des équipiers.

**À vérifier côté enduroller avant de s'engager** : aujourd'hui, `Equipe.nombre` est fixé à l'inscription et le prix en dépend. Une équipe peut-elle s'inscrire sans connaître tous ses équipiers, puis en ajouter (et payer la différence) ? Si non, le scénario 10.4 suppose d'abord une évolution d'enduroller : équipiers « à compléter » ou modification du nombre d'équipiers avec régularisation du paiement.

---

## 11. Questions

### 11.1 Tranchées (19/12/2026)

| # | Question | Décision | Conséquences dans la spec |
|---|---|---|---|
| Q1 | Qui porte le projet ? | **L'organisateur des 24h du Mans** | Responsable du traitement RGPD (§9.3) ; il est aussi l'« admin du site » qui active les courses des autres organisateurs (voir Q13) |
| Q2 | Course cible et échéance | **24h du Mans**, MVP en ligne **avant l'ouverture de ses inscriptions** | Le périmètre du MVP (lots 0 à 4) se cale sur cette date, à reporter ici dès qu'elle est connue |
| Q3 | Mineurs | **Aucune gestion : service réservé aux majeurs** | Contrôles §8.3 et §9.2 ; catégories « Jeunes » sans équipiers éligibles |
| Q6 | Infrastructure mail | **Serveur existant, qui gère le sous-adressage** | Réception en IMAP, sans prestataire (§7.3, lot 3.4) |
| Q4 | Fiches d'équipiers publiques ? | **Consultables librement, sans e-mail ni âge** | §4.4, §9.2 ; schémas d'API distincts (§8.1) ; pas de filtre sur l'âge |
| Q5 | Faut-il une annonce pour contacter ? | **Non, un profil suffit.** Création du profil et candidature **dans un seul formulaire** (pour un membre connecté depuis Q33), avec la possibilité de publier aussi l'annonce. Une fois créé, le profil permet de contacter d'autres équipes et/ou de publier son annonce | §3.3, §3.4 ; annonces publiques ou privées (§4.6) ; conversation entre profils (§4.7) ; lot 2.9 |
| Q7 | Langues de l'interface | **FR et EN au MVP, puis DE et IT** | §8.4 |
| Q8 | Hébergement | **Même serveur qu'enduroller, mais séparable** | §8.1 bis |
| Q9 | Comptes communs avec enduroller ? | **Non** : liens signés et API | §10 |
| Q10 | Pouvoirs des organisateurs | **Suspension d'annonce sur leur course, tracée et notifiée** ; pas d'accès aux messages ni aux e-mails | §9.1, §9.2 |
| Q11 | Photos | **Une seule, facultative** | §4.4, §4.5 |
| Q12 | Intégration Wix | **Hors périmètre pour l'instant** | §1 ; ancien lot 8.2 retiré |
| Q13 | Neutralité envers les autres courses | **Identité Meet and Roll neutre**, mention « proposé par les 24h Rollers » en pied de page, ordre chronologique sur l'accueil, règles d'activation des courses dans les CGU | Lots 0.4 et 4.4 |
| Q15 | Accréditations comme dans enduroller ? | **Non : un propriétaire unique par course.** Aucune autorisation pour publier une annonce | §2 ; lots 1.1 et 1.4 |
| Q16 | Deux niveaux course / édition ? | **Non : une course par événement daté**, recréée chaque année (duplication, modèles). Course invisible après sa date ; deux dates obligatoires : course et fermeture des inscriptions | §3.1, §4.1, §4.2 |
| Q17 | Critère géographique dans le matchmaking ? | **Non.** Pays, code postal et ville ne sont plus demandés aux équipiers | §4.4, §6.2 |
| Q18 | Connexion Google ou Facebook ? | **Non, pour l'instant** | §8.3 ; ancienne tâche 8.3 retirée |
| Q14 | Champs visibles sur la fiche d'un équipier | **Tous les champs sportifs, sexe et photo compris.** Seuls l'âge et l'e-mail sont masqués | §4.4, §9.2 |
| Q19 | Où mettre l'expérience et les performances propres à une course ? | **Dans l'annonce** (`participations_course`, `meilleur_temps`), pas dans le profil | §4.4, §4.6 |
| Q20 | Date de fermeture : jour inclus ? | **Comme enduroller** : fermé à partir du jour de fermeture ; course visible le jour de la course | §4.1 |
| Q21 | Qui déclare qu'une place est pourvue ? | **Double acceptation** dans la conversation (« Accepter » et « Refuser ») : places, annonce d'équipe et annonce d'équipier mises à jour automatiquement quand les deux acceptent | §3.5, §4.7 ; lots 3.1 et 3.2 |
| Q22 | Mot de passe ? | **Aucun** : connexion uniquement par code e-mail | §8.3 |
| Q23 | Suppression du compte d'un propriétaire de course | **Refusée tant qu'il possède une course non terminée** ; ses courses terminées restent sans propriétaire | §9.3 ; lots 1.1 et 4.5 |
| Q24 | Activation d'une course créée depuis enduroller | **D'office si elle est déjà activée dans enduroller** | §10.1 ; lot 7.2 |
| Q25 | Nom de domaine | **`meet.enduroller.fr` pour l'instant, paramétrable** ; aucun cookie partagé avec enduroller | §8.1 bis ; lots 0.1, 0.2, 3.6 |
| Q26 | Suspension | **Automatique à 3 signalements**, revue par l'admin ou le propriétaire de la course ; **manuelle à tout moment**, avec ou sans signalement | §9.1 ; lots 4.2 et 4.3 |
| Q27 | Réinscription d'un banni | **Impossible avec la même adresse** (empreintes des adresses bannies) | §9.1 ; lot 4.3 |
| Q28 | Catégories de test | **Catégories réelles d'enduroller** en attendant celles des 24h du Mans | Lot 1.1 |
| Q29 | Statistiques globales de l'admin | **Ajoutées au lot 8** | Lot 8.5 |
| Q30 | Connexion d'un visiteur sans compte | **Une seule page pour créer un compte ou se connecter**, puis retour direct à la page demandée (publication d'annonce…) | §8.3 ; lot 0.2 |
| Q31 | Couleurs et sélecteur de langue | **Couleurs d'enduroller** pour la page (Bootstrap 3 : liens #337ab7, barre de navigation sombre), sans reprendre la charte des 24h Rollers. Composants PrimeVue : thème **Aura sans personnalisation** pour l'instant, sans mode sombre. Langues en **drapeaux** : le sélecteur d'interface montre les drapeaux des autres langues, les annonces ceux des langues parlées (Royaume-Uni pour l'anglais) | Lots 0.4, 2.5 et 8.2 ; précise Q13 |
| Q32 | Changement d'adresse e-mail | **Impossible** : sans mot de passe, il reviendrait à prendre le compte (revue de code du 22/12/2026) | §8.3 ; lots 0.2 et 4.3 |
| Q33 | Candidature d'un visiteur sans compte | **Création du compte d'abord** : « Candidater » et « Contacter » mènent un visiteur sans compte à la page commune de création de compte et de connexion (Q30), puis au formulaire de contact. Remplace le parcours en une étape avec compte créé dans le formulaire, qui permettait d'usurper une adresse, de révéler si elle était inscrite et de bloquer un membre (revue de code du 22/12/2026) | §3.3, §4.7 ; lots 2.9, 3.1, 4.1, 4.6 ; précise Q5 |


---

## 12. Découpage des tâches

Tailles relatives : **S** ≈ quelques heures, **M** ≈ 1 à 3 jours, **L** ≈ une semaine ou plus. Ce sont des ordres de grandeur pour arbitrer, pas un chiffrage.

### Lot 0 : Socle (MVP)

| # | Tâche | Taille |
|---|---|---|
| 0.1 | Dépôt, Docker Compose (django, worker, db, redis), settings sur le modèle d'enduroller avec les secrets dans `.env`, `scripts/test.sh` | M |
| 0.2 | django-allauth headless : inscription, vérification de l'e-mail, connexion par code, mot de passe | M |
| 0.3 | django-ninja : structure de l'API, génération OpenAPI, client TypeScript généré | S |
| 0.4 | Projet Vue 3 + Vite + TS + Router + Pinia + vue-i18n (FR/EN) + PrimeVue, servi par Django via `django-vite`, gabarit avec balises meta par route, identité Meet and Roll neutre aux couleurs d'enduroller (Q13, Q31) | M |
| 0.5 | Envoi de mails asynchrone (canal `mail`, `MailConsumer`, `MailLog`), gabarits HTML et texte | S |
| 0.6 | Intégration continue (tests backend, Vitest, lint) et déploiement | M |

### Lot 1 : Courses et catégories (MVP)

| # | Tâche | Taille |
|---|---|---|
| 1.1 | Modèles `Course` (propriétaire, date de course, date de fermeture des inscriptions) et `Categorie` + migrations + factories | M |
| 1.2 | Admin Django (superuser) : activation de la course, e-mails « nouvelle course » et « course activée » | S |
| 1.3 | Écrans propriétaire : créer une course (vierge ou par duplication), la modifier, éditeur de catégories (groupées par épreuve), publication | L |
| 1.4 | Activation d'office d'une course dupliquée d'une course activée du même propriétaire ; réaffectation du propriétaire dans l'admin | S |
| 1.5 | Page d'accueil (cartes de course triées par date, compteurs, deux boutons), page de course, comportement selon la période (§4.1) | M |

### Lot 2 : Profils et annonces (MVP)

| # | Tâche | Taille |
|---|---|---|
| 2.1 | Modèles `ProfilEquipier`, `ProfilEquipe`, `AnnonceEquipier`, `AnnonceEquipe` (dont la visibilité publique ou privée) + cycle de vie des statuts | M |
| 2.2 | Fonction d'éligibilité individuelle (§5.1) avec ses tests unitaires | S |
| 2.3 | Formulaires profil d'équipier et profil d'équipe (dont l'upload d'une photo ou d'un logo unique, facultatif) | M |
| 2.3 bis | Schémas d'API par niveau de visibilité (public, conversation, propriétaire) et tests de non-fuite des champs masqués (§8.1, §9.2) | S |
| 2.4 | Formulaire d'annonce seul (catégories éligibles, raisons d'inéligibilité affichées, participations à la course, meilleur temps, préremplissage depuis la course d'origine, case « publier »), e-mail de confirmation | M |
| 2.5 | Listes d'annonces publiques par course, filtres (§9.2, tous sauf l'âge), recherche plein texte (PostgreSQL) | L |
| 2.6 | Fiches détaillées (équipier : tout sauf l'âge et l'e-mail ; équipe : complète) et balises meta | M |
| 2.7 | « Mon espace » : mes profils, mes annonces (publier ou rendre privée, modifier, désactiver, réactiver, « trouvé », supprimer) | M |
| 2.8 | Tâches planifiées : rappels « toujours d'actualité ? », désactivation automatique, expiration, purge des comptes non vérifiés après 7 jours | M |
| 2.9 | **Candidature** (§3.3, §3.4) : formulaire unique qui s'adapte à l'état du membre (profil, annonce, message, case « publier ») ; un visiteur sans compte passe d'abord par la page commune de création de compte et de connexion (Q33). Dépend de 3.1 | L |

### Lot 3 : Messagerie (MVP)

| # | Tâche | Taille |
|---|---|---|
| 3.1 | Modèles `Conversation` (entre profils, par course, avec statut et double acceptation), `ParticipantConversation`, `Message`, `Blocage` + règle « profil requis pour contacter » | M |
| 3.2 | Interface : liste des conversations, fil, envoi, état lu ou non lu, archivage, boutons « Accepter » et « Refuser » | L |
| 3.3 | Notifications sortantes : `Reply-To` à jeton, ligne de coupure, `References`, regroupement sur 10 minutes | M |
| 3.4 | Réception : DNS du sous-domaine `reply.` (MX), boîte de sous-adressage, commande `releve_mails` en IMAP (IDLE ou relève à la minute, dossiers `traites/` et `rejetes/`), vérification de l'expéditeur, anti-boucle, nettoyage des citations, déduplication | L |
| 3.5 | Bounces en VERP dans la même relève : marquage dans `MailLog`, suspension des envois vers les adresses en échec | S |
| 3.6 | Délivrabilité : SPF, DKIM, DMARC, reverse DNS ; test sur Gmail, Outlook et Orange | S |

### Lot 4 : Modération, anti-abus, RGPD (MVP, avant l'ouverture publique)

| # | Tâche | Taille |
|---|---|---|
| 4.1 | Turnstile et limites de débit (§9.1) | S |
| 4.2 | Signalements : bouton, modèle, file de traitement dans l'admin, suspension automatique au-delà d'un seuil | M |
| 4.3 | Suspension manuelle et revue des suspensions automatiques (admin ou propriétaire de la course), bannissement par l'admin avec liste d'adresses bannies | S |
| 4.4 | Pages légales au nom de l'organisateur des 24h du Mans : confidentialité, CGU (dont « réservé aux majeurs »), mentions légales | S |
| 4.5 | Export JSON et suppression du compte, purge planifiée selon les durées de conservation | M |
| 4.6 | Parcours Playwright de bout en bout : création de course → activation → annonce publiée côté équipe → candidature d'un visiteur sans compte (création du compte, puis formulaire) → conversation → réponse par e-mail simulée | M |

**→ Mise en ligne du MVP.**

### Lot 5 : Matchmaking

| # | Tâche | Taille |
|---|---|---|
| 5.1 | Moteur : filtres éliminatoires et score (§6), fonction pure avec un jeu de tests complet | M |
| 5.2 | Compatibilité de composition (§5.2) et champs de composition dans l'annonce d'équipe | M |
| 5.3 | Modèle `Suggestion`, commande `calcule_suggestions`, recalcul ciblé à la modification d'une annonce | M |
| 5.4 | Onglet « Suggestions » (explication du score, « Contacter », « Pas intéressé ») | M |
| 5.5 | Digests : préférences de fréquence, commande `envoie_digests`, `List-Unsubscribe` en un clic | M |

### Lot 6 : Équipes en formation

| # | Tâche | Taille |
|---|---|---|
| 6.1 | Compteurs de groupes compatibles sur la page de la course et dans les digests | S |
| 6.2 | « Je lance une équipe en formation » : conversion d'une annonce d'équipier en annonce d'équipe | M |
| 6.3 | Suggestion ciblée aux équipiers d'un groupe compatible | S |

### Lot 7 : Intégration enduroller (concerne les deux dépôts)

| # | Tâche | Taille |
|---|---|---|
| 7.0 | **Préalable** : vérifier ou faire évoluer l'ajout d'équipiers après inscription dans enduroller (§10.4) | M à L |
| 7.1 | Secret partagé, signature et vérification de liens (bibliothèque commune, ou code dupliqué et testé des deux côtés) ; API serveur à serveur avec clé | M |
| 7.2 | Enduroller → Meet and Roll : création ou mise à jour de la course et des catégories, invitation du futur propriétaire | M |
| 7.3 | Lien signé de préremplissage après l'inscription enduroller (page de confirmation et e-mail) | S |
| 7.4 | Liens « Pas d'équipe ? » sur les pages d'édition enduroller | S |
| 7.5 | Transfert de l'équipier : consentement côté Meet and Roll, préremplissage de la modification d'équipe côté enduroller | M |
| 7.6 | (Facultatif) Webhook de mise à jour des places | S |

### Lot 8 : Extensions

| # | Tâche | Taille |
|---|---|---|
| 8.1 | Tableau de bord du propriétaire de course : nombre d'annonces par catégorie, conversations, conversations conclues | M |
| 8.2 | Traductions DE et IT | S (hors traduction) |
| 8.3 | Modèles de course proposés par l'admin ; alias d'URL stable qui redirige vers la course la plus récente d'une même lignée (`dupliquee_de`) | M |
| 8.4 | À la création d'une course dupliquée, prévenir les membres qui avaient une annonce sur la précédente | S |
| 8.5 | Statistiques globales de l'admin du site (toutes courses) | S |

### Chemin critique proposé

```
Lot 0 ─► Lot 1 ─► Lot 2 ─► Lot 3 ─► Lot 4 ══► MVP en ligne
                     └──────────────► Lot 5 ─► Lot 6
Lot 7.0 (enduroller) peut démarrer en parallèle ; 7.1-7.6 après le MVP.
```

Les lots 3.4 (réception des e-mails) et 1.3 (éditeur de catégories) sont les plus risqués. Je conseille de prototyper 3.4 dès le lot 0 (DNS du sous-domaine, boîte de sous-adressage, relève IMAP d'un premier message) pour ne pas découvrir une impasse d'infrastructure en fin de MVP.

Pour les tests et la démo, on reprend des catégories réelles d'enduroller (Q28, fiche 1.1). La prochaine édition des 24h du Mans, avec ses épreuves 24h, 12h et 6h, sera créée dès que l'organisateur aura fourni ses catégories.
