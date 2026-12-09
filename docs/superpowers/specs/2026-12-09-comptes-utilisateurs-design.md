# Comptes utilisateurs — conception

Projet : Emission_Trajet (service `C:\Users\maxim\Downloads\Emission_Trajet`, branche `programmes`, tête `afe004b`,
déployé ; application Flutter `C:\Users\maxim\Downloads\Emission_Trajet_APK`, branche `programmes`). Rédigé le
2026-12-09 d'après les décisions du Directeur. Aucun mot de passe ne figure dans ce document ni dans ses exemples.

## Intention

Ouvrir la radio à d'autres personnes du cercle familial, à commencer par JellyMarg, sans rien retirer au Directeur :
chacun se connecte avec un identifiant et un mot de passe et retrouve **sa** radio (son Spotify, ses goûts, ses
programmes, sa charte, ses voix, son historique). Deux personnes peuvent aussi écouter **une playlist commune**.

Pourquoi : aujourd'hui le service ne connaît qu'un porteur de jeton (`SERVICE_JETON`, `serveur/http.py`,
`_autorise`) et un seul jeu de données ; `serveur/utilisateur.py` prévoit déjà `<données>/utilisateurs/<id>/` mais
seul l'id `defaut` existe, et la plupart des fichiers (goûts, programmes, planificateur, manifestes, lots,
historique musical) sont encore à la racine des données.

## Objectifs

1. Comptes identifiant + mot de passe ; un seul administrateur, le Directeur (identifiant `maximus95380`), seul à
   créer, désactiver ou supprimer des comptes. Deuxième compte prévu : JellyMarg.
2. Pour chaque compte, la **même expérience qu'aujourd'hui** : Spotify lié, goûts, préférences, programmes
   (émissions et playlists), charte, voix, historique, vue « Générations ».
3. Un seul serveur, un seul abonnement Claude, données séparées par compte ; les générations de deux comptes peuvent
   avancer **en parallèle** (textes en parallèle, voix à tour de rôle).
4. Un **planificateur central** qui connaît tous les comptes.
5. Une **playlist partagée** entre deux comptes, générée une fois, visible dans le Programmes de chacun.
6. Un **assistant de premier paramétrage** pour tout nouveau compte (voir « Application »).

## Non-objectifs

- Pas d'inscription libre, pas de récupération de mot de passe par courriel : le Directeur réinitialise.
- Pas de second serveur ni de second abonnement Claude ; pas d'un planificateur par compte.
- Pas de lecture des goûts Spotify par le service : l'application continue d'envoyer un profil agrégé (`PUT /gouts`).
- Pas de refonte de la fabrication (écriture, voix, habillage, illustrations) : seules les entrées changent de place.

## Anti-objectifs (échec même si « ça marche »)

- Un compte qui voit, écoute ou modifie une donnée d'un autre (hors playlist partagée dont il est membre).
- Le moindre changement du contenu généré pour le Directeur à l'étape 1.
- Un mot de passe, un jeton ou une empreinte dans le dépôt, un journal, un message d'erreur ou une URL.
- Une génération d'un compte qui en bloque une autre sans le dire, ou une échéance manquée sans alerte.
- FM_Stats ralenti : il reste prioritaire.

## Contraintes

- Tests **uniquement au serveur** (règle permanente) ; une étape n'est « terminée » qu'après sa recette de bout en
  bout avec les vraies données, sinon « non fait ».
- Aucune clé, IP, secret ni mot de passe dans le dépôt ; secrets dans l'environnement du service ou le dossier de
  données, jamais journalisés.
