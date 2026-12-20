# Conception : l'analyse d'un joueur et son indice de forme (la flèche « à la PES d'antan »)

FM_Stats (service) et Match In Live (application Android). Document de conception : **rien n'est réalisé, rien n'est validé**.
Maquette à ouvrir sur le téléphone : `docs/maquette-forme-joueur.html` (un seul fichier, sans réseau, joueurs fictifs marqués « EXEMPLE »).

Ce qui a été vérifié et ce qui ne l'a pas été :

- **Vérifié sur de vraies données** : la faisabilité du calcul, sa durée, la répartition des cinq niveaux et la stabilité de la flèche, par un prototype en mémoire, en lecture seule, sur la base de référence du poste (`Git Etat des lieux/reference_db/fm_stats_reference_20260917.db`, état du 17 septembre 2026). Aucun test du dépôt n'a été lancé, rien n'a été écrit dans une base.
- **Non vérifié** : la base du serveur d'aujourd'hui (Ligue 2 1970-1992, saisons anciennes sans notes), le calcul sur feuilles de match seules, la règle d'intersaison, le coût sur le serveur partagé, tout l'affichage dans l'application. Chaque point est repris au § 11.

## 1. La demande

1. Une **analyse** d'un joueur par rapport à ses performances passées et présentes : un **résumé** dans sa description, et une **description complète**.
2. Un **indice de forme** : le joueur est-il en forme ou sur une pente descendante ? Affiché par une **flèche à 5 niveaux** : haut = très grande forme, haut-droite = en forme, droite = neutre, bas-droite = méforme, bas = grande méforme.
3. La flèche se voit dans l'**effectif** et dans le **pré-match**. La forme est celle **du moment du match** : il faut donc la calculer **dans le passé**, avec ce qui était connu à l'époque, sans aucune fuite de l'avenir.
4. L'**évolution** de la forme sur toute la carrière connue : périodes très bonnes, périodes de sous-performance.
5. Une **maquette** pour valider le tout.

## 2. Ce qui existe aujourd'hui (lu dans le code)

### Service, branche `agent/t15` (`Git Etat des lieux/serveur/`)

