# Conception : la forme des joueurs sans gêner le service (charge d'écriture de la reprise)

FM_Stats (service, dépôt `Git Etat des lieux`, branche `forme-service`, commit `b83b95c`, en production avec la reprise éteinte). Document de conception :
**rien n'est réalisé, rien n'est déployé, rien n'est validé.** La variable `FORME_FOND` est restée à « off ». Suite de
[`conception-forme-joueur.md`](conception-forme-joueur.md) (§ 5 et tranche F2) et du banc `_banc_forme/COMPTE_RENDU.md`.

Ce qui a été vérifié et ce qui ne l'a pas été (relevés du 2026-12-18, entre 14 h 45 et 15 h 25, heure de Paris) :

- **Lu dans le code** : `serveur/forme_tables.py`, `serveur/base.py` (connexion d'écriture, verrou « ecriture », réserve de lecteurs), `serveur/verrou_mesure.py`,
  `serveur/direct.py` (appel de fin de match), `serveur/agregats_joueurs.py` (même modèle de boucle).
- **Mesuré sur le serveur, en lecture seule** : taille des fichiers de la base, en-têtes bruts de la base et de son journal d'écriture (octets lus, aucune
  connexion SQLite ouverte sur la base vivante), disques, mémoire, charge, journal du service (`lancer.py service journal`).
- **Mesuré hors service** : trois mesures dans un conteneur jetable du serveur (image du service, 4 processeurs, 8 Go, système de fichiers en lecture seule,
  sans réseau), sur un **jeu fabriqué de la taille réelle** (table `forme_joueurs` de 3,15 millions de lignes, 70 000 joueurs, même schéma, même index, mêmes
  réglages que le service), posé sur **le même disque** que `/data`. Aucune base du service n'a été ouverte. Dossier de mesure retiré à la fin. Pendant les
  mesures, le journal du service n'a reçu aucune nouvelle ligne « [verrou] ».
- **Non fait** : aucune requête sur la base vivante (donc : nombre de lignes de forme déjà écrites par les deux essais, nombre de matchs par jour, nombre de
  formes courantes à rafraîchir : **estimés**, pas mesurés) ; aucune copie de la vraie base (6,9 Go : lecture massive, reportée à la recette, § 7) ; le journal
  des deux essais avec `FORME_FOND=on` n'a pas pu être relu (le conteneur a redémarré depuis : seuls les chiffres rapportés dans la demande sont repris) ;
  mémoire et durée d'un calcul complet par le code du service (seul le banc F0 est mesuré : 5 à 8 minutes, pic de 5,3 Go non optimisé).

## 1. Constats

### En production (rapportés, essais avec `FORME_FOND=on`)

| Essai | Constat |
|---|---|
| Première version (une transaction par compétition et saison) | `forme-boucle` tient le verrou « ecriture » jusqu'à 15,2 s ; `agregats-joueurs` attend 15,2 s, `directs-prechauffes` 13,2 s, `direct-ecriture` 5,6 s, `dates-sources` 3,1 s |
| Après découpage en blocs de 1000 lignes (`b83b95c`) | verrou encore tenu 4,4 s par `forme-boucle` (pile : `traiter_ligue_saison` → `_ecrire`) ; `directs-prechauffes`, `direct-ecriture`, `agregats-joueurs` attendent environ 2 s ; `videos`, étranger à la forme, le tient 2,0 s ; `GET /api/forme` dépasse 9 s ; processeur du service à 105 % d'un cœur ; charge de la machine vers 1,2 |
| Jeu synthétique des tests | prise maximale 0,010 s : **le défaut n'y est pas reproduit** |

### Sur le serveur aujourd'hui (mesuré, reprise éteinte)