- L'IA ne reçoit jamais la liste des artistes likés d'un utilisateur, sauf l'exception déjà actée pour les poids de
  genres (`serveur/genres_poids.py`, `serveur/genres_gouts.py` : noms d'artistes et poids seulement), étendue **compte
  par compte** (jamais les artistes de deux comptes dans un même appel, sauf la fusion pondérée de la playlist
  partagée, qui ne transmet rien de plus que deux générations séparées).
- Isolation entre comptes **testée** (chaque route, chaque fichier).
- Messages en français, sans code brut ; heures de Paris (`serveur.cout.heure_paris`).
- Limites des conteneurs inchangées ; cœurs de génération d'images intouchés ; parallélisme des voix
  (`VOIX_ESSAI_PARALLELES`, `serveur/voix_voisin.py`, places partagées avec voix-essai) changé seulement après mesure.

## Approches considérées

**Planification.** (a) Un planificateur par compte (une instance de `serveur/planificateur.py` par racine de
données) : simple à brancher, mais deux instances se disputent l'abonnement et les voix sans arbitre, l'équité et les
échéances ne sont tenues par personne. (b) **Un planificateur central** (retenu, décision 4) : une file de travaux par
compte, un petit nombre de travailleurs, un guichet pour l'abonnement et un pour les voix ; il voit toutes les
échéances et peut dire laquelle est menacée.

**Authentification.** (a) Garder un jeton unique par compte posé à la main : pas de mot de passe, mais jeton à
distribuer et impossible à changer simplement. (b) Mot de passe envoyé à chaque requête (Basic) : le mot de passe vit
sur le téléphone et chaque requête coûte un hachage lent. (c) Jeton signé (JWT) : sans liste, pas de révocation, et
une clé de signature de plus à garder. (d) **Jeton de session opaque** (retenu) : `POST /connexion` vérifie le mot de
passe une fois et rend un jeton aléatoire ; le service n'en garde que l'empreinte ; révocable à tout moment.

**Playlist partagée.** (a) Copie dans chaque compte : deux générations, deux coûts, contenus différents. (b) Stockée
chez le créateur : l'autre dépend d'un compte qui n'est pas le sien (suppression, droits). (c) **Espace
`<données>/partages/<id>/`** (retenu) référencé par chaque compte membre : une génération, un stockage, droits
explicites.

## Modèle de données

**Racine par compte.** Les modules prennent déjà tous un argument `donnees` (`Planificateur`, `Preparation`,
`GenerateurLots`, `RegistreProgrammes`, `HistoriqueMusique`, `ServiceGenres`, `ServicePoids`, `profils_voix`…). Chaque
compte reçoit donc sa **racine** :
- Directeur : la racine actuelle `<données>`, **telle quelle** (identifiant interne `defaut`, déjà utilisé par
  `serveur/utilisateur.py`). Aucun fichier renommé, déplacé ni réécrit.
- Autre compte : `<données>/comptes/<id>/`, même disposition que la racine actuelle (y compris
  `utilisateurs/defaut/` pour réglages et charte), de sorte que le code des modules ne change pas.

**Fichiers communs** (à la vraie racine, quel que soit le compte) : `cout.jsonl`, `abonnement.json`,
`quota_abonnement.json`, `ecriture.lock` (devient le guichet de l'abonnement), `cache/` (configuration de `claude`,
éphéméride, habillage), mesures de la machine (`production.json`, `debit.json`), catalogue de voix. Le constructeur
dresse la liste exhaustive fichier par fichier ; tout fichier non classé est **par compte** par défaut.
Les réglages qui portent sur l'abonnement et le coût (`arret_abonnement_pct`, `seuils_abonnement_pct`,
`plafond_mensuel_usd`, `budget_abonnement_usd`, `serveur/reglages.py`) deviennent des **réglages globaux** de
l'administrateur ; pour le Directeur, leurs valeurs actuelles sont reprises à l'identique.

**Registre des comptes** `<données>/comptes/registre.json` (écriture atomique, comme `utilisateur.ecrire_json`) :
id interne (court, jamais réutilisé), identifiant de connexion, nom affiché, rôle (`admin` | `utilisateur`), état
(`actif` | `desactive`), racine, empreinte du mot de passe (algorithme, sel, paramètres, empreinte), date du dernier
changement, `doit_changer`. Hachage **scrypt** (`hashlib.scrypt`), repli pbkdf2-HMAC-SHA256 à grand nombre
d'itérations ; paramètres stockés avec l'empreinte pour pouvoir les durcir plus tard.

**Sessions** `<données>/comptes/sessions.json` : empreinte SHA-256 du jeton (jamais le jeton), compte, appareil
(libellé saisi), création, dernier usage, expiration.

**Espace partagé** `<données>/partages/<id>/` : définition (membres, poids, programme), lots et séries de la playlist,
son historique ; chaque compte membre y fait référence par une entrée de son registre de programmes.

## Authentification et autorisations

- **Publiques** : `/sante`, `/ecoute`, `/.well-known/assetlinks.json`, `POST /connexion`.
- **Privées** (jeton de session) : toutes les routes actuelles, **résolues dans la racine du compte** de la session ;
  `POST /deconnexion`, `PUT /compte/mot-de-passe`. Un identifiant de segment, lot, série ou illustration d'un autre
  compte répond 404 (jamais 403, pour ne rien révéler).
- **Administration** (rôle `admin`) : `GET/POST/PUT/DELETE /admin/comptes`, réinitialisation d'un mot de passe,
  révocation des sessions, réglages globaux, vue de la consommation par compte.
