# Le service permanent d'un projet sur le serveur

Un projet peut faire tourner sur le serveur **un service qui reste en place** (un serveur de données, une API, des pages
web) : il redémarre seul, garde ses données et ses secrets, répond depuis Internet avec un jeton, et se met à jour après
chaque livraison validée. **Un agent ne déploie jamais lui-même : il prépare, le moteur déploie.**
Conception : [`2026-11-25-service-permanent-serveur-design.md`](superpowers/specs/2026-11-25-service-permanent-serveur-design.md).
Le serveur lui-même : [`serveur.md`](serveur.md) ; les tâches temporaires : [`serveur-taches.md`](serveur-taches.md),
[`serveur-agents.md`](serveur-agents.md).

> **Rien de ceci n'a encore tourné sur un vrai serveur.** Tout est vérifié par un faux `docker`, un faux `ufw` et un faux
> SSH qui conduisent le vrai script hôte (liste dans « Non vérifié en réel »). Le **premier déploiement réel** et toute
> modification de pare-feu demandent l'accord explicite du Directeur au moment de l'essai.

## En bref

| Qui | Fait quoi |
|---|---|
| L'agent du projet | écrit le service et `.factory/service.json` ; lit l'état et le journal (`python lancer.py deporter service etat\|journal`) |
| Le Directeur | règle l'action « Service permanent » sur **serveur** (accord permanent du projet), saisit les secrets et copie le jeton dans la zone **Services** du bureau, redémarre ou arrête |
| Le moteur | redéploie le service à la fin de chaque livraison faite (elle suit toujours la validation du Directeur) |
| Le serveur | construit l'image au commit livré, démarre, contrôle la santé et le jeton, bascule, ou revient en arrière |

## La déclaration : `.factory/service.json`

Le seul fichier que la plateforme lit dans le projet. Il est traité comme une **donnée hostile** et validé en entier, au poste
puis au serveur (même code : le script hôte) ; toute autre clé est refusée, une clé en double aussi.

```json
{
  "nom": "donnees-exemple",
  "dockerfile": "serveur/Dockerfile",
  "port_interne": 8080,
  "sante": "/sante",
  "donnees": "/data",
  "variables": ["NIVEAU_JOURNAL"],
  "secrets": ["CLE_API_EXEMPLE"]
}
```

| Clé | Règle |
|---|---|
| `nom` | minuscules, chiffres, `-` ; 2 à 40 caractères, commence par une lettre |
| `dockerfile` **ou** `image` (exactement un) | `dockerfile` : chemin relatif dans le dépôt (segments `[A-Za-z0-9._-]`, ni `..`, ni segment caché, ni `/` initial, ni `\`) ; `image` : référence **épinglée par empreinte** (`…@sha256:<64 hex>`), jamais une étiquette flottante |
| `port_interne` | entier de 1024 à 65535 (le service tourne sans privilège) |
| `sante` | chemin comme `/sante` (par défaut `/sante`) ; public, sans jeton |
| `donnees` | `/data` seulement (le volume du service) |
| `abonnement` | `true` ou `false` (défaut `false`) : **option** pour que le service lise le jeton de l'abonnement du serveur (voir « Le jeton de l'abonnement »). Refusée sans l'accord du Directeur |
| `voisins` | **option**, liste de 8 noms au plus d'**autres services déployés** (noms de projet : `[a-z][a-z0-9-]{1,39}`, sans doublon) que ce service a le droit d'appeler (voir « Appeler un autre service »). Absente : aucun changement réseau |
| `variables`, `secrets` | 32 **noms** au plus chacun : `[A-Z][A-Z0-9_]{0,63}`, sans doublon, jamais le même nom dans les deux ; noms réservés refusés (`PATH`, `HOME`…, et les préfixes `SERVICE_`, `VOISIN_`, `MYIAFACTORY_`, `LD_`, `DOCKER_`, `PYTHON`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`) |

Fichier de 16 Ko au plus, UTF-8, jamais un lien.