| Relevé | Valeur |
|---|---|
| Base `fm.sqlite` | **6,89 Go** (1 682 319 pages de 4 Ko, aucune page libre : pas de fragmentation par suppression) |
| Journal d'écriture `fm.sqlite-wal` | **1,51 Go sur le disque** (369 000 pages : la plus grande taille atteinte, jamais rendue), dont 592 pages utiles au moment du relevé ; 41 points de contrôle depuis sa création |
| Réglages de la connexion d'écriture (code) | journal WAL, `synchronous=NORMAL`, cache de 128 Mo, point de contrôle automatique par défaut (toutes les 1000 pages, **dans la validation de l'écrivain**) |
| Disques | **deux disques rotatifs de 4 To à 7200 tours (HGST) en miroir logiciel** (`md3`, ext4) ; synchronisation forcée de 4 Ko : **42 ms en médiane, 135 ms au pire** |
| Machine | 12 processeurs, 64 Go (45 Go de cache de fichiers : toute la base tient en mémoire), charge 0,9 à 1,3, attente de disque nulle au repos |
| Conteneur du service | limites 4 processeurs et 8 Go ; **1,6 Go utilisés**, 18 fils, processeur proche de zéro au repos |
| Journal du service, 5 minutes après un démarrage, **forme éteinte** | « verrou ecriture tenu 2,1 s / 3,4 s / 2,7 s par `agregats-joueurs` » sur une simple **lecture** (`competitions_a_faire` → `_empreinte` → `matchs_ligue`), pendant la préchauffe (« séries des matchs récents : 95 en 73,9 s ») ; `directs-prechauffes` attend 2,2 s et 3,4 s, `direct-ecriture` 2,7 s |

Le dernier relevé compte : **le service tient déjà son verrou d'écriture plusieurs secondes sans la forme**, sur une lecture de quelques centaines de
lignes, dès qu'un autre fil calcule. La forme n'a pas créé le défaut : elle l'a multiplié.

### Mesures hors service (jeu fabriqué de taille réelle, même disque, mêmes réglages)

Un « bloc » reproduit `ecrire_bloc` : 30 matchs, 1000 lignes de joueurs dispersés, les joueurs à refaire, une transaction. Une « fin de match » : 40 lignes,
puis les 40 lignes « avant », les 40 formes courantes (deux transactions).

| Mesure | Médiane | Pire | Lecture |
|---|---|---|---|
| Bloc de 1000 lignes, **seul**, réglages du service | **2,9 à 3,2 s** | 3,9 s | Toute la durée est dans la **validation** (3,5 s sur 3,5 s) |
| Bloc de 100 lignes, seul | 0,006 s | 2,2 s | 6 blocs sur 40 dépassent 0,2 s : découper plus fin ne supprime pas le coût, il le déplace |
| Fin de match, seule | 0,005 s | **1,6 s** | 10 sur 60 dépassent 0,2 s |
| 50 formes courantes (rafraîchissement quotidien), seul | 0,001 s | 0,27 s | 1 sur 100 dépasse 0,2 s |
| Bloc de 1000 lignes, `synchronous=OFF` | **0,017 s** | 0,023 s | Sans synchronisation forcée du disque, le coût disparaît |
| Bloc de 1000 lignes, point de contrôle fait par **un autre fil** sur sa propre connexion (238 blocs en 45 s) | 0,036 s | 0,195 s | La validation ne paie plus le disque ; le point de contrôle dure 0,5 s (1,3 s au pire) sans bloquer l'écrivain ; le journal grossit si l'écrivain ne ralentit pas (1,4 Go ici) |
| Bloc de 1000 lignes **avec un fil Python qui calcule** dans le même processus | **28,9 s** | 29,5 s | Dix fois plus lent, sans aucune cause de disque (26 s même avec `synchronous=OFF`) |
| … avec deux fils qui calculent | 150 s | 156 s | |
| … avec un fil qui décode de gros JSON | 199 s | 210 s | Un appel long en C garde le verrou de l'interprète encore plus longtemps |
| … avec le même calcul dans **deux autres processus** | 2,9 s | 3,6 s | Comme seul : un autre processus ne gêne pas |
| Lecture de 600 lignes de JSON (comme `matchs_ligue`) seule / avec un fil qui calcule | 0,004 s / **4,7 s** | 5,2 s | Reproduit les 2 à 3,4 s du journal du service |
| Lecture des carrières de 40 joueurs seule / avec un fil qui calcule | 0,005 s / **26,8 s** | 27,2 s | Ce que lit une fin de match |
| Fin de match seule / avec un fil qui calcule (sans coût de disque) | 0,002 s / **2,8 s** | 2,9 s | |
| Bloc de 1000 lignes écrit en **trois instructions** (lignes passées en un paramètre JSON), avec un fil qui calcule | 0,07 s | 0,125 s | Le coût est par instruction, pas par ligne |
| Intervalle de bascule de l'interprète à 0,5 ms (5 ms par défaut), avec un fil qui calcule | fin de match 0,31 s ; bloc 5,9 s | | Divise l'effet par dix environ |
| Construction d'un **fichier neuf** de 3,29 millions de lignes (chargement trié, sans journal, une synchronisation à la fin) | table 18 s, index 4 s, synchronisation 6 s | | 452 Mo avec ce jeu (le banc F0 : 278 à 371 Mo sur les vraies lignes) |
| Même nombre de lignes en rangement compact (clés entières, colonnes regroupées) | 154 Mo | | Trois fois moins |

