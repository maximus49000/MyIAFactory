# Administration des programmes (émissions et playlists) — conception

Projet : Emission_Trajet (service `C:\Users\maxim\Downloads\Emission_Trajet`, port 18003) et son application Flutter
(`C:\Users\maxim\Downloads\Emission_Trajet_APK`). Rédigé le 2026-12-09 d'après la conversation avec le Directeur.

## Intention

Le Directeur veut piloter lui-même, depuis un onglet « Programmes » de l'application, ce que la radio fabrique chaque
jour : créer, modifier et supprimer des **émissions** et des **playlists**, sans toucher au code ni à des fichiers. Les
voix de l'émission (celles que le Directeur crée) vivent dans le même onglet et se réutilisent d'un programme à l'autre.

Pourquoi : aujourd'hui les émissions (matin, soir, week-end) et les trois lots de musique (Le Fil Rouge, Terra Incognita,
Carte Blanche) sont figés dans des profils et des réglages globaux. Chaque évolution passe par moi (Claude) et par un
déploiement.

## Objectifs

1. Un onglet **Programmes** dans l'application : liste des programmes, création, modification, suppression.
2. Au départ de la création, le Directeur choisit **Playlist** ou **Émission** ; le formulaire affiché est propre au type.
3. Des **préférences de genre** par programme : genres voulus avec un pourcentage de présence, genres refusés (aucun
   titre de ces genres).
4. Les **voix** regroupées dans l'onglet : créer une voix, la réutiliser dans plusieurs programmes.
5. Une modification ne touche **jamais** un programme déjà fabriqué : elle s'applique à la génération du lendemain.
6. L'ordre de génération actuel est conservé (voir « Ordre de génération »).
7. Une interface simple et soignée : pas de longues listes (voir « Interface »).
8. **Prochaine diffusion** : dans les listes de départ (onglets Émissions et Playlists), chaque émission et chaque
   podcast affiche la date et l'heure de sa prochaine diffusion (voir « Prochaine diffusion »).

## Non-objectifs

- Ne pas refondre la fabrication de l'audio (voix, habillage, écriture des textes) : seuls les réglages d'entrée changent.
- Ne pas écrire dans le compte Spotify du Directeur (aucun like ajouté ni retiré).
- Ne pas régénérer ce qui est déjà produit quand un réglage change.
- Pas de gestion multi-utilisateurs : un seul Directeur.

## Anti-objectifs (échec même si « ça marche »)

- Un genre refusé qui passe dans un programme sans que personne ne le dise.
- Une modification qui change une émission déjà préparée ou en cours.
- Une interface qui montre en bloc le catalogue complet des genres.
- La liste des artistes aimés envoyée à l'IA (règle existante, inchangée).

## Ce qui existe déjà (vérifié dans le code)

- Réglages des émissions : `PUT/GET /reglages`, `emissions` de 1 à 4, une par profil (`matin`, `soir`, `weekend_jour`,
  `weekend_nuit`), avec `periode`, `jours`, `duree_cible_s`, `ton`, `chroniqueurs`, `profil` ; `part_musique` global
  (`serveur/reglages.py`, `docs/api.md`).
- Le profil porte la charte : équipe de chroniqueurs (nom, caractère, voix), rubriques, habillage, énergie
  (`profils/maxime.json`, `serveur/charte.py`).
- Lots (playlists) : trois types `classiques` (titres likés), `decouverte`, `thematique` ; réglages communs
  `lots.duree_cible_s`, `plafond_artiste`, `activee`, etc. ; planificateur `serveur/planificateur.py`, génération
  `serveur/lots.py`, `serveur/generation_lots.py`.
- Voix : catalogue de 27 voix Pocket, profils de voix du Directeur (création, essai, validation, suppression,
  `serveur/profils_voix.py`, routes `/voix/profils`) ; écrans de l'application `mes_voix_ecran`, `creer_voix_ecran`,
  `voix_emissions_ecran`.
- Genres : déduits de tes artistes par le modèle de langage (Spotify refuse la lecture des genres, 403 en mode
  développement), corrigeables ; `serveur/genres_gouts.py`, routes `/gouts/genres`.

## Approches envisagées

- **A. Habillage seul** : l'onglet écrit dans les réglages existants. Rapide, mais impossible de créer ou supprimer une
  émission (4 profils fixes).