| Élément | Fichier | Constat |
|---|---|---|
| Note d'un match | `t_playerstats.Rating` (API-Football), lue par `joueur_apk._ps_ligue` | Une note sur 10 par joueur et par match, avec minutes, poste (G, D, M, F) et une trentaine de statistiques. C'est la matière première de la forme. |
| Moyenne de notes | `joueur_apk.note_ponderee`, `poids_note` | Moyenne pondérée par minutes ÷ 90 (au plus 1). Même pondération reprise ici. |
| Matchs d'un joueur | `joueur_apk.matchs_joueur`, `_stats_depuis_evenements`, `_buts_encaisses` | Liste chronologique ; sans ligne de statistiques, les minutes, buts et cartons sont relus dans les compositions et les événements. C'est le repli des saisons anciennes. |
| Historique par saison | `historique_joueur_apk.historique`, `_notes_par_saison`, `graphique_note` | Une ligne par club et saison, et une courbe de la note moyenne **par saison**. Rien à l'intérieur d'une saison. |
| Effectif | `effectif_apk.py` (colonnes fixes POSTE, NOTE, AGE, NAT. ; `couleur_note`, `groupes_note_par_poste`) | Note globale de saison (`t_player_ratings.NoteGlobale`) colorée par rang dans le poste. Aucune notion de forme. |
| Équipe probable | `equipe_probable_apk.py` | 8 derniers matchs, décroissance 0,8. Contient déjà une « méforme » rudimentaire : moyenne des notes des cinq dernières apparitions sous 6,0 = −15 % de chance d'être titulaire, sous 5,7 = −30 %. Seuil absolu, non rapporté au joueur ni au poste. |
| « Performance individuelle » | `performance_individuelle_apk.py`, `meilleur_xi_apk.py`, `statistiques_apk.py` | Palmarès d'un **championnat** (joueur de la journée, tops de saison). Le module le dit lui-même : l'écran ne montre pas la performance d'un joueur match par match. |
| Index calculé en fond | `agregats_joueurs.py` (`creer_tables`, `_empreinte`, `alimenter`, `remplacer`) | Table à part, recalculée par ligue et saison quand son empreinte change, une transaction par couple, pause entre deux. **C'est le patron à reprendre** pour la table de forme. |
| Calcul « tel qu'avant le match » | `probabilites_apk.ligue_avant`, `face_a_face_apk.avant` | Le service sait déjà borner un calcul avant un coup d'envoi. Même discipline ici. |
| Caches | `lecture_tables.etat_ligue_saison`, `version_types` | Clés de cache par saison et par type de table : une écriture du direct ne purge pas les saisons terminées. |
| Phrases par règles | `faits_phrases.py` | Gabarits français, accords et pluriels. Même approche pour l'analyse. |
| Indice figé (application d'origine) | `TECHNIQUE.md` (`t_match_performance`) | L'ancienne application figeait déjà un indice d'équipe après le match parce qu'il bougeait à chaque import : même problème, même leçon. Les écrans `android_app/lib/screens/player_*.dart` n'ont pas été relus en détail (le service en est la reconstruction). |

### Service, branche `livraison-2026-12-18` (celle que lit l'application)

| Élément | Fichier | Constat |
|---|---|---|
| Avant-match | `match_direct_json.avant` (`/match/<id>?format=json&vue=avant`) | `pronostic`, `equipes_probables` (joueurs en listes `[id, nom, numéro, poste, grille]`), `face_a_face`, `bilan`, `forme`. **`forme` y désigne déjà les 5 derniers résultats V/N/D de chaque club.** Tout est borné avant le coup d'envoi. |
| Fenêtre joueur d'un match | `match_direct_json.joueur` (`vue=joueur`) | Rend la saison du joueur « après la journée N−1 » : le principe « ce qu'on savait avant ce match » existe déjà. |
| Fiche détaillée | `joueur_apk.detail_json` | **`forme` y désigne déjà les notes des 5 derniers matchs** ; `tendance()` compare les derniers matchs à la saison au seuil de 10 %, statistique par statistique ; note sur 20 face au poste avec fiabilité (`niveaux_adaptes` : sous 450 minutes la note est ramenée vers la médiane). |
| Matchs et cumul | `matchs_joueur.py` (`vue=matchs`), `cumul_joueur.py` (`vue=cumul`) | Détail match par match ; calcul d'une ligue entière : 9 à 72 s à froid (mesure notée dans le module), d'où un verrou « un calcul à froid à la fois ». |
| Référence versionnée | `reference_constance.py` | Seuils calculés hors ligne, rangés dans un fichier JSON versionné du dépôt, servis tels quels (`/reference/constance`). **Patron à reprendre pour les seuils de la forme.** |

### Application (`match_in_live_app`, branche `cartes-probabilites-app`, dossier `Git Etat des lieux-mil-cote`)

| Élément | Fichier | Constat |
|---|---|---|
| Avant-match | `lib/screens/match/avant_match.dart` (`BlocAvantMatch`), `lib/models/avant_match.dart` | Blocs PRONOSTIC, FORME (pastilles V/N/D des clubs), FACE À FACE, ABSENTS. L'équipe probable est dessinée sur le terrain (`match/terrain.dart`) et en liste (`match/joueurs.dart`). |
| Effectif | `lib/models/classement.dart` (`JoueurEffectif` : id, nom, poste, âge, note, indisponibilité), `lib/screens/joueurs_stats.dart` (`OngletJoueurs`) | Aucune forme. |
| Fiche joueur | `lib/screens/joueurs_stats.dart` (`EcranJoueur`, `RangeeDerniersMatchs`, `BadgeNote20`, `_NotesParSaison`) | Tuiles matchs / minutes / note, cinq tuiles des derniers matchs, notes par saison. |
| Flèches existantes | `FlecheEvolution` (même fichier) | Flèche haut / bas / trait **par statistique** (évolution sur 5 matchs). La flèche de forme doit s'en distinguer d'un coup d'œil : § 7. |
| Fenêtre joueur | `lib/screens/fenetre_joueur.dart` | Feuille basse ouverte depuis un match : « En direct » et « Saison » d'avant ce match. |
| Courbes | `lib/widgets/graphique_evolution.dart`, `lib/screens/joueur/evolution_joueur.dart` | Un tracé de courbe existe : la courbe de carrière peut s'appuyer dessus. |
| Couleurs | `lib/theme/couleurs.dart` | Vert = bon, rouge = mauvais, réservés à ce sens. |

### Profondeur des données (mesurée sur la base de référence du 17 septembre 2026)

| Niveau de données | Où | Volume |
|---|---|---|
| **A. Notes de match** (note, minutes, statistiques) | Ligue 1 depuis 2015, Ligue 2 depuis 2016, Premier League, Liga, Bundesliga depuis 2015, Serie A depuis 2016, Ligue des champions et Ligue Europa depuis 2015, Championship depuis 2023, Coupe de France en partie | 1 036 050 lignes de statistiques, dont 833 766 avec note et minutes, pour 17 343 joueurs et 47 641 matchs |
| **B. Feuilles de match seules** (compositions, remplacements, buts, cartons) | Ligue 1 et Ligue 2 de 2010 à 2015 (mesuré) ; National et Coupe de France (non mesuré) ; sur le serveur, Ligue 2 de 1970 à 1992 (footballdatabase) | 1 435 016 lignes de compositions, 512 294 événements |
| **C. Totaux de saison seulement** | Saisons anciennes sans feuille de match | Aucun match daté |

Pas de buts attendus par joueur : les buts attendus n'existent qu'au niveau de l'équipe. Les absences passées se déduisent des feuilles de match : les blessures annoncées (`t_blessures`) servent à l'équipe probable des matchs à venir, leur profondeur dans le passé n'a pas été vérifiée.

## 3. Ce qui manque

1. **Aucun indice de forme d'un joueur.** Ce qui s'appelle « forme » aujourd'hui est soit la série V/N/D d'un club, soit la liste des 5 dernières notes.
2. **Aucune série dans le temps à l'intérieur d'une saison** : la courbe existante a un point par saison.
3. **Aucun calcul de joueur « tel qu'avant le match »** en dehors de la fenêtre joueur (saison jusqu'à la journée N−1).
4. **Aucune norme du poste datée** : les comparaisons au poste portent sur la saison entière, donc sur des matchs postérieurs au match regardé.
5. **Aucun texte d'analyse** sur un joueur.
6. ~~**Aucune table de résultats calculés par joueur et par match~~ **Tranché le 2026-12-18 : gardée.**
7. ~~**Le mot « forme » est déjà pris** dans deux réponses JSON :~~ **Tranché le 2026-12-18 : flèche grisée « estimée ».**

## 4. (A) Le modèle de l'indice de forme

### La décision de fond : la forme compare le joueur à lui-même