- **Jetons** : 256 bits aléatoires ; expiration glissante (90 jours sans usage, à confirmer) ; révoqués à la
  déconnexion, au changement de mot de passe (toutes les sessions sauf la courante), à la désactivation du compte.
- **`SERVICE_JETON`** (décision du Directeur : même identifiant d'accès) : gardé comme jeton d'exploitation (commandes,
  page `/ecoute`, ancienne application) ; il vaut le compte du Directeur.
- **Mots de passe** : 12 caractères au moins, refus des mots de passe courants et de ceux qui contiennent
  l'identifiant ; mot de passe provisoire à la création, **changement obligatoire** à la première connexion. Le
  Directeur est invité à changer dès l'étape 1 tout mot de passe déjà communiqué en conversation.
- **Création** : route admin depuis l'application, ou commande dans le conteneur qui lit le mot de passe sur l'entrée
  standard (jamais en argument ni en variable versionnée). Le compte du Directeur est amorcé par cette commande.
- **Tentatives** : par identifiant et par adresse, délai croissant après 5 échecs, blocage 15 minutes après 20 ; même
  message pour identifiant inconnu et mauvais mot de passe ; comparaisons à temps constant.
- **Journal** : connexion réussie ou refusée, création, changement de mot de passe, révocation (identifiant, heure de
  Paris, appareil), jamais de mot de passe, de jeton ni d'empreinte.

## Planification parallèle

- **File centrale** : chaque travail = (compte, programme ou lot, jour cible, échéance, état). Les échéances viennent
  des programmes (`prochaine_diffusion`, `serveur/programmes.py`) : podcasts à minuit, matin, soir. Ordre : échéance la
  plus proche d'abord ; à égalité, le compte servi le moins récemment (tour de rôle). L'ordre interne d'un compte reste
  celui d'aujourd'hui (lots, matin, soir ; `serveur/planificateur.py`, `serveur/generation_lots.py`).
- **Travailleurs** : 1 au départ (comportement actuel), 2 seulement après mesure (mémoire du conteneur, temps de
  FM_Stats inchangé). Un travail rend la main entre deux lots texte/voix (découpage déjà présent dans
  `serveur/preparation.py`) pour qu'un compte ne monopolise pas.
- **Guichet de l'abonnement** : aujourd'hui un seul `claude -p` à la fois (`serveur/ecriture_abonnement.py`, verrou
  `ecriture.lock`). Les textes de deux comptes en parallèle demandent **2 appels simultanés** : réglage global
  `textes_paralleles` (1 par défaut, 2 après mesure de la mémoire et de la consommation).
- **Guichet des voix** : la synthèse reste le goulot (places `VOIX_ESSAI_PARALLELES` et instances Pocket de
  `serveur/voix.py`). Les demandes de synthèse sont servies **à tour de rôle par compte**, un lot de segments à la
  fois, sans changer le nombre de places. Toute proposition d'augmenter ce nombre vient avec une mesure.
- **Échéances** : le planificateur estime la durée restante (`production.json`, `debit.json`) et avance le départ
  d'un compte si les deux ne tiennent pas en série ; une échéance menacée s'affiche dans « Générations » du compte
  concerné et lève une alerte, en une phrase française.
- **Reprise** : l'état de chaque compte reste dans son `planificateur.json` (celui du Directeur inchangé) ; au
  redémarrage la file se reconstruit à partir de ces états (préparations idempotentes, comme aujourd'hui).
- **Déploiement** : mode « vidange » : plus de nouveau lot pris, les travaux en cours finissent leur lot, puis
  redémarrage ; la règle actuelle (déployer entre deux segments) vaut pour tous les comptes.
- **Abonnement partagé** : l'arrêt à `arret_abonnement_pct` est global ; la consommation est attribuée à chaque compte
  (`cout.jsonl` porte le compte) et visible par l'administrateur.
- Les analyses de goûts (`genres_gouts`, `genres_poids`) passent aussi par la file, en priorité basse.

## Spotify par compte

- Aujourd'hui les jetons Spotify de l'utilisateur ne quittent jamais le téléphone (PKCE, `lib/spotify/liaison.dart`,
  clés `spotify_client_id`, `spotify_rafraichissement`, `spotify_portees` dans le stockage sécurisé de
  `lib/etat/connexion.dart`) ; le service n'utilise qu'un jeton d'application pour la recherche (`serveur/spotify.py`).
  On garde ce modèle : les clés du téléphone sont **préfixées par le compte**, et un changement de compte appelle
  `LiaisonSpotify.oublierAcces()` et vide les états de lecture.
- Le Client ID (non secret en PKCE) est fourni par le service après connexion (variable d'environnement), pour éviter
  de le saisir sur chaque téléphone.
- Chaque compte pousse ses goûts agrégés par `PUT /gouts` dans sa racine.
- **Étape humaine** : une application Spotify en mode développement n'accepte que les comptes de sa liste
  d'autorisés. Mode opératoire : ouvrir <https://developer.spotify.com/dashboard>, choisir l'application de la radio,
  « Settings », onglet « User Management », saisir le nom et l'adresse du compte Spotify de JellyMarg, enregistrer.
  Le nombre de comptes autorisés est limité (à vérifier sur le tableau de bord le jour de l'étape) ; la lecture exige
  probablement un abonnement Premium. **Automatisation** : Spotify n'offre pas d'interface publique pour cette liste ;
  on automatise la détection (l'application reconnaît le refus « compte non autorisé » et affiche le lien et le mode
  opératoire au lieu d'une erreur) et une action au bureau de direction rappelle l'étape à chaque nouveau compte.

## Application

- **Connexion** : `lib/ecrans/connexion_ecran.dart` demande adresse, identifiant, mot de passe (au lieu du jeton) ; le
  jeton de session va dans le stockage sécurisé. Écran de changement de mot de passe imposé si `doit_changer`.
- **Un compte actif à la fois** ; « Changer de compte » et « Se déconnecter » dans la roue crantée
  (`lib/ecrans/parametres_ecran.dart`) ; au changement : lecture arrêtée, caches (file de lecture, likes, pochettes)
  vidés.
- **Administration des utilisateurs** dans la roue crantée, visible du seul Directeur : liste, création (mot de passe
  provisoire), désactivation, réinitialisation, sessions ouvertes, consommation par compte.
- **Assistant de premier paramétrage** (tout nouveau compte, au premier lancement, reprenable s'il est interrompu) :
  1. Connexion du compte Spotify (avec l'aide « compte non autorisé » ci-dessus) et premier envoi des goûts.
  2. Émissions : nombre par jour (0 à 4) et horaires, présentés comme le formulaire d'émission existant.
  3. Playlists : par défaut celles de la configuration actuelle, **Découverte**, **Mes favoris** (lot « classiques »)
     et une **thématique** dont le compte choisit le thème ; chacune modifiable ou désactivable.
  Les choix créent les programmes initiaux par le registre existant (`serveur/programmes.py`, routes
  `/programmes`), avec la même règle de prise d'effet ; rien n'est généré avant la fin de l'assistant.

## Playlist partagée

- **Création** : depuis Programmes, « Playlist avec quelqu'un » ; choix du membre parmi les comptes ; l'autre compte
  accepte (une invitation visible dans son Programmes). Mêmes champs qu'une playlist (origine, durée, genres).
- **Pondération (décision du Directeur)** : chaque membre règle **la part de l'autre** dans la playlist, de 0 % (rien
  qui vienne de l'autre : que ses propres goûts) à 100 % (que du contenu venant de l'autre) ; 50 % par défaut. Les deux
  réglages peuvent différer : **proposition (mon choix, à confirmer)** : la part effective de A est la moyenne de
  (100 % moins ce que A donne à B) et de ce que B donne à A ; l'écran montre le résultat effectif aux deux. Profil de
  goûts fusionné dans le service : poids des artistes de chacun multipliés par sa part effective ; titres « favoris » tirés des deux listes au prorata ;
  « découverte » = titre aimé par aucun des deux ; genres refusés de chacun appliqués.
- **Une génération**, stockée dans `partages/<id>/`, servie aux deux ; visible dans le Programmes de chacun avec la
  mention « avec <nom> ». Modification : par l'un ou l'autre, prise d'effet comme tout programme.
- **Historique (décision du Directeur)** : un titre n'est compté comme entendu que pour **le compte qui l'a écouté** ;
  les historiques restent séparés (la playlist partagée peut donc répéter à l'un un titre déjà entendu par l'autre).
- **Suppression** : par l'un ou l'autre, effet au lendemain ; épisodes passés écoutables. **Compte supprimé ou
  désactivé** : la playlist cesse d'être générée ; le membre restant garde les épisodes passés et peut la convertir
  en playlist solo.

## Migration et non-régression

- Étape 1 : la racine du Directeur ne change pas ; seuls naissent `comptes/registre.json` et `comptes/sessions.json`.
  Preuve : inventaire des empreintes de tous les fichiers de données avant et après migration (aucun modifié, seuls
  les nouveaux fichiers ajoutés).
- **Instantanés** pris avant migration sur une copie des vraies données : (1) réponses de toutes les routes de lecture
  du Directeur (`/reglages`, `/programmes`, `/charte`, `/gouts`, `/emissions`, `/lots`, `/generations`…) ; (2) pour
  un jour cible fixé, les **consignes complètes** envoyées au modèle, les choix de morceaux et le plan de préparation,
  obtenus avec un moteur d'écriture rejoué (mêmes réponses enregistrées) ; (3) l'ordre et les échéances des
  générations. Après migration : identiques à l'octet près. Les mêmes instantanés resservent à l'étape 2 (planificateur
  central avec un seul compte actif).

## Découpage

1. **Comptes et connexion** : registre, hachage, sessions, routes `/connexion`, `/compte`, `/admin/comptes`, commande
   de création, compte du Directeur sur la racine actuelle, `SERVICE_JETON` en compatibilité, écran de connexion,
   changement de mot de passe. Contenu généré inchangé (instantanés).
2. **Deuxième compte complet** : racines par compte, fichiers communs séparés, réglages globaux, planificateur
   central et guichets, parallélisme mesuré, clés Spotify par compte, assistant de premier paramétrage,
   administration dans l'application, compte JellyMarg et étape Spotify.
3. **Playlist partagée** : espace `partages/`, invitation, fusion pondérée, historique, suppression.

## Risques et points ouverts

- **Confidentialité** : une seule route oubliée qui lit la racine globale expose le Directeur à un autre compte ;
  parade : résolution de la racine en un seul endroit et test d'isolation sur chaque route. Le Directeur, qui
  administre le serveur, a techniquement accès à tout : à dire aux autres comptes.
- **Charge** : deux comptes doublent la génération nocturne ; mémoire de deux `claude -p` simultanés à mesurer ; voix
  déjà au plus juste avec FM_Stats.
- **Abonnement partagé (décision du Directeur : sans quota par compte, textes en parallèle acceptés, sous réserve de
  mesure)** : la consommation double ; l'arrêt global protège le travail du Directeur avec Claude Code
  mais peut priver un compte de sa génération.
- **Sauvegarde** : le registre des comptes et les sessions deviennent critiques ; une perte enferme tout le monde
  dehors (la commande de création sert de secours).
- **Spotify** : la limite d'autorisés du mode développement borne le nombre de comptes.

## Laissé au constructeur

Format exact des routes et des fichiers, liste fichier par fichier des données communes ou par compte, paramètres de
hachage, durée d'expiration dans les limites ci-dessus, découpage des modules, détails de mise en page, méthode de
mesure du parallélisme.

## Plan de recette (vraies données)

- **Étape 1** : migration sur le serveur ; inventaire des empreintes identique ; instantanés identiques ; le
  Directeur se connecte sur son téléphone, retrouve tout, une nuit de génération réelle se déroule comme avant ;
  mauvais mot de passe limité ; révocation effective ; jeton absent des journaux.
- **Étape 2** : création de JellyMarg par le Directeur ; étape Spotify faite ; assistant suivi sur son téléphone ; une
  nuit réelle avec les deux comptes : générations parallèles, échéances tenues, FM_Stats non ralenti (mesure) ;
  aucune donnée croisée (essai route par route avec ses vrais identifiants).
- **Étape 3** : une playlist partagée réelle 50/50 puis 70/30, écoutée sur les deux téléphones ; historique vérifié
  le lendemain ; suppression et désactivation d'un membre éprouvées.

Tant qu'une recette n'est pas faite, l'étape est « non faite ».

## Décisions du Directeur (2026-12-09) et recommandations retenues par défaut

Décidé : abonnement partagé sans quota par compte ; générations de textes en parallèle ; `SERVICE_JETON` conservé ;
historique de la playlist partagée par compte écoutant ; part de l'autre réglable de 0 à 100 % par chaque membre.

Retenu par défaut (recommandations, non contestées) : jeu de départ minimal pour un nouveau compte (Découverte, Mes
favoris, une thématique, une émission) ; découvertes de la playlist partagée excluant les titres aimés par l'un des
deux ; confidentialité : dire aux autres comptes que l'administrateur peut techniquement tout lire ; sessions de 90 jours
glissants ; suppression d'un compte avec confirmation puis effacement, la playlist partagée s'arrête et l'autre membre
peut la convertir en solo ; Spotify (confirmé par le Directeur : JellyMarg a un compte Premium, elle utilise la même application Spotify, donc les mêmes identifiants d'application, et le Directeur l'ajoute à la liste des
utilisateurs du tableau de bord développeur Spotify ; le service détecte le refus et le rappelle).