- **B. Refonte du moteur** autour d'un registre de programmes. Liberté totale tout de suite, mais environ 2 600 lignes de
  préparation et de lots touchées : risque de casser l'existant.
- **C. Deux étapes (choisie par le Directeur)** : d'abord le registre et l'onglet complet pilotant l'existant, puis la
  création de programmes nouveaux. Le moteur n'est généralisé qu'une fois, avec le registre en place.

Genres : (1) consigne seule au modèle ; (2) consigne + vérification après coup ; (3) catalogue fermé de genres.
Choisi : le catalogue fermé (3) alimente l'interface, et la vérification après coup (2) garantit au mieux les
exclusions. Le Directeur a proposé de bâtir le catalogue en ajoutant puis retirant des likes Spotify : écarté d'un
commun accord (la moulinette ne lit pas Spotify, elle déduit les genres des noms d'artistes ; et des cœurs temporaires
fausseraient les lots « classiques »).

## Modèle de programme

Un **programme** est stocké dans un registre `programmes.json` (écriture atomique, comme les autres fichiers du service).

Champs communs :
- `id` (court, non réutilisé après suppression), `nom`, `type` (`playlist` | `emission`), `actif`.
- `horaire` : heure de disponibilité (playlist) ou `periode` début/fin (émission) ; `jours` (lun…dim).
- `duree_cible_s`.
- `part_musique` (0 à 1). Règle : au-dessus de **0,75**, le programme est une **playlist** ; en dessous, une
  **émission**. Le type est choisi à la création ; l'application refuse une valeur incohérente avec le type
  (playlist < 0,75 ou émission > 0,75) avec un message clair.
- `genres_voulus` : liste de `{genre, pct}` ; `genres_refuses` : liste de genres ; genres pris dans le catalogue fermé.
- `version` et `effectif_a_partir_du` (jour) : voir « Prise d'effet ».

Propre à la **playlist** :
- `origine` : `likes` (mes likes), `decouvertes` (selon mes goûts), `thematique` (titres répondant à une thématique, avec
  ou sans lien entre eux : option `lien`).
- `thematique` : `mode` = `fixe` (même thématique chaque jour, texte libre) ou `par_jour` (une thématique choisie par le
  service chaque jour).

Propre à l'**émission** :
- `ton`, `contenus` (jeux, anecdotes, vulgarisation, éphéméride, culture pop, sport, etc., depuis la liste des rubriques
  existantes), `nb_voix` et `voix` (une voix par intervenant, du catalogue ou des voix du Directeur).

Reprise des programmes actuels : l'étape 1 crée un programme par émission en place (matin, soir, week-end jour) et par
lot en place (classiques, découverte, thématique), avec leurs valeurs actuelles, de sorte que rien ne change tant que
le Directeur ne modifie rien.

## Prise d'effet

Chaque modification crée une nouvelle `version` avec `effectif_a_partir_du` = lendemain (jour de Paris). La préparation
d'un jour J lit la version effective à J. Une émission ou un lot déjà préparé, en cours ou terminé n'est jamais retouché ;
l'application affiche « s'appliquera à partir du <jour> ». La suppression suit la même règle (le programme disparaît à
partir du lendemain ; ses fabrications passées restent écoutables).

## Prochaine diffusion (demande du Directeur, 2026-12-09)

