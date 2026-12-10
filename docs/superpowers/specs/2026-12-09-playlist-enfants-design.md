# Playlist pour enfants : conception

Projet : Emission_Trajet (service `C:\Users\maxim\Downloads\Emission_Trajet`, application Flutter
`C:\Users\maxim\Downloads\Emission_Trajet_APK`, toutes deux sur la branche `comptes`). Rédigé le 2026-12-09 d'après les
décisions du Directeur. Sources de départ validées : `2026-12-09-playlist-enfants-sources-de-depart.md` (même dossier).
Plan : `docs/superpowers/plans/2026-12-09-playlist-enfants.md`.

## Intention (décisions du Directeur)

- « Une playlist pour enfant : que des chansons pour enfant ainsi que des histoires. Voix d'enfant ainsi que des textes
  enfantins (type histoire de Petit Ours Brun). Les interludes sont adaptés (enfantins). »
- « Les histoires seront rapides ; histoires de Spotify (Petit Ours Brun ou autre). Pas de livre audio, seulement des
  histoires lues dans les albums (Petit Loup, Petit Ours Brun…). Tout ce qui peut être assimilé pour enfant (conte,
  autres personnages…). »
- « On pourra aussi rajouter le contenu d'une playlist (ex. « Babyboy ») ou d'autres chansons non enfantines : au choix
  de l'utilisateur. »
- « On les garde tous + on en cherche encore plus, seulement les sûrs. » Filtre « titres explicites exclus » actif par
  défaut.
- Priorité ; d'abord pour le compte du Directeur (`defaut`) ; ne dépend pas du deuxième compte (étape 2 des comptes),
  mais conçue compte par compte (tout est rangé dans la racine de données du compte).

## Ce qui existe aujourd'hui (lu dans le code)

- Un **lot** (`serveur/series.py`, `Lot`) = suite ordonnée de **séries** de 3 à 5 titres, chacune précédée d'une
  **capsule** (texte écrit par l'IA, lu par Julien `qwen3:julien`, `serveur/lots.py`, `ecrire_capsule`,
  `synthetiser_capsule`), puis un mot de conclusion. Trois types fixes : `classiques` (Le Fil Rouge / Mes favoris),
  `decouverte` (Terra Incognita), `thematique` (Carte Blanche), `ORDRE_JOUR`, générés chaque soir pour J+2
  (`serveur/generation_lots.py`, `serveur/planificateur.py`) ; reprise série par série, jamais d'impasse (règles du
  Directeur : repli journalisé, poids des préférences, décote, récit adapté au type).
- Les **programmes** de type playlist (`serveur/programmes.py`, `serveur/programmes_reprise.py`, `LOTS`) portent nom,
  activation, durée, part de musique, genres, adresse ; création et suppression sont à l'« étape 2 » de
  l'administration des programmes (`POST /programmes` répond 501).
- **Spotify côté service** : jeton d'application (client credentials), `GET /search` de pistes seulement
  (`serveur/spotify.py`), métadonnées minimales, rien de Spotify n'alimente une IA. Côté téléphone : jeton PKCE de
  l'utilisateur (`lib/spotify/`), lecture des pistes. Le mode développement de février 2026 a déjà retiré des accès
  (genres 403, `/me/tracks` remplacé par `/me/library`).
- **Voix** : Qwen3 0.6B (locuteurs prédéfinis vivian, serena, uncle_fu, dylan, eric, ryan, aiden, ono_anna, sohee,
  tous adultes), clonage de références et profils de voix (`profil:<id>`, accord obligatoire), Chatterbox, Pocket en
  repli ; langue `fr` seulement ; la 0.6B ignore les instructions de style ; vitesse par ffmpeg `atempo` (hauteur
  conservée). Aucune voix d'enfant n'existe.
- **Station 24/24** (`serveur/station.py`) : rejoue au hasard toutes les séries des lots complets.

## Conception

### 1. Modèle : un quatrième type de lot, facultatif