**Ce que le service doit faire** (sinon le déploiement est refusé et l'ancienne version reste) :
- répondre **200** sur `sante` sans jeton, dans les 120 s qui suivent son démarrage ;
- exiger `Authorization: Bearer <jeton>` **partout ailleurs** : `/` sans jeton doit rendre **401 ou 403** (contrôlé à chaque
  déploiement) ; le jeton est dans la variable **`SERVICE_JETON`** ;
- écouter sur `port_interne` (aussi dans `SERVICE_PORT`), n'écrire que sous `/data` (`SERVICE_DONNEES`) et `/tmp` ;
- tourner sous un utilisateur quelconque (le conteneur prend l'utilisateur ordinaire de l'hôte, jamais root).

## Les réglages du Directeur

- **L'accord** : dans les réglages du projet (bureau, page Réglages, ligne « Service permanent »), lieu **serveur**. C'est
  la même règle que la recette sur émulateur : le projet doit être **enregistré** au bureau et l'accord se lit dans ses
  réglages enregistrés (`deport.lieux.service = "serveur"`), jamais dans le défaut du bureau ni dans un autre fichier.
- **Les variables** (non secrètes) : clé `service.variables` des réglages enregistrés, par ex.
  `{"service": {"variables": {"NIVEAU_JOURNAL": "info"}}}` ; seules celles que la déclaration nomme sont passées.
- **Les secrets** : zone **Services** du bureau, un champ masqué par secret déclaré (« Enregistrer » / « Remplacer ») ; ou au
  terminal, `py -3.12 lancer.py service secrets CLE_API_EXEMPLE --dossier <projet>` (saisie sans écho, refusée sans terminal).
  L'écran ne montre que **présent / absent** par nom.

## Le jeton de l'abonnement (option `abonnement`)

Un service qui génère des textes avec Claude (ex. `emission-trajet`) utilise **l'accès déjà branché au bureau** (l'abonnement), pas une clé d'API :
le jeton que le Directeur a enregistré une fois sur le serveur pour les agents (`~/agent-identifiants/jeton`, voir
[`serveur-agents.md`](serveur-agents.md), « Connexion à l'abonnement »). Cette option est **désactivée par défaut** et ne vaut que si **toutes** ces conditions sont réunies :

1. **Le service la déclare** : `"abonnement": true` dans `.factory/service.json`.
2. **Le Directeur l'a accordée** pour ce projet : ligne « Service : jeton de l'abonnement » des réglages du projet (bureau, page Réglages) sur **serveur**
   (`deport.lieux.service-abonnement = "serveur"`, lue dans les réglages ENREGISTRÉS du projet comme l'accord « Service permanent » ; jamais dans un fichier du projet).
   Sans accord, `deployer` est **refusé** (code 2) au poste avant l'envoi des sources, et au serveur avant toute commande `docker`.
3. **Le serveur a le jeton** : fichier ordinaire (jamais un lien) en 0600 dans `~/agent-identifiants` en 0700, d'une ligne bien formée ; sinon refus qui dit quoi faire, sans jamais citer le contenu.

**Comment.** Le fichier est monté **en lecture seule** à `/run/identifiants/jeton` (`-v ~/agent-identifiants/jeton:/run/identifiants/jeton:ro`), comme dans les conteneurs d'agent ;
le service y lit la valeur et la pose dans `CLAUDE_CODE_OAUTH_TOKEN` pour son appel à `claude -p` (et lui seul). Ni `-e`, ni `--env-file`, ni argument : la **valeur** ne passe jamais
par le poste, le dépôt, `docker inspect` ni une ligne de commande. Le poste ne fait que dire au serveur « accord oui/non » (commande `accord-abonnement`, **à chaque déploiement**, pour qu'un accord retiré soit retiré) ;
le serveur ne s'accorde jamais ce droit lui-même d'après la déclaration (qui est une donnée du projet, donc hostile).

**Masquage.** Le script hôte masque (`***masqué***`), dans toute sortie (`journal`, `etat`, erreurs), la valeur du jeton de l'abonnement **et ses trois alignements en base64** (comme le contrôle du secret des agents),
dès que le fichier existe. `etat` indique seulement `abonnement: true/false`.

**Le risque, dit franchement.** Un service qui a le jeton **peut l'exfiltrer** (l'envoyer sur Internet, l'écrire dans ses données, le mettre dans un journal sous une forme que le masquage ne reconnaît pas) :
le conteneur a un réseau sortant. Comme pour un agent, le jeton est lisible par le code du service. C'est pourquoi : l'option est **opt-in par service** et **accordée par le Directeur, projet par projet** ;
**le code du service est le nôtre** (écrit par nos agents, revu avant livraison) ; aucun service tiers ni image non maîtrisée ne doit la recevoir. Le jeton donne accès à l'abonnement du Directeur : à révoquer si un doute existe (`bash enregistrer_jeton.sh` pour le remplacer).

**À savoir.**
- Retirer l'accord n'arrête pas un conteneur en marche : le déploiement suivant est refusé (la déclaration du commit le demande encore) et l'**ancienne version, qui a le montage, reste en place** ; pour couper l'accès tout de suite : `service arreter` ou `supprimer` (qui retire l'accord posé).
- Le jeton remplacé sur le serveur (nouveau fichier) n'est vu par un conteneur en marche qu'après `service redemarrer`.
- Les appels de génération consomment le **quota de l'abonnement** (partagé avec les agents), pas une facture à l'API.

## Où se trouve quoi

Sur le serveur (utilisateur ordinaire, jamais root) :

```
~/myiafactory/serveur_ovh/services/service.py   le script hôte (redéposé à chaque appel)
~/services/                                    0700
  ports.json                                   {projet: port} : la plage 18000-18999, attribuée et mémorisée (sous verrou)
  <projet>/
    etat.json                                  l'état (aucun secret, aucun jeton)
    sources/<commit>/                          les fichiers du commit livré (le courant et le précédent sont gardés)
    data/                                      0700, monté en /data : les données du service (gardées même à « supprimer »)
    jeton                                      0600 : le jeton d'accès (32 octets aléatoires, base64 URL)
    abonnement.accord                          0600 : l'accord du Directeur pour l'option « abonnement » (posé/retiré à chaque déploiement)
    secrets.json, variables.json               0600 : valeurs posées par le poste
    env                                        0600 : le fichier --env-file du conteneur (jeton, variables, secrets)
    .deploiement                               verrou : un seul déploiement à la fois par projet
```

Sur le poste (`~/MyIAFactory`) : `services.json` (le cache que le bureau affiche : état, adresse, dernier journal, dernier
déploiement ; **jamais** de jeton ni de secret) et le **coffre** `services/<projet>.jeton` (0600, ACL de l'utilisateur
sous Windows). L'identifiant `<projet>` est tiré du nom du dossier du projet (`FM_Stats` → `fm-stats`).

## Le déploiement (`deployer`, aussi `mettre-a-jour`)

1. Au poste : déclaration validée, accord vérifié, serveur choisi (capacité `base` présente à la dernière sonde), sources
   du commit par `git archive` (rien du dossier de travail), envoyées par SSH sur l'entrée standard.
2. Au serveur, `recevoir` : archive extraite dans un temporaire (fichiers et dossiers seulement : lien, chemin absolu, `..`,
   fichier spécial = refus de toute l'archive ; 500 Mo et 20 000 membres au plus).
3. `deployer` : verrou du projet (sinon code 75, « déjà en cours ») ; refus sous root ; secret déclaré non posé = refus
   **avant toute commande** ; port attribué ; jeton créé s'il manque ; fichier `env` écrit.
4. Un `svc-<projet>-ancien` laissé seul par une coupure redevient d'abord le service (reprise).
5. Image : `docker build` du Dockerfile dans les sources (30 min au plus), ou `docker pull` de l'image épinglée puis
   étiquette `myiafactory-service-<projet>:<12 premiers du commit>`. **Un échec ici ne touche pas au service en place.**
6. Bascule : l'ancien conteneur est **renommé `-ancien` et arrêté, jamais supprimé** ; le nouveau démarre sur le port.
7. Contrôles : `sante` doit rendre 200 (120 s au plus, toutes les 2 s), `/` sans jeton doit rendre 401 ou 403, `sante` avec
   le jeton 200.
8. Succès : règle `ufw allow <port>/tcp` (idempotente), ancien supprimé, l'avant-dernière image retirée, état écrit.
   Échec : le nouveau est supprimé, l'ancien **remis en place** (renommé, redémarré) : statut `retour_arriere`, code 1 ;
   au premier déploiement, rien n'est ouvert : statut `echec`.

**Pourquoi l'ancien est arrêté avant le nouveau (et non « à côté »).** Deux instances qui écrivent le même `/data` en même
temps (une base SQLite par exemple) peuvent l'abîmer. La bascule coûte donc quelques secondes d'indisponibilité ; l'ancien
reste prêt à repartir jusqu'au succès. La haute disponibilité est un non-but de la conception.

### Le conteneur

`docker run -d --name svc-<projet> --restart unless-stopped --read-only --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m
-v ~/services/<projet>/data:/data:rw --user <uid>:<gid de l'hôte> --cap-drop ALL --security-opt no-new-privileges
--memory 1024m --memory-swap 1024m --cpus 1 --pids-limit 256 --log-opt max-size=10m --log-opt max-file=3
--label myiafactory.service=<projet> --env-file ~/services/<projet>/env -p <port>:<port_interne> <image>`.
Ni `--privileged`, ni socket Docker, ni autre volume (sauf, avec l'option `abonnement` accordée, le fichier du jeton de l'abonnement en lecture seule, voir plus haut). Les limites sont fixes : la déclaration ne peut pas les changer. Les limites propres à un service sont listées dans `LIMITES_PAR_SERVICE` (`serveur_ovh/services/service.py`, décidées par le Directeur) : aujourd'hui `git-etat-des-lieux`, `generation-3d`, `generation-musique` et `emission-trajet` (8 Go, 4 processeurs, 1024 processus : provisoire, à réviser avec la voix).

## Les commandes

```
py -3.12 lancer.py service etat|journal [--lignes N] [--dossier <projet>]            (aussi pour les agents)
python lancer.py deporter service etat|journal [--dossier <projet>]                  (la porte des agents, Python 3.9+)
py -3.12 lancer.py service deployer|mettre-a-jour [--commit <sha>] [--dossier <projet>]   (Directeur ; HEAD par défaut)
py -3.12 lancer.py service redemarrer|arreter|supprimer|jeton [--dossier <projet>]        (Directeur)
py -3.12 lancer.py service secrets <NOM>... [--dossier <projet>]                          (Directeur, au terminal)
```

Sortie : un objet JSON (sans jeton ni secret ; `jeton` imprime le jeton seul). Codes : **0** réussi ; **1** échec (serveur
injoignable, retour arrière, plage pleine) ; **2** usage, accord ou déclaration refusés, ou commande réservée au Directeur
appelée par un agent (variable `MYIAFACTORY_AGENT` posée) ; **75** déploiement déjà en cours.

| Commande (script hôte) | Effet |
|---|---|
| `etat` | état lu (`actif`, `arrete`, `echec`, `absent`, `supprime`), santé, port, commit, dernier déploiement, **présence** de chaque secret |
| `journal` | `docker logs --tail N` (200 au plus), lignes de 500 caractères au plus, **jeton et secrets masqués** (`***masqué***`) |
| `redemarrer` | `docker restart`, puis la règle du port (idempotente) |
| `arreter` | `docker stop` (le service reste arrêté : `unless-stopped`) et **retrait de la seule règle** du port |
| `supprimer` | conteneurs, images, règle, port, sources, jeton, secrets et variables retirés ; **les données sont gardées** |
| `jeton` | la seule commande qui rend le jeton (pour le coffre du poste) |
| `accord-abonnement` | entrée standard `oui` ou `non` : pose ou retire l'accord du Directeur pour le jeton de l'abonnement (envoyée par le poste à chaque déploiement) |

Toutes acceptent `--simuler` au serveur : aucune commande `docker`, `ufw` ni `sudo`, aucun fichier écrit, le plan rendu
dans `commandes`.

## Le bureau : zone « Services »

Sous l'écran des serveurs. Une carte par projet enregistré qui déclare un service : état en toutes lettres et santé, dernier
déploiement (réussi, refusé avec retour arrière, échoué), **adresse publique** (`http://<hôte du serveur déclaré>:<port>`),
bouton **Copier le jeton** (le jeton est lu au coffre sur le clic et copié, jamais écrit dans la page), **Secrets** (un champ
masqué par nom déclaré, vidé après l'envoi, présent/absent seulement), boutons **Actualiser l'état**, **Lire le journal**,
**Redémarrer**, **Arrêter** (confirmé), **Déployer maintenant** (confirmé), et le journal en texte.

Routes : `GET /api/services` (cache et coffre du poste, jamais de connexion) ; `POST /api/services/<projet>/<action>`
(`etat`, `journal`, `redemarrer`, `arreter`, `deployer`, `secrets`, `jeton`) depuis l'ordinateur seulement (404 sur un écouteur
distant), en-tête `X-Bureau: 1`, JSON (clés en double refusées), 64 Ko au plus. `<projet>` est l'identifiant d'un projet
enregistré qui déclare un service, jamais un chemin. Les actions tournent dans un fil (202), une à la fois par projet (409) ;
`secrets` n'admet que des noms déclarés et des valeurs d'une ligne ; `jeton` rend 200 `{jeton}` ou 404.

## Sécurité

- Le jeton et les secrets ne sont **jamais** en argument d'une commande, dans un journal, dans `etat.json`, dans le cache du
  poste ni dans une réponse (hors `jeton`) : ils voyagent par l'entrée standard de SSH, sont rangés en 0600 et passés au
  conteneur par `--env-file`. Toute sortie du script hôte est masquée (jeton et secrets connus remplacés).
- Un seul port, dans la plage **18000-18999**, une seule règle `ufw` par service ; un port hors plage n'est jamais touché ;
  la règle SSH n'est jamais touchée.
- **Le jeton de l'abonnement** n'est monté que pour un service qui le déclare ET que le Directeur a accordé (voir plus haut) ; sa valeur est masquée dans toute sortie ; un service qui le lit peut l'exfiltrer.
- L'image est construite **au serveur** depuis les fichiers du commit livré (git archive).
- **Les agents** : `etat` et `journal` seulement ; les autres commandes refusent quand `MYIAFACTORY_AGENT` est posé ;
  `deporter service` n'accepte que `etat` et `journal`.

**Limites, dites franchement :**
- **Docker et ufw.** Un port publié par `docker run -p` est ouvert par les règles iptables de Docker **avant** celles d'ufw :
  le port du service est joignable dès que le conteneur tourne, même sans la règle ufw. La règle ufw est posée et retirée
  comme prévu (elle compte pour un pare-feu qui filtre la chaîne `DOCKER-USER`), mais **ce n'est pas elle qui protège** :
  c'est le jeton, contrôlé à chaque déploiement. À l'arrêt, le conteneur arrêté ne répond plus.
- **Agents et poste.** La marque `MYIAFACTORY_AGENT` arrête l'oubli, pas un agent décidé : un agent du poste qui tourne
  sous le même compte Windows peut lire le coffre (`~/MyIAFactory/services/`) ou appeler l'API locale du bureau. Même limite
  que l'accord de la recette (voir [`serveur-taches.md`](serveur-taches.md)) ; piste : un coffre que les agents ne lisent pas.
- **`docker inspect`** montre les variables du conteneur (jeton, secrets) à qui a les droits Docker sur le serveur, c'est-à-dire
  l'utilisateur du serveur (déjà maître de tout).
- **La construction** (`docker build`) exécute le Dockerfile du projet, avec réseau sortant, comme les autres images du
  serveur ; elle ne monte aucun dossier de l'hôte.
- Le service est par défaut en **HTTP** (un port et un jeton) : le jeton circule en clair sur le réseau. Pour un accès depuis un
  site en HTTPS (forum, page publique), le **mandataire HTTPS** ci-dessous met un certificat devant le port.

## Appeler un autre service (`voisins`)

Un service qui doit en appeler un autre (exemple : `emission-trajet` appelle `voix-essai`) le déclare :
`"voisins": ["voix-essai"]` dans `.factory/service.json`. C'est une **option** : sans elle, rien ne change.

- Le conteneur reçoit `--add-host host.docker.internal:host-gateway` (seul changement réseau : il reste sur le pont Docker par
  défaut, sans `--network host`, sans autre règle).
- Pour chaque voisin **actif** (déployé et en marche, d'après les enregistrements de la plateforme), l'environnement du service
  reçoit `VOISIN_<NOM_EN_MAJUSCULES_AVEC_SOULIGNES>_URL=http://host.docker.internal:<port publié du voisin>` : pour
  `voix-essai`, `VOISIN_VOIX_ESSAI_URL`. Le préfixe `VOISIN_` est réservé.
- Un voisin **non déployé** (ou arrêté) n'empêche pas le déploiement : la variable est omise et la sortie du déploiement le dit
  (« Voisin(s) … non déployé(s) »). La variable est écrite au déploiement : après avoir déployé le voisin, **redéployer** ce service.
- Le **jeton du voisin** reste exigé par le voisin. Pour le donner au service sans l'afficher, le Directeur lance, depuis le
  poste, dans le dossier de la plateforme :
  `py -3.12 lancer.py service secrets VOIX_ESSAI_JETON --depuis-jeton-de C:/Users/maxim/Downloads/Voix_Essai --dossier C:/Users/maxim/Downloads/Emission_Trajet`
  (le jeton du voisin est lu en processus et posé comme secret `VOIX_ESSAI_JETON` du service ; jamais affiché, jamais en
  argument ; le secret doit être déclaré dans `secrets` et le voisin dans `voisins`, sinon refus ; un seul secret par
  commande ; aucune saisie au terminal). Puis redéployer le service.

**Note de sécurité.** Le conteneur pouvait déjà joindre la passerelle du pont Docker : `host.docker.internal` ne donne que son
nom. Il atteint donc les ports **publiés** de l'hôte (les ports 180xx des services, mais aussi tout port écoutant sur toutes les
interfaces, comme SSH) ; seul le jeton du voisin protège le voisin. Ne déclarez que les voisins nécessaires.

**Pare-feu (non modifié à distance).** Le port de chaque service est ouvert par `ufw allow <port>/tcp` au déploiement, sans
restriction d'origine : le trafic du pont Docker vers l'adresse de l'hôte arrive sur la chaîne `INPUT`, que cette règle
autorise. Rien à ajouter tant que le voisin est déployé ; si une règle plus stricte est un jour posée (origine limitée), il
faudra autoriser le sous-réseau du pont Docker (`172.16.0.0/12`) vers ce port. **Non vérifié** : aucun appel réel de conteneur
à conteneur n'a encore été fait.

## Mandataire HTTPS

`py -3.12 lancer.py service mandataire [--domaine <nom>] [--dossier <projet>]` (le Directeur seul) met le service en HTTPS :
- un conteneur **Caddy** (image épinglée par empreinte, `--read-only`, sans capacité sauf `NET_BIND_SERVICE`, 256 Mo, réseau de
  l'hôte) écoute sur les ports **80** (défi du certificat) et **443** ; il obtient et renouvelle seul un certificat Let's Encrypt ;
- il relaie `https://<domaine>` vers `127.0.0.1:<port du service>` (rien d'autre : un site par service, `admin off`) ;
- sans `--domaine`, le nom gratuit **`a-b-c-d.sslip.io`** qui désigne l'adresse IPv4 du serveur (rien à déclarer chez un
  hébergeur de noms) ; un nom à vous convient aussi (un enregistrement DNS vers l'adresse du serveur) ;
- le déploiement ne rend la main qu'une fois `https://<domaine>/sante` joignable (240 s), sinon l'échec porte le journal du
  mandataire ; les ports 80 et 443 doivent être joignables depuis Internet ;
- l'adresse est notée dans `services.json` (`adresse_https`) ; `service mandataire-supprimer` retire le relais (et le mandataire,
  ports fermés, s'il n'en reste aucun). Le port du service (180xx) reste ouvert comme avant.

## Non vérifié en réel

Vérifié seulement par simulation (faux docker, faux ufw, faux SSH, vrai script hôte) :
- la construction réelle d'une image et son démarrage sous `--read-only` avec l'utilisateur de l'hôte ;
- le contrôle de santé et du jeton contre un vrai service ; la bascule et le retour arrière sur un vrai Docker ;
- la règle ufw réelle et son interaction avec Docker (voir les limites) ;
- le déclenchement par le moteur après une vraie livraison (le commit pris est HEAD du projet à la fin de la livraison) ;
- la zone Services dans un vrai navigateur (copie du jeton par le presse-papiers).
- l'option `abonnement` : le montage réel du fichier du jeton sous `--read-only` avec l'utilisateur de l'hôte, et un vrai appel `claude -p` depuis un conteneur de service (jamais essayés).