Chaque programme actif affiche, dans les listes de départ, « Prochaine : jeudi 10 décembre à 06:45 ».
- Émission : le prochain jour de `jours` (aujourd'hui compris si l'heure de début n'est pas passée) à `periode.debut`,
  heure de Paris. Pendant sa plage (début à fin) : « En cours ».
- Playlist (podcast) : le prochain jour de `jours` à `horaire.disponible` (00:00 aujourd'hui, les podcasts étant prêts à
  minuit). Une fois disponible dans la journée : « Disponible depuis 00:00 ».
- Programme désactivé : « Désactivé », sans date. Programme sans jour : pas de ligne.
- Calculé par le service (`prochaine_diffusion` dans `GET /programmes`, avec le fuseau de Paris) pour que l'application et
  le service ne divergent jamais ; l'application ne fait que formater. Affiché aussi sur les cartes de l'onglet
  Programmes. Une modification d'horaire met la date à jour pour les jours qui ne sont pas encore générés.

## Zone « Générations » (demande du Directeur, 2026-12-09)

Le bandeau « À venir » des onglets Émissions et Playlists est **cliquable**. Au clic, il ouvre une vue « Générations »
qui montre l'état des générations attendues et leur ordre. Elle **remplace** la section « Construction de la journée »
des Réglages (retirée de là) et couvre désormais les podcasts (lots) en plus du matin et du soir.

UX (priorité du Directeur : simple, lisible, jolie, sans jargon) :
- **Bandeau fermé** : une ligne de résumé, par exemple « Prochaine : Matin jeudi 10 déc. à 06:45 · 1 génération en cours »,
  avec un petit anneau de progression quand quelque chose se fabrique ; rien de plus.
- **Vue ouverte** : une frise verticale dans l'ordre réel de génération (podcasts, puis matin, puis soir), une ligne par
  génération attendue : pastille d'état (✓ prête, anneau avec % en cours, horloge en attente, triangle si partielle ou en
  échec), nom du programme, jour cible, « Prête à minuit » / « Fin estimée 08h42 » / « Échéance 18h00 ». Une seule phrase
  en français quand quelque chose coince (« En attente : l'abonnement a atteint 80 % », « Partielle : 5 titres manquent »),
  jamais un code technique.
- **Détail au toucher d'une ligne** : segment en cours et son avancement, durée prête sur durée visée, heure de la
  dernière mise à jour ; le risque de ne pas finir à l'échéance en clair.
- Gros éléments tactiles, couleurs sobres (une couleur par état, lisible en clair et en sombre), pas de tableau, pas de
  liste dense ; la vue se rafraîchit seule pendant qu'elle est ouverte et se ferme d'un geste vers le bas.
- Esquisse :
```
 À venir ─────────────────────────────  ⌄
 ● Podcasts (3)   Prêts depuis minuit      ✓
 │
 ◔ Matin · jeudi 10    62 %  fin ~08h42
 │      Fabrication des voix
 │
 ○ Soir · jeudi 10     en attente · 18h00
```
- Données : `GET /generations` (jeton) rend la liste ordonnée `[{programme, nom, type, jour_cible, etat
  (attente|en_cours|prete|partielle|echec), pourcentage, fin_prevue, echeance, raison, segment_en_cours}]`, construite
  par le service depuis l'avancement des émissions (`avancements`) et l'état des lots (`planificateur.json`), pour ne
  pas dupliquer la logique dans l'application.

## Ordre de génération (inchangé)

Les playlists (podcasts, disponibles dès minuit) d'abord, puis l'émission du matin, puis celle du soir. Un programme
nouveau s'insère selon son heure de disponibilité : dans l'ordre des échéances, comme aujourd'hui.

## Catalogue des genres

- Constitué une fois, depuis des classifications publiques de genres trouvées sur internet : environ une douzaine de
  **familles** (Rock, Pop, Électro, Hip-hop, Jazz, Chanson française, Métal, Reggae, Musiques du monde, Soul/R&B,
  Blues, Folk/Country, Classique, Bande originale…) et leurs **sous-genres**, avec **un titre représentatif par genre**
  (pour l'écoute d'échantillon).
- Les genres voisins sont obtenus en passant ce catalogue dans la moulinette de genres existante (noms d'artistes
  seulement, aucune donnée du Directeur). Rien n'est écrit dans Spotify.
- Catalogue fixe, versionné dans le dépôt ; une mise à jour est une décision humaine.

## Poids des genres dans tes likes (demande du Directeur, 2026-12-09)

Dans le sélecteur de genres, chaque famille et chaque sous-genre affiche son **poids dans la liste de likes Spotify**
(« Rock 31 % », « Post-punk 4 % »), pour que le Directeur voie d'un coup d'œil ce qu'il aime avant de vouloir ou de
refuser un genre.
- Calcul côté service : la part de chaque genre du catalogue dans les likes (somme des feuilles = 100 %, famille = somme
  de ses sous-genres). Il réutilise la moulinette de genres existante (`serveur/genres_gouts.py`), qui n'envoie au modèle
  que des noms d'artistes et leurs poids, comme aujourd'hui, mais cette fois **contrainte au vocabulaire du catalogue**
  (chaque artiste est rattaché à un ou deux genres du catalogue). Aucun nom d'artiste ne sort du service ni ne
  s'affiche ; seuls des pourcentages sont exposés.
- Stocké avec la date de calcul ; recalculé quand les likes changent ou à la demande ; exposé dans
  `GET /genres/catalogue` (`poids` 0 à 1, `calcule_le`). Un genre absent des likes affiche « 0 % » discret (jamais
  masqué : le Directeur peut vouloir en découvrir).
- Précision assumée : c'est un classement par le modèle à partir de noms d'artistes, pas une donnée Spotify (Spotify
  refuse les genres). Les pourcentages sont indicatifs et l'application l'écrit (« estimé »).
- Affichage : sur chaque pastille, un pourcentage et une fine barre ; les familles sont triées par poids décroissant
  par défaut.

## Préférences de genre à la génération

- Consigne de choix des morceaux : les genres voulus avec leur part, les genres refusés.
- **Vérification après coup** : une fois la série construite, le modèle classe chaque titre retenu (noms d'artistes et de
  titres seulement). Un titre d'un genre refusé est remplacé. La part du genre voulu est mesurée et la série complétée
  jusqu'à la cible, à quelques points près. **En cas de doute, le titre est écarté.**
- Limite assumée : c'est une classification par le modèle, pas une donnée certaine. Elle réduit les erreurs sans les
  supprimer à 100 %. Un titre d'un genre refusé repéré a posteriori est signalé dans l'application.
- Coût : un appel de plus par série, dans l'abonnement.
- Priorité entre règles : un genre refusé l'emporte sur tout (genre voulu, goûts, thématique). Si les règles rendent la
  série impossible, le programme se complète dans la mesure du possible et le dit (aucun blocage silencieux).

## Interface (application)

Principe : simple et joli, jamais de liste à la Prévert.

- Onglet **Programmes** : cartes (une par programme) avec nom, type, horaire, une ligne de résumé (« 3 h · 30 % rock ·
  sans métal »). Un bouton « + » ouvre le choix **Playlist** / **Émission**.
- Formulaire par étapes courtes (une idée par écran) plutôt qu'un long formulaire : identité et horaire ; musique
  (origine, thématique, part de musique) ; genres ; pour une émission : contenus, ton, voix.
- **Genres** : une dizaine de grosses pastilles de familles ; un appui ouvre les sous-genres sous forme de pastilles.
  Chaque pastille a trois états qui changent à chaque appui : neutre, voulu, refusé. Un curseur de pourcentage
  n'apparaît que sur un genre voulu. Un résumé en haut (« 30 % rock · sans métal »). Écoute d'un échantillon par appui
  long.
- **Voix** : section « Voix » de l'onglet (mes voix, créer une voix, voix du catalogue), choisies dans les programmes par
  nom, avec écoute d'un échantillon.
- Un programme modifié affiche « s'appliquera à partir de demain » ; un programme supprimé demande confirmation.

## Découpage

**Étape 1 — registre et onglet complet sur l'existant.** Registre `programmes.json` et routes (`GET/POST/PUT/DELETE
/programmes`), prise d'effet au lendemain, reprise des programmes actuels, catalogue de genres et vérification des
genres, onglet de l'application (cartes, formulaires playlist et émission, genres, voix). Les programmes pilotent les
réglages et le planificateur actuels : un programme-émission réglé sur l'un des profils existants, un programme-playlist
sur l'un des trois types de lots.

**Étape 2 — programmes nouveaux.** Création et suppression de programmes qui n'existent pas aujourd'hui : chaque
émission reçoit son propre profil (équipe, rubriques, habillage) au lieu des 4 profils fixes ; les playlists
deviennent des programmes indépendants (nombre et types libres). Généralisation du planificateur au registre.

## Décisions complémentaires (calls de Claude après relecture du constructeur ; à corriger si besoin)

1. **Création et suppression en étape 1.** L'onglet de l'étape 1 permet de **modifier, activer et désactiver** les six
   programmes repris. Les boutons « + » et « Supprimer » n'apparaissent qu'à l'étape 2 (ils ne seraient qu'un habillage
   sur des profils et des types de lots fixes). `weekend_nuit` n'est pas repris : le profil de départ ne le porte plus,
   les lots l'ont remplacé.
2. **Source de vérité.** `programmes.json` fait foi pour les émissions, les lots et `part_musique` par programme. Un
   résolveur calcule, pour chaque jour cible, les valeurs que le planificateur et la préparation lisent aujourd'hui ;
   `GET/PUT /reglages` reste accepté pour tout le reste et se comporte en vue de compatibilité (aucun client existant ne
   casse). Le planificateur n'est touché en étape 1 que par ce résolveur.
3. **Prise d'effet.** Une modification s'applique à la **première journée cible dont la préparation n'a pas commencé**.
   Les émissions du jour J+1 se préparent le soir de J (à partir de 17:00) et les lots de J+2 le jour J : une
   modification faite avant ces moments vaut pour ce J+1 ou J+2, faite après elle vaut pour le suivant. L'application
   affiche toujours le jour exact (« s'appliquera à partir du jeudi 10 décembre »). Une suppression et une
   modification d'un programme en cours de fabrication suivent la même règle.
4. **Part de musique des playlists.** `part_musique` est un réglage d'émission (0 à 0,75). Une playlist a une part
   comprise entre 0,75 et 1 : les trois lots actuels sont repris à leur part mesurée (musique / durée totale, de l'ordre
   de 0,9 : capsules parlées courtes de Julien entre les séries). Le réglage global n'influence plus les playlists.
5. **Échantillons des genres.** Le titre représentatif de chaque genre est cherché par la recherche Spotify (permise en
   mode développement) et conservé avec son URI. L'écoute se fait avec le lecteur Spotify déjà intégré à l'application
   (une vingtaine de secondes). Un genre sans titre trouvé s'affiche sans échantillon.
6. **Genres et sources limitées.** Pour une playlist « likes », le choix est limité aux titres likés : si un genre
   voulu ou refusé rend la série impossible, elle est complétée au mieux et **l'écart est écrit sur la carte du
   programme** (« complète à 82 %, aucun titre jazz parmi les likes ») et au journal. Le catalogue fermé est le
   vocabulaire des préférences de programme ; les genres déduits des goûts (`genres_gouts`) restent tels quels et sont
   rapprochés du catalogue par la moulinette (genres voisins).
7. **Voix.** La liste de voix du programme fait foi ; elle s'écrit dans `chroniqueurs[].voix` du profil qu'utilise
   l'émission (mécanisme existant), et l'écran « Voix des émissions » actuel est remplacé par la section Voix de
   l'onglet. Le nombre de voix détermine le nombre de chroniqueurs.

8. **Nom écrit sur l'illustration (règle du Directeur, 2026-12-09).** Le Directeur accepte que le nom du podcast soit
   écrit sur sa pochette (comme « Le Fil Rouge »), à condition que ce nom soit **le même à toutes les générations**.
   Règle : tout nom écrit sur une illustration est le **nom fixe du programme** (champ `nom` du registre), jamais un
   titre qui varie. Conséquences : (a) la pochette d'un lot thématique porte « Carte Blanche » seulement, le thème du jour
   reste un sous-titre dans l'application et n'est pas écrit sur l'image ; (b) la pochette d'une émission porte le nom du
   programme (par exemple « Debout les guirlandes » devient le titre de l'épisode, pas le texte de l'image) ; le titre du
   jour sert de sujet à l'image, avec la consigne de ne rien écrire d'autre que le nom du programme ; (c) un nom de
   programme modifié s'applique à partir de la prochaine génération non commencée, les pochettes déjà faites gardent
   l'ancien. Un test vérifie que le prompt d'illustration contient le nom fixe et jamais le thème ni le titre du jour.

## Contraintes

- Tests au serveur, jamais au poste (règle permanente). Recette de bout en bout avec les vraies données avant de dire
  « terminé » ; sinon « non fait ».
- Aucun secret, IP ou clé dans le dépôt. Le service garde ses limites de conteneur ; le logiciel d'images et FM_Stats
  restent prioritaires (aucune charge nouvelle significative).
- Déploiement du service : sans coupure d'une génération en cours (déployer entre deux segments).
- La liste des artistes aimés n'est jamais envoyée à l'IA.

## Laissé au constructeur

- Format exact des routes et des fichiers, découpage des modules, nombre de familles du catalogue.
- Choix de la source publique du catalogue de genres (à documenter), et du titre représentatif de chaque genre.
- Détails de mise en page de l'application, tant que les principes d'interface ci-dessus sont tenus.
- Migration des réglages actuels vers le registre.

## À éprouver en réel (non fait à ce stade)

Recette avec les vraies données : un programme modifié le jour J, sa génération effective le lendemain ; un genre refusé
vérifié sur une vraie série ; écoute sur le téléphone.