- Type de lot `enfants` (ajouté à `TYPES_LOT`) et programme d'identifiant fixe `enfants`, `type: playlist`,
  `origine: "enfants"` (origine permise pour ce seul identifiant). Il n'existe **que si l'utilisateur le crée**
  (`POST /enfants`) : sans lui, rien ne change (aucun programme repris, aucun lot attendu, mêmes réponses de toutes les
  routes : les instantanés restent identiques à l'octet).
- `TYPES_OPTIONNELS = ("enfants",)` : un type facultatif n'est attendu que si son programme existe et est actif ; les
  trois types d'origine restent attendus par défaut comme aujourd'hui.
- Titres : deux origines nouvelles `histoire` et `chanson` (les origines `like` et `decouverte` restent celles des
  autres lots). Série enfants = **une histoire puis deux chansons** (3 titres), précédée d'un intermède.
- Rangement **par compte** (racine de données `donnees` reçue par chaque module, comme tous les autres) :
  `<donnees>/lots/enfants/reglages.json` (choix de l'utilisateur), `<donnees>/lots/enfants/sources/` (pistes des
  sources résolues), `<donnees>/lots/enfants/historique.json` (rotation). Le catalogue des sources sûres est commun, dans
  le code : `serveur/enfants_catalogue.json`.
- Ruling : programme créé à la demande, pas repris d'office — why : un programme repris changerait `GET /programmes`
  et les instantanés de non-régression de tous les comptes — cost if wrong : un bouton « Créer » de plus dans l'app.
- Ruling : première version du programme effective **le jour même** (rien n'est figé pour un type qui n'a encore aucun
  lot), le planificateur génère alors le lot du jour et du lendemain s'il manque ; les modifications suivantes suivent la
  règle des playlists (J+2) — why : le Directeur veut écouter vite — cost if wrong : un lot de plus généré le premier
  jour.
- Ruling : durée cible par défaut 3 600 s (une heure), part de musique 0,95, adresse « tu » — why : écoute d'enfant dans la journée,
  plus courte que les lots de 3 h — cost if wrong : un réglage du programme.

### 2. Sources et choix des titres

- **Catalogue** (`serveur/enfants_catalogue.json`) : chaque album de la liste validée avec `genre` (`histoires` |
  `chansons`), `serie` (Petit Ours Brun, P'tit Loup…), `statut` `sur` (coché par défaut) ou `propose` (décoché par
  défaut : bandes originales, berceuses, yoga, qualité variable), `saison` (`noel` : actif du 1er décembre au 6 janvier
  seulement), `suite` (album d'une seule histoire découpée en pistes).
- **Recherche de nouveaux albums** (« seulement les sûrs ») : un outil vérifie chaque identifiant (album existant,
  jouable en France, aucune piste explicite) et cherche d'autres albums par série et artiste connus ; il ne classe
  `sur` qu'un album dont l'artiste est exactement un artiste de la liste sûre ET sans aucune piste explicite ; tout le
  reste va en `propose`. Les nouveaux sont marqués `nouveau` dans l'app.
- **Sources de l'utilisateur** : lien Spotify collé dans l'app. Album : résolu par le service (jeton d'application,
  `GET /albums/{id}/tracks?market=FR`). Playlist : lue **par le téléphone** avec le jeton de l'utilisateur (le jeton
  d'application ne lit probablement plus les playlists d'autrui en mode développement : vérifié par la sonde de la
  tâche 1), puis envoyée au service (métadonnées minimales : uri, titre, artiste, durée, explicite ; 500 pistes au
  plus). L'utilisateur dit si c'est « histoires » ou « chansons » (playlist : chansons par défaut).
- **Filtre explicite** (défaut : actif) : une piste explicite, ou dont l'indicateur manque, est écartée. Désactivé, il
  ne laisse passer l'explicite que dans les sources ajoutées par l'utilisateur (le catalogue n'en a pas).
- **Histoires « rapides », pas de livre audio** : une piste-histoire est gardée de 40 s à 480 s ; les plus courtes
  passent d'abord (tirage pondéré vers le tiers le plus court) ; un album `suite` n'est gardé que s'il fait au plus
  3 pistes et 900 s (alors une seule histoire de plusieurs pistes) ; les pistes écartées sont comptées et affichées.
- **Rotation** : une histoire ne revient pas avant 14 jours, une chanson pas avant 3 jours, jamais deux fois dans un
  lot ; à court, la moins récemment entendue repasse (jamais d'impasse, motif journalisé). Chanson : on tire d'abord une
  source (chaque source pèse autant), puis une piste.
- Ruling : une histoire + deux chansons par série — why : alternance simple, une histoire toutes les 8 minutes environ
  — cost if wrong : une constante (`CHANSONS_PAR_SERIE`).
- Ruling : historique propre aux enfants, pas le registre de la semaine des lots adultes — why : les règles de décote
  adultes (artistes aimés, plafond) n'ont pas de sens ici et ne doivent pas bouger — cost if wrong : aucun.
- Ruling : le bouton « J'aime » est caché sur les titres `histoire` et `chanson` — why : un like part dans la
  bibliothèque Spotify du Directeur et nourrirait ses lots adultes (goûts) — cost if wrong : il ne peut pas aimer une
  chanson pour enfants depuis la radio.

### 3. Intermèdes enfantins

- **Charte enfants** (`serveur/charte_enfants.py`) : public 3 à 6 ans (Ruling — why : « type Petit Ours Brun » vise cet
  âge — cost if wrong : consigne à réécrire), tutoiement, phrases de 12 mots au plus demandées (le code refuse au-delà
  de 15), 15 à 70
  mots par intermède, vocabulaire simple, ton doux et joyeux ; formats tournants : petite histoire avec le personnage du
  jour (inventé, jamais un personnage d'éditeur), devinette, comptine rimée, « on bouge » (tape dans tes mains), « le
  savais-tu » sur un animal sans chiffre. Interdits : actualité, sport, FM_Stats, marques, chiffres et dates, mort,
  violence, peur forte, sujets d'adultes, vouvoiement.
- **Un seul appel au moteur par lot** : il rend le « fil du jour » (personnage et petit univers, jamais repris dans les
  30 jours) et un intermède par série. Chaque intermède est vérifié par le code (longueur, phrases, mots interdits,
  chiffres, « vous ») ; refusé : remplacé par un intermède écrit d'avance (liste tournante), jamais de blocage.
- **L'IA ne reçoit rien de Spotify** : l'annonce du titre (« Et maintenant, une histoire : … ») est ajoutée par le code
  après l'intermède, d'après des modèles écrits.
- Accueil (premier intermède) et conclusion (« C'est fini pour aujourd'hui… ») d'après des modèles ; dernier titre :
  une chanson du catalogue (jamais un titre aimé du Directeur).
- Illustration du lot : motif « livre d'images » propre au type, sans les titres des pistes (pas de personnage d'éditeur
  à l'image).
- Ruling : modèles d'annonce écrits plutôt que l'IA — why : règle « rien de Spotify n'alimente une IA » et coût — cost
  if wrong : intermèdes un peu moins liés à l'histoire qui suit.

### 4. Voix « d'enfant »

- Ce que le moteur sait faire **aujourd'hui** : une voix Qwen3 (prédéfinie ou profil de voix) **transposée vers
  l'aigu** par ffmpeg après la synthèse (réglage `hauteur` en demi-tons, de -4 à +6, appliqué après la vitesse ; absent
  ou 0 : rien ne change, ni l'audio ni l'empreinte des segments existants).
- Réglages de la playlist : `voix` (identifiant `qwen3:<nom>` ou `profil:<id>`) et `hauteur`. Défaut :
  `qwen3:vivian`, +3 demi-tons, vitesse 1,0. L'échantillon d'écoute (`POST /voix/echantillon`) accepte `hauteur`
  pour choisir à l'oreille dans l'app.
- Repli : comme pour Julien, une voix remplacée par Pocket n'est jamais gardée (série gardée sans audio, refaite).
- Ruling : `qwen3:vivian` +3 par défaut — why : voix féminine claire, la transposition modérée évite l'effet « dessin
  animé » — cost if wrong : un choix dans l'app après écoute (recette).
- **Dépendance signalée (projet voisin Voix_Essai, non inventée ici)** : une vraie voix d'enfant demanderait un modèle
  qui suit une description de voix (famille Qwen3 « VoiceDesign », plus gros que la 0.6B) ou une référence enregistrée.
  Le clonage d'une voix réelle d'enfant passe par les profils de voix existants avec l'accord du parent ; c'est un choix
  du Directeur (donnée biométrique d'un mineur), pas un défaut.

### 5. Application

- **Programmes > Playlists** : une tuile « Playlist enfants » (« Créer » si absente, sinon carte comme les autres :
  activer, durée, nom). Son formulaire remplace l'étape « Origine » par l'étape **Enfants** : sources (sûres cochées,
  proposées décochées, saisonnières, ajoutées ; cases à cocher ; « nouveau »), « Ajouter une playlist ou un album »
  (coller un lien), interrupteur « Exclure les titres explicites » (actif), voix et hauteur avec « Écouter ».
- **Playlists** (onglet) : pastille de rubrique « Enfants » ; le lot enfants se lit comme les autres ; pas de cœur sur
  ses titres.
- Messages en français, sans code brut ; une source illisible dit pourquoi (playlist d'un autre compte, lien invalide).

### 6. Non-régression

- Sans programme `enfants` : instantanés existants identiques (`tests/instantane_genres.json`,
  `tests/instantane_comptes.json`), mêmes types attendus par le planificateur et la vue « Générations ».
- La station 24/24 ignore les lots `enfants` ; les lots adultes n'utilisent jamais une source enfants ; l'historique
  et le registre de la semaine adultes ne reçoivent aucun titre enfants.
- Réglage `hauteur` absent : empreintes des segments et audio identiques.

## Contraintes

- Tests **au serveur seulement** ; fonctionnalité « terminée » seulement après la recette avec les vraies données
  (vraie recherche Spotify, vrais albums, un vrai lot enfants écouté par le Directeur) ; sinon « non fait ».
- Aucun identifiant réel (clé, jeton, IP, hôte) dans les fichiers ; les identifiants d'albums Spotify sont publics.
- Politique Spotify : métadonnées minimales seulement, aucune donnée Spotify vers une IA.
- Ne pas modifier la conception ni les plans des comptes (étape 2 en cours de rédaction en parallèle) ; les nouvelles
  routes suivent la convention des routes de données (`_routes`), que l'étape 2 rendra « par compte ».

## Laissé au constructeur

Libellés exacts, mise en page, liste des intermèdes écrits d'avance (au moins 12), liste des mots interdits (au moins
celle du plan), noms internes non fixés par le plan.