La flèche dit si le joueur joue **mieux ou moins bien que son niveau habituel**, pas s'il est bon. Un très bon joueur dans une passe ordinaire est « neutre » ; un joueur moyen qui enchaîne trois bons matchs est « en forme ». C'est le sens de la flèche de PES (l'état du moment, indépendant de la valeur du joueur) et c'est la demande : « en forme ou sur une pente descendante ». Le niveau absolu reste porté par ce qui existe (note de saison, note sur 20 face au poste).

Conséquence assumée, constatée sur de vraies données : un joueur de tout premier plan peut porter une flèche vers le bas avec une note moyenne de 7,4 (§ 9). Le résumé écrit le dit toujours en clair. Variante possible si le Directeur préfère : ajouter une part de niveau absolu (question 1 du § 12).

### Étape 1 : le score d'un match (connu après le match)

Pour un match où la note existe (niveau A) :

1. **Écart à la norme du poste** : (note − moyenne) ÷ écart-type des notes du même poste dans la même compétition. La norme est **datée** : elle ne compte que des matchs antérieurs (fenêtre glissante d'environ 3 000 notes ; valeurs par défaut 6,8 et 0,6 tant qu'il y en a moins de 300). Cela rend comparables un gardien et un attaquant, la Ligue 2 et la Ligue des champions.
2. **Neutralisation de l'équipe et de l'adversaire** : on retire **la moitié** de l'écart moyen de ses coéquipiers dans ce match. Une victoire 5-0 gonfle toutes les notes, un déplacement chez le premier les écrase toutes : la moitié de cet effet collectif est retirée. Un seul mécanisme traite à la fois le résultat de l'équipe et la force de l'adversaire.
3. **Poids** du match : minutes ÷ 90, au plus 1. Dix minutes en fin de match pèsent peu.

Pourquoi la note plutôt qu'une formule maison (buts, passes, tacles pondérés par poste) : la note d'API-Football agrège déjà ces contributions selon le poste, elle existe pour tous les postes y compris gardiens et défenseurs, et le service la montre partout. Une formule maison demanderait un calage par poste et par époque, sans gain démontré. Les buts, passes et le temps de jeu ne sont pas perdus : ils nourrissent l'analyse écrite (§ 6).

Pour un match sans note mais avec feuille de match (niveau B) : un score réduit fait du rôle (titulaire, entré en jeu, resté sur le banc), des minutes, des buts rapportés au taux habituel du poste et du carton rouge. Pour un défenseur ou un gardien, il ne reste presque rien d'individuel : la confiance est **plafonnée à « faible »** (flèche grisée) et beaucoup de joueurs seront « indéterminé ». Constantes à caler sur le banc d'essai : **non prototypé**.

Sans match daté (niveau C) : pas de score, donc pas de flèche.

### Étape 2 : la forme avant une date

Uniquement avec les matchs **terminés avant** cette date :

| Grandeur | Règle retenue | Pourquoi |
|---|---|---|
| Niveau récent | Ses **8 dernières apparitions** dans les **75 derniers jours utiles**, la plus récente pesant 1, puis 0,85, 0,72… (× poids du match) | Un nombre de matchs seul ferait remonter une forme vieille de six mois après une blessure ; une durée seule donnerait deux matchs à un remplaçant. Les deux bornes ensemble. |
| Jours utiles | L'intersaison ne compte pas (du dernier match de la saison du club au premier de la suivante) | Mesuré : avec des jours de calendrier, 2,8 % des avant-matchs tombent « indéterminé » pour la seule raison de la reprise. **Règle non prototypée.** |
| Niveau habituel | Les **40 apparitions précédentes**, sur 18 mois au plus, **sans** les 8 récentes ; ramené vers la norme du poste quand elles sont peu nombreuses (comme si 8 matchs « moyens » s'y ajoutaient) | La comparaison est nette (récents contre avant). Un débutant est comparé à la norme de son poste, puis de plus en plus à lui-même. |
| Fiabilité | De 0 à 1 selon le poids des matchs récents et la profondeur de l'historique | Peu de minutes = indice tiré vers 0, jamais une flèche extrême sur deux bouts de match. |
| **Indice** | 100 × (récent − habituel) × fiabilité, borné de **−100 à +100** ; 0 = son niveau habituel | Une seule échelle, lisible. |

### Étape 3 : de l'indice à la flèche

- **Seuils fixes : ±20 et ±50.** Ils sont calculés une fois sur l'historique (centiles), rangés dans un fichier versionné du dépôt (`reference_forme.json`, sur le modèle de `reference_constance.json`) et ne bougent plus : des seuils recalculés à chaque import feraient changer des flèches du passé.
- **Inertie** : pour changer de flèche, l'indice doit dépasser le seuil de **16 points** ; la flèche ne bouge que **d'un cran par match**.
- **Parts mesurées** (base de référence, 433 769 avant-matchs de confiance haute) : grande méforme **7,5 %**, méforme **20,8 %**, neutre **40,1 %**, en forme **20,6 %**, très grande forme **10,9 %**. Quasi identiques par poste (gardiens 8,5 / 21,8 / 40,5 / 20,0 / 9,3 ; attaquants 8,4 / 22,7 / 39,5 / 17,8 / 11,6) et par compétition (neutre entre 38 % et 42 % partout).
- **Stabilité mesurée** : sans inertie la flèche change à 43 % des matchs (elle clignote) ; avec la règle retenue, à **18 à 20 %**, soit une flèche qui dure 4 matchs en moyenne.

### La confiance

| Confiance | Condition | Affichage |
|---|---|---|
| Haute | Au moins 4 matchs et 270 minutes récents, 10 matchs d'historique | Flèche pleine |
| Moyenne | Au moins 3 matchs et 180 minutes récents, 5 matchs d'historique | Flèche pleine ; la fiche l'écrit |
| Faible | 2 matchs ou peu de minutes, ou niveau de données B | **Flèche grisée, en pointillé** |
| Indéterminé | Moins de 2 matchs ou de 90 minutes dans la fenêtre, retour d'une longue absence, ou niveau C | **Pastille pointillée avec un tiret**, jamais une flèche inventée |

Parts mesurées (niveau A, jours de calendrier) : haute 52 %, moyenne 12 %, faible 18 %, indéterminé 18 % (débuts de carrière, reprises, remplaçants rarement utilisés).

**Joueur sans match récent** : la fenêtre de 75 jours se vide, la flèche devient « indéterminé » d'elle-même, et le résumé écrit « n'a plus joué depuis le … ». Un joueur blessé garde sa dernière flèche tant qu'elle est valable, à côté du glyphe d'indisponibilité existant.

### Alternatives écartées

| Alternative | Pourquoi écartée |
|---|---|
| Moyenne des 5 dernières notes contre un seuil absolu (ce que fait l'équipe probable : 6,0 et 5,7) | Mesure le niveau, pas la forme ; injuste selon le poste ; presque tous les bons joueurs seraient « en forme » en permanence. |
| Niveau récent contre la moyenne de la **saison en cours** (comme `tendance()`) | Muet en début de saison ; la moyenne de saison contient les matchs récents ; ne franchit pas l'intersaison. |
| Pente (régression) sur les derniers matchs | Très bruyante sur 6 à 8 points ; confond « revient à son niveau » et « en forme ». La tendance reste une **phrase** de l'analyse. |
| Seuils par écarts-types théoriques | La distribution réelle n'est pas symétrique ; les centiles mesurés garantissent les parts annoncées. |
| Mélanger le temps de jeu dans l'indice | Un titulaire mis au repos ou un gardien de coupe deviendrait « en méforme ». Le rôle est traité dans l'analyse et dans la confiance. |
| Corriger l'adversaire par les probabilités d'avant-match | Dépend d'une table de prévisions figées qui n'existe pas encore ; la moyenne des coéquipiers suffit en première version. |
| Formule maison par poste | Voir plus haut. |

## 5. (B) Le calcul dans le passé, « au moment du match »

### Le principe

**La forme d'avant un match est une fonction des seuls matchs terminés avant son coup d'envoi.** Elle est donc calculable pour n'importe quel match du passé, y compris des saisons importées des années plus tard. On ne « fige pas ce qu'on affichait à l'époque » (pour 1975, personne n'affichait rien) : on **reconstruit** ce qu'on aurait su.

Trois endroits où l'avenir pourrait fuir, et la parade :

| Fuite possible | Parade |
|---|---|
| Les matchs du joueur postérieurs au match regardé | Lecture bornée strictement avant le coup d'envoi ; un match pas terminé à ce moment-là ne compte pas (deux matchs le même soir ne se voient pas). |
| La norme du poste calculée sur la saison entière | Norme datée, mise à jour **après** chaque match. |
| Les seuils des 5 niveaux calculés sur tout l'historique | Fuite assumée et bornée : seuils fixes, versionnés, jamais recalculés en silence. C'est une constante du modèle, pas une donnée du joueur. |

### Stockage : une table calculée en fond, sur le modèle de `agregats_joueurs`

Table `forme_joueurs`, une ligne par **joueur et match où il est sur la feuille** (titulaires et remplaçants, entrés ou non) :

| Colonne | Contenu |
|---|---|
| Joueur (identifiant canonique des fiches liées), match, coup d'envoi, club, compétition, saison, poste | Clés ; rangement physique par joueur puis date |
| `score`, `poids`, `niveau_donnees` | Le score du match (connu après), pour les matchs suivants |
| `indice_avant`, `niveau_avant`, `confiance_avant`, `matchs_recents` | **La forme avec laquelle il abordait ce match** |
| `version_modele`, `maj` | Traçabilité |

Plus une petite table `forme_courante` (une ligne par joueur : sa forme d'aujourd'hui, pour l'effectif et le prochain match), rafraîchie quand un de ses matchs se termine, et recalculée à la lecture si elle a plus d'un jour (le temps qui passe vide la fenêtre).

Pourquoi stocker plutôt que calculer à la demande : l'effectif (30 joueurs), l'avant-match (40 joueurs) et les listes doivent répondre sans calcul ; la partie chère (normes, moyenne des coéquipiers) dépend de la ligue entière, pas du joueur. Alternative écartée : ne stocker que les scores de match et recalculer la série du joueur à chaque lecture (peu coûteux pour un joueur, mais 40 lectures d'historique par avant-match).

Taille : environ 1,5 million de lignes sur la base de référence. Estimation **120 à 200 Mo, à mesurer** ; si c'est trop, ne garder les colonnes « avant » que pour les joueurs entrés en jeu et calculer le banc à la demande.

### Coût

Mesuré au prototype (un seul fil, base de référence, lecture directe des tables) : lecture 4 à 5 s, scores de tous les matchs 3 s, séries des 17 343 joueurs 6 à 12 s. **Tout l'historique en moins d'une minute de calcul.** Sur le serveur, la lecture passe par le stockage du service, plus lent (9 à 72 s par ligue et saison notés dans `cumul_joueur.py`) : compter une reprise initiale de l'ordre d'une heure en fond, **à mesurer**.

Déroulement, dans le respect du serveur partagé :

- **Reprise de l'historique** : en fond, une ligue et une saison à la fois, de la plus ancienne à la plus récente (l'ordre chronologique est nécessaire), une transaction par couple, une pause entre deux, un seul calcul à froid à la fois, rien pendant qu'un direct suivi est en cours. Reprenable.
- **Au fil de l'eau** : à la fin d'un match, calcul de ses 40 lignes et de la forme courante de ses joueurs (quelques millisecondes).
- **Aucune attente fixe** dans le code ni dans les tests : pauses injectables, mises à zéro en test.
- **Caches** : la table porte un compteur de version **par saison** ; les réponses (effectif, avant-match, série) l'ajoutent à leur clé. Une écriture du soir ne purge pas les saisons terminées (règle « caches à version par type et saison »).

### Quand une donnée est corrigée après coup

Corriger un match passé n'est pas une fuite de l'avenir : c'est réparer le passé. La règle :

1. L'**empreinte** de la ligue et de la saison change (nombre de matchs terminés, de lignes de statistiques, de compositions, d'événements), comme pour `agregats_joueurs`.
2. Les scores de cette ligue et saison sont recalculés, puis la série des joueurs concernés **à partir du premier match modifié** (l'inertie rend la série séquentielle).
3. Les flèches passées de ces joueurs peuvent donc changer. Le nombre de niveaux modifiés est journalisé ; au-delà d'un seuil, une anomalie est remontée.
4. Une liaison de fiches ajoutée ou retirée (même personne sous deux identifiants) fait recalculer la série de ce joueur.
5. Un changement de modèle (`version_modele`) relance la reprise en fond ; l'ancienne version reste servie jusqu'à la fin.

Cas des notes tardives : si la note d'un match arrive après sa fin, le joueur est provisoirement « sans score » pour ce match ; l'empreinte déclenche le rattrapage.

### Le pré-match d'un match passé

`vue=avant` d'un match terminé rend les lignes `*_avant` de **ce** match : les flèches d'alors, sur les compositions officielles. L'application affiche un bandeau « Forme telle qu'elle était avant le coup d'envoi du … ». Ces flèches ne disent rien du résultat : elles restent affichables avec Spoil = Non.

### Prouver qu'il n'y a aucune fuite

1. **Troncature** : calculer une série sur tout l'historique, puis sur l'historique coupé à une date ; toutes les valeurs d'avant la date doivent être identiques. Fait au prototype sur quatre joueurs : identique.
2. **Avenir empoisonné** : remplacer toutes les notes postérieures à une date par des valeurs absurdes ; rien ne doit bouger avant.
3. **Par construction** : la fonction de calcul ne reçoit que les matchs antérieurs (elle n'a pas accès au reste), comme `face_a_face_apk.avant`.
4. **Même soir** : deux matchs au même coup d'envoi ne se voient pas l'un l'autre.
5. **Témoin figé** : pour les matchs à venir réellement affichés, la forme servie au coup d'envoi est gardée à part (comme `t_probable_prevues`) et comparée plus tard à la valeur reconstruite. Tout écart qui ne vient pas d'une correction de données est un défaut.

## 6. (C) L'analyse écrite

### Par règles, pas par une IA générative en ligne

- **Reproductible** : mêmes données, même texte ; testable phrase par phrase ; l'analyse d'une date passée se recalcule à l'identique.
- **Vraie par construction** : chaque phrase est un gabarit rempli par un chiffre de la base ; rien ne peut être inventé.
- **Sans coût ni dépendance** : aucune requête externe, aucune charge de plus sur le serveur partagé, réponse mise en cache.
- **Français maîtrisé** : pas d'anglais, vocabulaire constant.
- C'est déjà la méthode des Faits (`faits_phrases.py`).

Écarté pour la première version : une rédaction par IA, même hors ligne. Elle pourrait venir plus tard comme simple reformulation de faits déjà établis par les règles, jamais comme source.

### Le résumé (2 à 4 phrases, en tête de la fiche)

| Phrase | Règle | Exemple |
|---|---|---|
| État | Toujours ; libellé du niveau, nombre de matchs, note récente contre note habituelle | « Il est en forme : sur ses 8 derniers matchs, il joue au-dessus de son niveau habituel (note moyenne 7,28 contre 6,77 d'habitude). » |
| Tendance | Indice d'aujourd'hui contre celui d'il y a quatre matchs, écart d'au moins 15 points | « La tendance est à la hausse : son indice est passé de +64 à +83 en quatre matchs. » |
| Repère dans le passé | Si l'indice est le plus haut ou le plus bas depuis plus de 5 mois | « C'est son meilleur niveau de forme depuis mars 2024. » |
| Point notable | La meilleure période et le creux le plus net de la carrière | « Sa meilleure période connue : de février à septembre 2022 avec … » |
| Réserve | Si confiance faible ou indéterminée, **à la place** du reste | « Forme indéterminée : son dernier match remonte à 64 jours. » |
| Garde-fou | Si la flèche est vers le bas alors que le joueur reste au-dessus de la norme de son poste (et inversement) | « Il reste au-dessus de la moyenne des attaquants de Bundesliga. » |

### La description complète (un écran, sections fixes)

1. **Forme actuelle** : flèche, indice, confiance, ses derniers matchs en barres (écart au niveau habituel).
2. **Tendance récente** : courbe de l'indice sur ses 15 derniers rendez-vous.
3. **Cette saison et les précédentes** : note, matchs, part des matchs abordés en forme et en méforme, saison par saison.
4. **Pics et creux de carrière** : périodes d'au moins 5 matchs de suite en forme ou en méforme, classées par ampleur.
5. **Régularité** : part du temps passé « neutre », durée moyenne d'une flèche ; à rapprocher de la référence de constance existante.
6. **Tranché le 2026-12-18 : gardée.** (Rôle et temps de jeu : titularisations et minutes récentes contre l'habitude ; changement de poste.)
7. **Tranché le 2026-12-18 : flèche grisée « estimée ».** (En chiffres : buts, passes décisives, statistiques clés du poste, récents contre habituels (arrêts et buts encaissés pour un gardien, duels pour un défenseur).)
8. ~~**Ce que l'analyse ne dit pas** : rappel « comparé à lui-mêm~~ **Tranché le 2026-12-18 : forme de fin de saison.**

Une section sans donnée n'existe pas (règle du service).

## 7. (D) L'affichage

### La flèche

- **Un vrai symbole dessiné** : une flèche pleine dans une **pastille carrée à coins arrondis**. Cinq orientations : 90° (haut), 45°, 0° (droite), −45°, −90° (bas).
- **Trois signes redondants, jamais la couleur seule** : l'orientation ; le remplissage (les deux extrêmes ont une pastille pleine, les deux intermédiaires un simple contour teinté, le neutre est gris) ; la couleur.
- **Confiance faible** : même orientation, pastille en pointillé, flèche évidée grise. **Indéterminé** : pastille en pointillé avec un tiret.
- **Libellé accessible** sur chaque flèche : « Forme : en forme, confiance haute ».
- **Tailles** : 24 dans une ligne de liste, 20 sur le terrain, 16 dans un compte, 48 en tête de fiche.
- **Elle ne se confond pas avec `FlecheEvolution`** (flèches nues des statistiques) : la forme est toujours dans sa pastille.
- **Couleurs** : celles de l'application (vert = bon, rouge = mauvais), **décision du Directeur du 2026-12-18** (la palette « PES d'antan » est retirée de la maquette ; « à la PES » ne désignait que la forme des flèches).

### Où

| Lieu | Emplacement | Effet sur la mise en page |
|---|---|---|
| **Effectif** (application : `OngletJoueurs` ; page web : colonne fixe « FORME » de `effectif_apk.tableau`) | Entre l'âge et la note | Aucune hauteur ajoutée (ligne de 44) ; 24 de largeur prise au nom |
| **Pré-match, terrain** (`match/terrain.dart`) | Accrochée à la pastille du joueur, en bas à droite | Aucune : avant le match, la place de la note est libre |
| **Pré-match, liste** (`match/joueurs.dart`) | À côté du nom | Aucune |
| **Pré-match, bloc FORME** (`BlocAvantMatch`) | Une ligne « Forme des deux onze » : barre des 5 niveaux par équipe | Une ligne par équipe ; facultatif (question 6) |
| **Match passé** | Les mêmes emplacements, dans l'avant-match du Résumé, avec le bandeau « telle qu'elle était avant le coup d'envoi du … » | Le bandeau |
| **Fenêtre joueur d'un match** (`fenetre_joueur.dart`) | À côté du nom, forme d'avant ce match | Aucune |
| **Fiche joueur** (`EcranJoueur`) | Nouveau bloc « FORME » sous les tuiles, au-dessus des cinq derniers matchs : flèche 48, libellé, résumé, boutons « Analyse complète › » et « Évolution de carrière › » | Un bloc |
| **Analyse complète** | Nouvel écran, huit sections | Écran neuf |
| **Évolution de carrière** | Nouvel écran | Écran neuf |

Toucher une flèche dans une liste ouvre une feuille basse : flèche, libellé, date de référence, confiance, une phrase.

### L'évolution de carrière

- **Courbe de l'indice** de −100 à +100, cinq bandes de fond (les cinq niveaux, rappelées par cinq petites flèches à droite), ligne du zéro.
- **Vue « Carrière »** : axe du temps réel (les blessures et les intersaisons se voient comme des trous), séparateurs de saison, repère de transfert, **pics** et **creux** en zones teintées et étiquetées.
- **Puces de saison** : zoom sur une saison, un point par match coloré par niveau.
- **Passage du doigt** : le match (date, score, minutes, note), la forme **avant** ce match et sa confiance ; trait pointillé gris quand la confiance est faible ; « absence » hachurée.
- **Sous la courbe** : une barre par saison (part de chaque niveau, hachuré = indéterminé) qui sert aussi de bouton de zoom ; la liste des périodes marquantes.
- La courbe ne s'appuie jamais sur la couleur seule : la position verticale porte l'information.

### Ce que montre la maquette

Six onglets : (1) effectif avec légende, tri par poste ou par forme ; (2) avant-match, à venir ou passé (12 mars 2022), terrain ou liste ; (3) fiche joueur ; (4) analyse complète ; (5) carrière ; (6) « comment c'est calculé ». Réglage : texte ×1 / ×1,3. La forme du joueur d'exemple est **calculée dans la page** par la règle du § 4 (étape 1 simplifiée) et ses phrases par les règles du § 6 ; les autres joueurs portent des valeurs d'exemple posées à la main.

## 8. (E) L'API (formes proposées, rien n'est écrit)

**Nom de clé : `forme_joueur`**, jamais `forme` (déjà pris deux fois). Objet commun :

```
court  (listes)  : {"n": 3, "c": 2}                    n : 0 à 4, ou null = indéterminé ; c : 0 faible, 1 moyenne, 2 haute
complet (fiche)  : {"n": 3, "c": 2, "i": 34, "libelle": "En forme", "a": "2026-12-19T19:45:00Z",
                    "matchs_recents": 8, "minutes_recentes": 655, "dernier_match": "2026-12-13",
                    "donnees": "A", "motif": null, "version": 1}
```

| Route | Ajout |
|---|---|
| `/equipe/<id>?format=json&saison=` et `/joueurs/<ligue>?format=json` | `forme_joueur` court par joueur. Saison en cours : forme d'aujourd'hui ; saison passée : forme à la fin de la saison (`"a"` le dit). |
| `/match/<id>?format=json&vue=avant` | `formes_joueurs: {"0": {"<id>": [n, c]}, "1": {…}}` pour l'équipe probable **ou** la feuille officielle. Carte à part, indexée par joueur : les listes `[id, nom, numéro, poste, grille]` ne changent pas, une ancienne version de l'application n'est pas gênée. Toujours « avant le coup d'envoi ». |
| `/match/<id>?format=json&vue=joueur&joueur=` | `forme_joueur` complet, d'avant ce match. |
| `/joueur/<id>?format=json` (détail) | `forme_joueur` complet d'aujourd'hui et `resume: ["phrase", …]`. |
| `/joueur/<id>?format=json&vue=analyse` | `sections: [{"id": "forme_actuelle", "titre": …, "phrases": […], "chiffres": {…}}, …]` |
| `/joueur/<id>?format=json&vue=forme[&saison=AAAA\|toutes]` | `points: [[match, date, n, i, c, note, minutes], …]`, `saisons: [{saison, club, ligue, matchs, note, parts: [5 nombres], indetermine}]`, `periodes: [{sens, debut, fin, matchs, indice, note, club}]`, `seuils`, `version`. Moins de 20 Ko pour une carrière de 500 matchs. |
| `/reference/forme` | Seuils, marge d'inertie, version (fichier servi tel quel). |
| `GET /api/forme/etat`, `POST /api/forme/alimenter` (jeton) | Avancement de la reprise, relance, comme `/api/agregats`. |
| Pages web | Partie « forme » de `/joueur/<id>`, colonne de l'effectif, courbe sur `/historique-joueur/<id>` (et `format=svg` pour la balise du forum). |

Aucune de ces lectures ne calcule : tout vient de la table, à travers le cache de pages.

## 9. (F) Pièges, risques, recette

| Piège | Constat ou risque | Parade |
|---|---|---|
| **Changement de championnat** | **Constaté** : un milieu d'Angers descendu en Ligue 2 en 2023-2024 aborde 29 matchs sur 38 « en forme » (son niveau habituel venait de Ligue 1), puis 13 « en méforme » au retour en Ligue 1. | Au changement de championnat principal, les matchs de l'ancien pèsent moitié dans le niveau habituel et la confiance est plafonnée à « moyenne » pendant 8 matchs ; le résumé écrit « nouveau championnat ». Mieux, plus tard : un décalage de niveau entre deux compétitions, estimé sur les joueurs qui ont joué dans les deux. À éprouver au banc d'essai. |
| **Très bon joueur « en méforme »** | **Constaté** : un avant-centre de tout premier plan passe 12 matchs en creux avec 7,43 de note moyenne. | C'est la définition (comparé à lui-même) ; phrase garde-fou du résumé ; question 1. |
| **Postes différents** | Les notes des gardiens et des attaquants n'ont pas la même dispersion. | Norme par poste ; parts mesurées quasi égales par poste. |
| **Effet d'équipe** | Une équipe qui gagne tout tire toutes les notes. | Moitié de l'écart des coéquipiers retirée. Le coefficient (la moitié) est un choix à caler. |
| **Petit échantillon** | Remplaçants, jeunes, retours de blessure. | Fiabilité, confiance, « indéterminé ». |
| **Flèche qui clignote** | 43 % de changements sans inertie. | Marge de 16 points, un cran par match : 18 à 20 %. |
| **Données manquantes ou réduites** | Niveau B et C. | Flèche grisée ou indéterminé ; jamais une valeur inventée. |
| **Notes tardives ou corrigées** | Une flèche passée peut changer. | § 5 : recalcul borné, journal, témoin figé. |
| **Fiches en double** | Un joueur coupé en deux a deux séries tronquées. | Identifiant canonique des fiches liées ; recalcul à chaque liaison. |
| **Coupes contre des amateurs** | Norme peu fiable, notes gonflées. | Norme par défaut sous 300 notes ; poids réduit à étudier. |
| **Lecture « pronostic »** | La flèche décrit, elle prédit peu. **Mesuré** : après une flèche « très grande forme », le match suivant est en moyenne à +0,25 écart-type ; après « grande méforme », à −0,09. | Le dire dans « comment c'est calculé » ; ne pas brancher la forme sur les probabilités sans étude. |
| **Spoil** | La forme d'aujourd'hui d'un joueur bouge après un match que l'utilisateur n'a pas encore regardé. | Accepté : forme toujours à jour (question 5 tranchée). |
| **Confusion de vocabulaire** | « Forme » du club (V/N/D), « forme » = 5 dernières notes, flèches des statistiques. | Clé `forme_joueur`, pastille propre, libellés distincts. |
| **Charge du serveur** | Reprise initiale longue. | En fond, par ligue et saison, pauses, priorité au direct ; durée mesurée avant la mise en service. |

### Recette de bout en bout avec les vraies données

À faire **sur le serveur**, avec la base du jour, avant de dire quoi que ce soit « terminé ». Joueurs proposés et ce qu'on doit y constater (relevés du prototype sur la base de référence, à retrouver à peu de chose près) :

| Joueur | Pourquoi lui | À constater |
|---|---|---|
| **Antoine Griezmann** (490 matchs notés, 2015-2026) | Carrière longue, pics et creux connus de tous | Meilleure période d'octobre 2022 à juin 2023 (30 matchs, note 7,87) ; creux d'octobre 2019 à janvier 2020, à Barcelone (18 matchs) ; saison 2019 abordée 32 fois en méforme ou grande méforme. Le pré-match d'un match de novembre 2019 doit montrer une flèche vers le bas, celui d'un match de mars 2023 une flèche vers le haut. |
| **Pierrick Capelle** (Angers SCO, 301 matchs notés, 2015-2026) | Club du Directeur, Ligue 1 et Ligue 2, souvent remplaçant | Le piège du changement de division (2023-2024 puis 2024-2025) doit être corrigé par la parade ; les périodes de remplaçant doivent sortir en confiance faible ou indéterminé, pas en flèche pleine ; dernière flèche de la saison 2025-2026 vers le bas (notes 6,2 puis 6,0 puis 5,9). |
| **Jan Oblak** (gardien, 497 matchs notés) | Vérifier qu'un gardien a une forme lisible | Creux d'août 2021 à mars 2022 (32 matchs, note 6,60) ; répartition des niveaux comparable à celle des joueurs de champ. |
| **Un joueur de Ligue 2 des années 1970-1992**, à choisir sur le serveur | Niveau de données B | Flèche grisée ou indéterminé, jamais pleine ; aucune erreur ; la courbe de carrière l'écrit. **Non vérifié à ce jour.** |

Et pour chacun : effectif, pré-match d'un match à venir, pré-match d'un match passé, fiche, analyse, courbe, sur le téléphone, texte ×1,3. Tests lancés sur le serveur, jamais au poste.

## 10. Ce qui est retenu (proposition)

- La forme compare le joueur **à lui-même** ; indice de −100 à +100 ; cinq niveaux aux seuils fixes ±20 et ±50 ; inertie de 16 points et d'un cran par match.
- Matière première : la **note du match**, rapportée à la norme datée du poste, équipe à moitié neutralisée, pondérée par les minutes.
- 8 matchs récents sur 75 jours utiles contre 40 matchs d'historique sur 18 mois.
- Quatre états de confiance ; **flèche grisée** ou **indéterminé** plutôt qu'une flèche douteuse.
- Calcul **reconstruit**, borné avant chaque coup d'envoi, **stocké** par joueur et par match, alimenté en fond ; seuils dans un fichier versionné.
- Analyse **par règles** : résumé de 2 à 4 phrases, description en huit sections.
- Flèche dans une pastille : effectif, pré-match (terrain et liste), fenêtre joueur, fiche ; courbe de carrière avec zoom par saison.

## 11. Ce qui reste à vérifier avant toute réalisation

1. Rejouer le prototype sur la **base du serveur** (toutes ligues, état du jour) et confirmer parts et stabilité.
2. Caler et mesurer le **niveau B** (feuilles de match seules), en particulier la Ligue 2 de 1970 à 1992.
3. Prototyper la règle des **jours utiles** (intersaison, trêve).
4. Éprouver la parade du **changement de championnat** sur une dizaine de joueurs promus, relégués ou transférés.
5. Vérifier le coefficient de **neutralisation de l'équipe** (la moitié) : comparer 0, la moitié et tout.
6. Mesurer la **taille** de la table et la **durée** de la reprise sur le serveur.
7. Regarder dix joueurs connus avec le Directeur : la flèche raconte-t-elle ce dont il se souvient ?

## 11 bis. Décisions du Directeur (2026-12-18)

- **Fiche joueur** : la flèche est posée dans l'**encart du joueur** (à droite de l'identité), **sans texte ni raison** à côté. Le bloc « Forme » rédigé de la fiche est supprimé. **Un toucher sur la flèche ouvre l'analyse complète** (résumé en tête, puis les huit sections ; bouton vers l'évolution de carrière).
- Même geste partout : toucher la flèche de l'effectif ou de l'avant-match mène à la feuille courte, puis à l'analyse complète.
- **Couleurs** : celles de l'application.
- **Spoil** : la forme est **toujours à jour**, sans gel pour les matchs masqués (décision du 2026-12-18). Risque accepté : une flèche qui bouge peut laisser deviner un résultat non regardé.
- **Forme purement relative** au joueur lui-même, sans part de niveau absolu (décision du 2026-12-18). Le niveau absolu reste porté par la note affichée à côté de la flèche.
- **Parts des niveaux** (environ 8 / 21 / 40 / 21 / 11 %, seuils fixes ±20 et ±50) et **tempo** (une flèche dure environ 4 matchs, inertie de 16 points et un cran par match) : conservés tels que proposés (décision du 2026-12-18).
- **Fenêtre récente de 8 matchs** (75 jours au plus), comparée aux 40 matchs d'avant : conservée (décision du 2026-12-18). Les « 4 matchs » sont la durée moyenne d'une flèche, pas la fenêtre de calcul.
- **Avant-match** : la ligne « forme des deux onze » est gardée.
- **Saisons sans notes de match** : flèche grisée, nettement marquée « estimée » (minutes, buts, cartons).
- **Effectif d'une saison passée** : forme de fin de saison.
- **Équipe probable** : remplacer plus tard sa « méforme » rudimentaire par cet indice (hors périmètre de cette conception).
- **Forum** : courbe de carrière en image pour la balise `[stats]`, en dernière tranche.

- **Après F0 (2026-12-18)** : changement de championnat = ancien championnat **ignoré (poids 0)** pendant les 15 premiers matchs, confiance plafonnée à « moyenne » pendant 8 matchs ; niveau B = flèche grisée « estimée » pour défenseurs, milieux et attaquants, **aucune flèche pour les gardiens** ; parts annoncées « environ 8 / 21 / 40 / 21 / 11 % pour les joueurs bien documentés » ; intersaison retirée du calcul (jours utiles), trêves non. Rapport : `_banc_forme/COMPTE_RENDU.md` du dossier du service. **L'implémentation se fait sans Fable.**

## 12. Questions ouvertes pour le Directeur

1. ~~Forme relative ou mêlée de niveau ?~~ **Tranché le 2026-12-18 : purement relative.** (Proposé : purement comparé à lui-même. Variante : 75 % comparé à lui-même, 25 % comparé à la norme de son poste (un grand joueur serait plus rarement « en méforme »).)
2. ~~Couleurs~~ : **tranché le 2026-12-18**, couleurs de l'application.
3. ~~Parts des niveaux~~ **tranché le 2026-12-18, conservées.** (Environ 8 / 21 / 40 / 21 / 11 convient-il, ou faut-il des extrêmes plus rares (5 %) ou plus fréquents (15 %) ?)
4. ~~Rythme~~ **tranché le 2026-12-18, conservé.** (Une flèche qui dure 4 matchs en moyenne, est-ce le bon tempo ? PES la faisait changer à chaque match.)
5. ~~Spoil~~ : **tranché le 2026-12-18**, forme toujours à jour.
6. **Tranché le 2026-12-18 : gardée.** (Forme des deux onze dans le bloc FORME de l'avant-match : utile ou de trop ?)
7. **Tranché le 2026-12-18 : flèche grisée « estimée ».** (Joueurs anciens : pour les saisons sans notes, préfère-t-on une flèche grisée (estimation sur le temps de jeu et les buts) ou rien du tout ?)
8. **Tranché le 2026-12-18 : forme de fin de saison.** (Effectif d'une saison passée : forme de fin de saison, ou pas de flèche ?)
9. ~~**Équipe probable** : remplacer plus tard sa « méforme » rud~~ **Tranché le 2026-12-18 : oui, plus tard.**
10. ~~**Page web et forum** : veut-on la courbe de carrière en ima~~ **Tranché le 2026-12-18 : oui, en dernière tranche.**

## 13. Découpage en tranches (ordre proposé)

### Service d'abord

| Tranche | Contenu | Fini quand |
|---|---|---|
| F0 | **Banc d'essai** hors service (comme `_banc_probas`) : le prototype rejoué sur la base du serveur, points 1 à 6 du § 11, production de `reference_forme.json` ; dix joueurs montrés au Directeur | Compte rendu chiffré ; seuils et parades validés par le Directeur |
| F1 | Module de calcul pur (score de match, forme avant une date, inertie, confiance), sans accès à la base | Tests de troncature, d'avenir empoisonné, de même soir ; valeurs du banc retrouvées |
| F2 | Tables `forme_joueurs` et `forme_courante`, reprise en fond, calcul à la fin d'un match, empreintes, versions par saison, routes d'administration | Reprise complète mesurée (durée, taille) ; une correction de match recalcule ce qu'il faut et rien d'autre |
| F3 | `forme_joueur` dans l'effectif, l'avant-match (à venir et passé) et la fenêtre joueur ; `/reference/forme` | Aucun calcul à la demande ; temps de réponse mesuré avant et après |
| F4 | Résumé et analyse par règles (`vue=analyse`, `resume`) | Chaque gabarit testé ; aucune phrase sans chiffre |
| F5 | Série de carrière (`vue=forme`), périodes, bilans par saison | Carrière de 500 matchs sous 20 Ko |
| F6 | Pages web : partie de la fiche, colonne de l'effectif, courbe | Pages relues sur les joueurs de la recette |
| F7 | Recette du § 9 sur le serveur, vraies données | Compte rendu ; témoin figé en place |

### Application ensuite

| Tranche | Contenu | Fini quand |
|---|---|---|
| A1 | Symbole `FlecheForme` (5 niveaux, grisée, indéterminé, libellé accessible) et lecture de `forme_joueur` ; absence = rien | Tests du symbole ; captures aux quatre tailles |
| A2 | Effectif : flèche dans la ligne, feuille basse au toucher | Hauteur de ligne inchangée, texte ×1 et ×1,3 |
| A3 | Avant-match : terrain, liste, bandeau du match passé, forme des deux onze | Match à venir et match passé |
| A4 | Fiche joueur : bloc FORME et résumé ; fenêtre joueur | Fiche d'un joueur de la recette |
| A5 | Écran « Analyse complète » | Huit sections, sections vides absentes |
| A6 | Écran « Évolution de carrière » : courbe, zoom par saison, passage du doigt | Carrière longue et carrière de 10 matchs |
| A7 | Recette sur le téléphone avec les joueurs du § 9 | Captures comparées à la maquette |

F0 est la seule tranche à lancer avant validation : elle ne touche ni au service ni à l'application et répond aux questions qui restent.

## Annexe : relevés du prototype (base de référence du 17 septembre 2026, lecture seule)

| Mesure | Valeur |
|---|---|
| Lignes notées retenues | 833 766 (17 343 joueurs) |
| Durée totale, un fil | 30 s en version naïve ; lecture 4 à 5 s, scores 3 s, séries 6 à 12 s |
| Centiles 10 / 30 / 70 / 90 de l'indice (×100) | −50 / −21 / +21 / +57, arrondis aux seuils ±20 et ±50 |
| Parts des niveaux, confiance haute | 7,5 / 20,8 / 40,1 / 20,6 / 10,9 % |
| Parts, confiance moyenne | 6,4 / 23,9 / 46,9 / 16,1 / 6,7 % |
| Parts, confiance faible | 3,3 / 21,6 / 56,4 / 14,0 / 4,6 % |
| Changement de flèche d'un match au suivant | 42,5 % sans inertie ; 18 à 20 % avec |
| Durée moyenne d'une flèche | 2,2 matchs sans inertie ; environ 4 avec |
| Avant-matchs indéterminés | 18,4 %, dont 2,8 % dus à la seule reprise de saison |
| Score moyen du match joué, selon la flèche d'avant | −0,09 / −0,09 / −0,04 / +0,08 / +0,25 écart-type |
| Série tronquée identique à la série complète | Oui, sur les quatre joueurs contrôlés |

Le script du prototype n'est pas dans le dépôt (fichier temporaire) : la tranche F0 le reprend proprement.