## 2. Les causes

Deux causes indépendantes s'additionnent, plus trois défauts d'organisation qui les propagent au direct.

### Cause 1 : chaque bloc touche 1000 pages dispersées, et leur mise au disque se fait dans la validation, sous le verrou (mesuré)

- `forme_joueurs` est rangée **par joueur** (clé joueur, coup d'envoi, match). Les 1000 lignes d'un bloc appartiennent à 1000 joueurs différents : elles
  tombent dans environ 1000 pages différentes, d'un bout à l'autre de la table. *Certain (schéma) et mesuré.*
- Au-delà de 1000 pages dans le journal, SQLite fait un **point de contrôle** à la fin de la validation : il recopie ces pages dans la base et force leur
  écriture sur le disque. Sur deux disques rotatifs en miroir, mille écritures dispersées puis une synchronisation coûtent **3 s**. *Mesuré : 2,9 à 3,9 s,
  entièrement dans la validation ; 0,017 s sans synchronisation ; 0,036 s quand le point de contrôle est fait ailleurs.*
- La validation se fait dans `_ecrire`, sous `VERROU` de la forme **et** sous le verrou « ecriture » de la connexion : pendant ces 3 s, aucun autre écrivain
  du service n'écrit. C'est la pile relevée en production (`traiter_ligue_saison` → `_ecrire` → `with VERROU, base.cx._v`). *Certain (code).*
- Le point de contrôle est payé par **l'écrivain qui franchit le seuil**, pas par celui qui a rempli le journal : `videos` qui tient le verrou 2,0 s a très
  probablement payé les pages de la forme. *Hypothèse cohérente, non vérifiée (journal de l'essai perdu).*
- Les 15,2 s de la première version : une saison entière en une transaction, donc dix à quinze fois plus de pages à mettre au disque d'un coup.
  *Hypothèse cohérente avec la mesure.*
- **Pourquoi le test ne l'a pas vu** : sur une petite table, 1000 lignes tiennent dans quelques dizaines de pages contiguës ; le coût n'existe que lorsque la
  table est grande et que les lignes s'y dispersent. *Mesuré ici ; le disque du conteneur de test n'a pas été relevé : non fait.*

### Cause 2 : le verrou de l'interprète Python (GIL), un seul calcul à la fois pour tout le service (mesuré)

- Le service est **un seul processus** de 18 fils (pages, direct, préchauffe, agrégats, vidéos, forme). Python n'exécute qu'un fil à la fois : c'est pourquoi le
  service plafonne à 105 % **d'un** cœur alors qu'il en a quatre. *Certain.*
- Chaque instruction SQL, et chaque ligne lue, rend puis reprend ce verrou. Quand un autre fil calcule, chaque reprise attend jusqu'à l'intervalle de bascule
  (5 ms) ; quand l'autre fil décode un gros JSON, plus encore. Un bloc compte environ 2100 instructions : *mesuré, 28,9 s au lieu de 2,9 s ; une lecture de
  600 lignes : 4,7 s au lieu de 0,004 s.*
- La reprise de la forme est à la fois **victime** (ses écritures sont étirées par les pages et la préchauffe, verrou « ecriture » tenu pendant ce temps) et
  **coupable** (son calcul des séries, en Python pur, étire toutes les lectures des pages : les 9 s de `GET /api/forme`). *Mécanisme mesuré ; part exacte en
  production non mesurée.*
- Les « petits blocs » du commit `b83b95c` ne changent rien à cela : le coût est par instruction et par page, pas par transaction.

### Trois défauts d'organisation

| Défaut | Constat | Statut |
|---|---|---|
| Un seul verrou « ecriture » pour toute la base, pris aussi par les **lectures** faites hors `en_lecture()` | `competitions_a_faire` de la forme (comme celui des agrégats) relit, **toutes les 10 minutes**, les matchs de toutes les compétitions et saisons par la connexion d'écriture ; chaque lecture tient le verrou | Certain (code) ; visible au journal du jour pour les agrégats |
| La fin de match de la forme tourne **dans le fil `direct-ecriture`** | `direct._ranger_finaux` → `_forme_fin_de_match` → `traiter_match` : lecture de 40 carrières puis deux à trois transactions, dans le fil qui écrit le direct | Certain (code) ; coût mesuré hors service : jusqu'à 27 s de lecture et 2,8 s d'écriture par match quand le service calcule |
| Le journal d'écriture n'est jamais ramené à une petite taille | 1,51 Go sur le disque | Mesuré ; conséquence sur les temps non mesurée |

### Ce qui est écarté

| Piste | Verdict |
|---|---|
| Mode de journal, `synchronous` | Déjà WAL et NORMAL. Passer la base principale à OFF est exclu (elle porte des données non recalculables) |
| Taille de page | 4 Ko. L'agrandir ferait écrire plus d'octets par page touchée : sans effet sur la cause |
| Index `ix_forme_match` | Ses entrées sont groupées par match : quelques dizaines de pages par bloc sur mille. Pas la cause ; il pèse 93 Mo |
| Table sans identifiant de ligne | Déjà le cas. C'est le rangement par joueur, voulu pour les lectures, qui disperse ; ranger par match déplacerait la dispersion dans l'index par joueur |
| Fragmentation | Aucune page libre |
| COUNT ou lecture dans la transaction | Déjà sortis de la transaction dans `b83b95c` ; il n'y reste que la lecture de la version (une ligne) |
| Attente du disque de la machine | Nulle au repos ; le serveur n'est pas saturé, c'est le service qui s'attend lui-même |

## 3. Temporaire ou constant ?

Les volumes par jour sont des **estimations** (aucune requête sur la base vivante) : 108 490 matchs terminés et 3,13 millions de lignes au banc F0, soit 29 lignes
par match ; environ 3000 à 4000 matchs par an aujourd'hui, donc une dizaine par jour en moyenne et 50 à 80 un samedi chargé.

| Flux (code actuel, dans le service) | Volume | Verrou « ecriture » | Processeur du service | Quand | Revient ? |
|---|---|---|---|---|---|
| **Reprise initiale** | 3,13 millions de lignes écrites deux fois (score, puis forme « avant »), environ 3100 blocs | environ 3 s par bloc : **plus de 2 h 30 de verrou tenu**, étalées sur une demi-journée ou plus avec les pauses | saturé pendant toute la reprise | une fois | **Oui, à chaque changement de version des paramètres** (rejeu complet) et à chaque « forcer » |
| **Fin de match** | 30 à 40 lignes par match, 300 à 3000 par jour | 5 ms le plus souvent, **1,6 s une fois sur six** ; 2,8 s si le service calcule | lecture de 40 carrières : jusqu'à 27 s si le service calcule | soirs de matchs, **dans le fil du direct**, quand plusieurs matchs finissent ensemble | **Oui, chaque soir de matchs** |
| **Correction d'un match, note tardive** | toute la compétition et saison est relue (380 matchs, 15 000 lignes de statistiques) pour chaque match dont une note arrive après coup | comme une fin de match, plus les lignes postérieures des joueurs touchés | une à plusieurs minutes de lecture si le service calcule | toutes les 10 minutes, après chaque journée | **Oui** |
| **Rafraîchissement quotidien** | 10 000 à 20 000 formes courantes (jusqu'à 70 000 le premier jour), 200 à 400 transactions | court (0,27 s au pire mesuré) | une carrière entière relue et recalculée par joueur : une à trois minutes de calcul (non mesuré dans le service) | premier tour de boucle après minuit en temps universel (1 h à Paris l'hiver, 2 h l'été), reporté pendant un direct | **Oui, chaque jour** |
| **Boucle de 10 minutes** (`competitions_a_faire`) | empreinte de toutes les compétitions et saisons depuis 1932 : tous les matchs relus | une prise par lecture ; 2 à 3,4 s chacune quand le service calcule (journal du jour, agrégats) | plusieurs secondes | jour et nuit | **Oui, toutes les 10 minutes** |

**Verdict.** Le pic (verrou tenu 4 à 15 s) est **temporaire mais récurrent** : il dure toute la reprise et revient à chaque changement de paramètres. Le
mécanisme, lui, est **constant** : une forme plus petite du même défaut revient chaque jour, chaque soir de matchs et toutes les dix minutes, et elle touche le
direct au moment où il travaille le plus. Laisser `FORME_FOND` à « on » après une reprise réussie ne suffirait donc pas.

## 4. Les solutions comparées

| Solution | Verrou « ecriture » | Verrou de l'interprète | Mémoire | Reprise complète, rejeu | Mise à jour à chaud | Test et recette | Déploiement | Coût, risque |
|---|---|---|---|---|---|---|---|---|
| **0. État actuel** (petits blocs) | 3 s par bloc | subi et imposé | faible | une demi-journée, gêne tout du long | oui | le test ne voit pas le défaut | reprise interrompue puis reprise | livré ; **ne tient pas** |
| **1. Calcul hors service en conteneur jetable**, fichier `forme` séparé lu en lecture seule, petit complément à la fin d'un match | jamais pris par la reprise ; le complément reste à loger | aucun pour la reprise | hors du conteneur du service | 5 à 8 min (banc F0) | par le complément : un second chemin d'écriture à garder exact | recette identique à la production | fichier dans `/data`, gardé | moyen ; **un conteneur jetable ne se lance pas depuis le service** : geste du Directeur ou de la plateforme à chaque rejeu |
| **1 bis. Fichier séparé, reconstruit entièrement par un processus fils du conteneur du service ; le service ne fait que lire** (recommandée) | **jamais pris** | **aucun** : autre processus, autre cœur | dans les 8 Go du conteneur (1,6 Go utilisés) : plafond à poser et à mesurer | 5 à 8 min ; un rejeu est une construction comme une autre | reconstruction après les matchs du soir et chaque nuit : forme à jour en 15 à 20 min | la même commande tourne en conteneur jetable sur une copie : recette fidèle | le fichier survit ; une construction coupée est jetée et relancée | moyen ; un seul chemin de calcul ; le code de mise à jour fine de F2 n'est plus utilisé |
| **2. Base de forme séparée, écrite par le service** sous son propre verrou | jamais pris | **inchangé** : le calcul reste dans le service | faible | une demi-journée, pages lentes pendant ce temps | oui | à refaire à taille réelle | simple | faible ; **ne traite que la cause 1** |
| **3. Réglages** : point de contrôle hors de la validation, taille du journal bornée | court (0,2 s au pire mesuré) | inchangé | nulle | inchangée | oui | mesurable hors service | simple | faible ; utile **à tout le service** (vidéos, agrégats, direct), mais ne traite pas la cause 2 ; à surveiller : croissance du journal |
| 3 bis. `synchronous=OFF`, taille de page, index retiré, colonnes compactes | OFF exclu sur la base principale ; le reste sans effet sur la cause | inchangé | – | – | – | – | – | colonnes compactes : trois fois moins de place, tous les lecteurs à réécrire |
| **4. Processus fils qui écrit dans la base principale** | deux processus écrivent la même base : attentes par SQLite (jusqu'à 900 s de patience côté service), point de contrôle toujours payé par quelqu'un | réglé | à mesurer | 5 à 8 min de calcul, mais des heures d'écriture dispersée | oui | difficile | simple | moyen ; **ne traite pas la cause 1**, ajoute un risque de base verrouillée |
| **5. Très petits paquets, fenêtre creuse** | même coût total : 6 blocs de 100 lignes sur 40 dépassent encore 0,2 s (2,2 s au pire) | inchangé | faible | plusieurs nuits ; le direct existe aussi la nuit | oui | – | – | faible ; **ne tient pas** |
| **6. Stocker moins** (joueurs entrés en jeu seulement : −15 % ; ou une série compactée par joueur et par saison) | divisé par 25 environ pour la reprise avec la série compactée (estimé, non mesuré), inchangé pour une fin de match | inchangé | faible | plus courte | oui | – | – | élevé : une vingtaine de lectures à réécrire, plus de filtrage en SQL ; inutile si le fichier est construit à part |
| **7. Une instruction par bloc** (lignes passées en un paramètre), intervalle de bascule réduit | inchangé pour le disque | effet divisé par dix à cent | nulle | – | – | mesurable hors service | simple | faible ; bon **complément** pour les écrivains qui restent dans le service (direct, agrégats) |

Lecture honnête du tableau :

- Les solutions 2, 3 et 5 ne traitent que le disque ; la solution 4 ne traite que le processeur. Seules **1 et 1 bis traitent les deux causes**, parce qu'elles
  changent les deux choses à la fois : le calcul sort du processus, et l'écriture devient un chargement trié dans un fichier neuf (22 s mesurés) au lieu de
  trois millions d'écritures dispersées.
- Entre 1 et 1 bis, la différence est **qui lance le calcul**. Le service n'a pas accès à Docker (voulu) : avec la solution 1, chaque rejeu demande un geste à
  la main. Avec 1 bis, le service lance lui-même un processus fils ; la même commande sert en conteneur jetable pour la recette.
- Le « petit complément de fin de match » de la solution 1 est le point fragile : c'est un second chemin d'écriture, avec ses corrections et son
  rafraîchissement quotidien, à tenir exact à côté de la construction complète. Une construction complète dure 5 à 8 minutes : **reconstruire après les
  matchs du soir suffit**, puisqu'un joueur ne rejoue pas avant deux ou trois jours. Le complément n'est utile que si l'on veut la flèche à jour dans la minute.
- La solution 3 n'est pas la réponse à la forme, mais elle corrige un défaut du service entier (le journal du jour le montre, forme éteinte). À traiter à
  part, à la racine.

## 5. Recommandation

**Solution 1 bis : un fichier de forme à part, reconstruit en entier par un processus à part, que le service se contente de lire.** Plus, hors périmètre de
la forme, la correction à la racine du point de contrôle et des lectures de fond (tranche G).

| Élément | Proposition |
|---|---|
| Fichier | `/data/forme/forme-<numéro>.sqlite` (toutes les tables `forme_*` et leur propre table de version) ; un petit fichier `courant` dit lequel est servi et n'est remplacé qu'à la fin (remplacement atomique). L'ancien fichier est retiré quand plus aucune lecture ne le tient |
| Lecture par le service | une petite réserve de connexions **en lecture seule** propre à la forme (pas d'`ATTACH` sur les lecteurs de la base principale : les tables `forme_*` y existent déjà sous le même nom, et aucune lecture de forme ne se joint aux autres tables). Fichier absent : aucune clé `forme_joueur`, l'application n'affiche rien (déjà prévu) |
| Construction | `python -m serveur.forme_construction` : lit la base principale **en lecture seule**, par lectures courtes (une compétition et saison à la fois, jamais une seule longue lecture qui retiendrait le journal), calcule scores, séries et formes courantes avec les fonctions de `forme_joueur.py` et de `forme_tables.py` déjà testées, charge le fichier neuf trié, sans journal, puis une seule synchronisation |
| Lancement | par un fil du service qui surveille **un seul** processus fils à la fois (priorité basse, plafond de mémoire) : au démarrage si le fichier manque ou si la version des paramètres a changé ; 10 minutes après la dernière fin de match d'une série ; chaque nuit à heure fixe (les formes courantes changent avec le jour) ; à la demande par la route d'administration existante. `FORME_FOND=on` autorise ces lancements |
| Caches | la construction calcule une empreinte par compétition et saison et n'augmente le compteur de version d'une saison que si son contenu a changé : une reconstruction du soir ne purge pas les saisons terminées (règle des caches par type et saison) |
| Corrections, liaisons de fiches, changement de paramètres | plus aucun cas particulier : tout est rejoué à chaque construction, effets de second ordre sur les normes de poste compris (limite documentée de F2 levée) |
| Journal des flèches modifiées | comparaison de l'ancien et du nouveau fichier par la construction elle-même (hors service) : nombre de flèches passées qui ont changé, anomalie au-delà du seuil |
| Ce que le service ne fait plus | aucune écriture de forme, aucun calcul de forme, aucun appel depuis le fil du direct, aucune boucle de 10 minutes sur les empreintes |

Ce que cela coûte : le code de mise à jour fine de F2 (`alimenter`, cession, joueurs à refaire, rafraîchissement quotidien, fin de match) n'est plus
appelé ; les tables, les lectures (F3 à F5) et le calcul (F1) sont gardés tels quels. Une construction par soir de matchs et une par nuit : 10 à 25 minutes
par jour d'un cœur sur douze, 0,5 à 1,5 Go écrits à la suite sur le disque.

Ce qui reste incertain : la mémoire du constructeur (le banc montait à 5,3 Go en gardant tout ; un calcul par compétition, en ne gardant que les scores,
devrait tenir sous 2 Go : **non mesuré**) et sa durée avec la lecture du service (banc : 5 à 8 minutes en lecture directe). Si la mémoire ne tient pas dans le
conteneur du service, le repli est la solution 1 (même commande, lancée en conteneur jetable par la plateforme).

## 6. Plan par tranches

`FORME_FOND` reste à « off » jusqu'à la tranche C3 incluse.

| Tranche | Contenu | Fini quand (vérifiable) |
|---|---|---|
| C0 | Banc de charge gardé dans le dépôt : la mesure du § 1 (table de taille réelle sur le disque de `/data`, un fil qui calcule à côté), lancée au serveur | Le banc reproduit le défaut sur le code actuel (bloc de 1000 lignes de plus de 2 s seul, de plus de 20 s avec un fil qui calcule) : il échoue aujourd'hui, il passera ensuite |
| C1 | Lecture de la forme dans le fichier à part (réserve de lecteurs, fichier `courant`, réouverture au changement) ; plus aucun appel de forme dans `direct.py` ni dans la boucle | Aucune requête `forme_*` ne passe par la connexion principale (contrôle par test) ; l'historique du verrou « ecriture » ne contient **aucune** prise par un fil de la forme ; fichier absent : pages inchangées |
| C2 | Le constructeur (`serveur.forme_construction`), sans lancement automatique | Sur le jeu des tests : mêmes valeurs, ligne à ligne, que le calcul de F2 ; tests de non-fuite inchangés. Au serveur, conteneur jetable (1 processeur, 3 Go, lecture seule) sur une **copie** de la vraie base : durée de moins de 15 min, mémoire de moins de 3 Go, fichier de moins de 500 Mo, parts des cinq niveaux et dix joueurs du banc F0 retrouvés |
| C3 | Lancement et surveillance par le service (processus fils, un à la fois, plafond de mémoire, construction coupée jetée), état dans la route d'administration | Test : processus tué en cours, l'ancien fichier reste servi ; redémarrage, la construction repart. Recette sur copie (§ 7) : **prise maximale du verrou « ecriture » pendant une construction égale à celle sans construction, à 100 ms près ; aucune attente de `direct-ecriture` de plus de 200 ms ; `GET /api/forme` sous 300 ms ; processeur du processus du service inchangé à 5 points près** |
| C4 | Mise en service : `FORME_FOND=on` (décision du Directeur), première construction, puis un soir de matchs et une nuit | Aucune ligne « [verrou] » imputable ; flèche d'un match du soir à jour moins de 20 min après sa fin ; formes courantes datées du jour le lendemain matin ; recette de bout en bout de F7 avec les vraies données, dans l'application |
| C5 | Ménage : code de mise à jour fine de F2 retiré ou gardé derrière le constructeur ; tables `forme_*` de la base principale (voir question 4) | Suite de tests verte ; documentation technique à jour |
| G (hors forme, tout le service) | Point de contrôle du journal fait par un fil dédié, hors du verrou ; taille du journal bornée ; lectures de fond (`competitions_a_faire` des agrégats) par les connexions de lecture ; intervalle de bascule de l'interprète à évaluer | Même banc que C0 : validation de moins de 200 ms sur un bloc de 1000 lignes dispersées ; plus aucune ligne « verrou ecriture tenu … par agregats-joueurs » au démarrage ; journal d'écriture sous 200 Mo après une journée |
| Option | Complément immédiat à la fin d'un match (petit fichier d'ajouts écrit par un processus fils), seulement si la flèche doit être à jour dans la minute | À préciser si la question 1 le demande |

Ordre : C0, C1, C2, C3, C4, C5. La tranche G est indépendante et peut passer avant : elle profite au direct dès aujourd'hui.

## 7. Recetter sans gêner la production

1. **Jamais sur la base vivante.** Une copie cohérente de `fm.sqlite` est faite par la copie en ligne de SQLite (connexion en lecture seule, par petits pas
   avec pause, un seul processus, à une heure sans direct), vers un dossier hors de `/data`. 6,9 Go à lire : le faire une fois, garder la copie le temps de la
   recette, la retirer ensuite.
2. **Conteneur jetable du serveur, aux limites du service** (4 processeurs, 8 Go, système de fichiers en lecture seule, `/tmp` de 256 Mo, sans réseau), le
   dossier de la copie monté à la place de `/data`. Le service y démarre avec ses fils de fond habituels, collecteur du direct éteint (aucune clé d'API).
3. **Une charge témoin** tourne pendant la mesure : lecture répétée de quelques pages lourdes et petites écritures comme celles du direct, pour que le verrou de
   l'interprète et le verrou « ecriture » soient sollicités comme en production. C'est ce qui manquait au test qui a laissé passer le défaut.
4. **On mesure deux fois**, sans puis avec une construction complète : prises et attentes du verrou « ecriture » (l'historique de `VerrouMesure`, sans seuil),
   temps de réponse des pages témoins (médiane et pire), processeur et mémoire des deux processus, durée et taille de la construction.
5. **Critères** : ceux de C3. Un seul écart est un échec de la recette, à expliquer avant d'aller plus loin.
6. Ensuite seulement, en production : construction lancée à la main une première fois, un jour sans grand soir de matchs, journal du service relu pendant
   et après.

## 8. Questions ouvertes pour le Directeur

1. **Fraîcheur après un match.** La flèche à jour 15 à 20 minutes après la fin des matchs du soir (reconstruction complète, proposée) suffit-elle, ou la
   faut-il dans la minute (complément de fin de match, plus de code et un second chemin à tenir exact) ?
2. **Qui lance le calcul.** Un processus fils dans le conteneur du service (proposé : automatique, mais dans ses 8 Go) ou un conteneur jetable lancé par la
   plateforme (isolement complet, mais une brique à construire côté plateforme) ?
3. **Défauts du service hors forme (tranche G).** Le verrou d'écriture est tenu 2 à 3 s au démarrage par les agrégats, forme éteinte ; le journal d'écriture
   pèse 1,5 Go. Les corriger maintenant, avant la forme, ou après ?
4. **Tables `forme_*` de la base principale.** Elles ont reçu des lignes pendant les deux essais (nombre non mesuré). Les laisser (place perdue, 400 Mo au
   plus) ou les vider plus tard par petits paquets ? Les supprimer d'un coup serait une longue écriture sous le verrou.
5. **Disques.** Le service écrit sur des disques rotatifs en miroir (42 ms par synchronisation). Un disque rapide pour `/data` changerait la cause 1 pour
   tout le service ; est-ce envisageable chez l'hébergeur ?
6. **Heure de la construction de nuit** : 5 h, heure de Paris, proposé (après les matchs des Amériques).
7. **Code de F2 devenu inutile** (mise à jour fine) : le retirer (plus simple à maintenir) ou le garder en réserve pour le complément de la question 1 ?

## Annexe : relevés

- Base : 1 682 319 pages de 4096 octets, 0 page libre, format WAL. Journal : 1 511 813 432 octets, 592 pages valides, numéro de point de contrôle 41.
- Disques : `sda` et `sdb` HGST HUS726040AL (rotatifs), miroir `md3`, ext4 ; 2 To libres sur 3,6 To.
- Conteneurs au moment des relevés : service 1,591 Go sur 8 Go, 18 processus ou fils, processeur 0,01 % au repos.
- Mesures hors service : Python 3.12 de l'image du service, intervalle de bascule par défaut 5 ms ; table fabriquée de 3 150 000 lignes (437 Mo avec l'index),
  70 000 joueurs, 45 lignes par joueur ; chaque condition répétée 3 à 100 fois (les conditions lentes 3 à 4 fois seulement).
- Limites des mesures : jeu fabriqué (identifiants plus longs que les vrais, d'où 452 Mo contre 278 à 371 Mo au banc F0) ; le fil « qui calcule » occupe
  l'interprète à 100 %, ce qui est le pire cas (en production les autres fils calculent par moments : 4,4 s observés, entre les 2,9 s du disque seul et les
  28,9 s du pire cas) ; la base principale de 6,9 Go et ses autres écrivains ne sont pas dans le jeu.
