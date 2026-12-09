# Administration des programmes — étape 1 : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un onglet « Programmes » dans l'application permet de modifier, activer et désactiver les six programmes actuels (matin, soir, week-end jour ; classiques, découverte, thématique), avec préférences de genre, voix et nom fixe, chaque modification s'appliquant à la première génération non commencée.

**Architecture:** Un registre `programmes.json` versionné (service Emission_Trajet) devient la source de vérité des réglages par programme ; un résolveur calcule pour un jour cible les `Reglages` que le planificateur et la préparation lisent déjà (aucun autre changement dans le moteur). Un catalogue fermé de genres et une vérification après coup des titres appliquent les préférences de genre. L'application Flutter ajoute l'écran Programmes (cartes, formulaires par étapes, sélecteur de genres à pastilles, section Voix).

**Tech Stack:** Python 3.12 (service, `unittest`, tests lancés au serveur par `py -3.12 lancer.py serveur-tests --dossier <Emission_Trajet> --serveur -- python -m unittest <module>`), Flutter/Dart (`flutter test` au serveur, jamais au poste).

**Spec:** `docs/superpowers/specs/2026-12-09-administration-des-programmes-design.md` (le lire avec ce plan : les décisions 1 à 8 de « Décisions complémentaires » font foi).

## Global Constraints

- Tests toujours au serveur, jamais au poste ; recette de bout en bout avec les vraies données avant de dire « terminé », sinon « non fait ».
- Une modification ne touche jamais un programme déjà fabriqué ni en cours : elle vaut pour **la première journée cible dont la préparation n'a pas commencé** (émissions de J+1 : préparées le soir de J à partir de `preparation.heure_debut`, 17:00 par défaut ; lots de J+2 : le jour J).
- **Non-régression absolue (demande du Directeur, 2026-12-09) : la migration des émissions et des lots actuels vers les programmes ne change RIEN au contenu généré.** Avec un `programmes.json` issu de la reprise et sans aucune modification, le planificateur et la préparation reçoivent exactement les mêmes entrées qu'aujourd'hui : mêmes `Reglages`, même charte (`charte_empreinte`), même plan, mêmes consignes et prompts envoyés au modèle d'écriture et au modèle de choix des morceaux (`_empreinte_choix`), mêmes noms et durées de lots. Un test d'équivalence comparant les entrées de génération avant et après reprise est obligatoire (tâches 2 et 6) ; toute différence est un défaut bloquant, pas un écart toléré.
- Ordre de génération inchangé : lots (podcasts, disponibles à minuit), puis matin, puis soir.
- Aucun like Spotify ajouté ou retiré ; la liste des artistes aimés n'est jamais envoyée à l'IA.
- Un genre refusé l'emporte sur tout ; en cas de doute de la vérification, le titre est écarté ; une série impossible est complétée au mieux et l'écart est écrit sur la carte du programme et au journal.
- Part de musique : émission 0 à 0,75 ; playlist 0,75 à 1 (valeur incohérente avec le type refusée avec un message en français).
- Tout nom écrit sur une illustration est le nom fixe du programme, jamais le thème ni le titre du jour (déjà appliqué dans `serveur/illustrations.py`, commit `7d8cd4b`).
- Aucun secret, IP ou clé dans le dépôt ; limites de conteneur et logiciel d'images inchangés (FM_Stats prioritaire) ; déployer entre deux générations d'illustration ou de segment (un redéploiement coupe ce qui est en cours).
- Interface : simple et soignée, jamais le catalogue complet des genres d'un seul bloc ; textes en français.

## Review Focus

- Modification faite pendant la préparation d'un jour : la version appliquée est celle de la journée cible, jamais une version à moitié (test avec une horloge simulée juste avant et juste après `heure_debut`).
- `programmes.json` absent ou abîmé : le service retombe sur le comportement actuel (réglages seuls), le dit au journal et ne bloque aucune génération.
- Genres : même titre classé « refusé » sous deux graphies (« Metal », « métal ») ; catalogue sans titre représentatif ; refus de tous les genres des likes (série vide : message clair, pas de boucle infinie).
- Nom du programme avec guillemets ou caractères exotiques écrit dans un prompt d'image.
- Application hors ligne ou service en erreur à l'enregistrement : le formulaire garde la saisie et dit pourquoi.

---

### Task 1: Registre des programmes (modèle, validation, versions, prise d'effet)

**Files:**
- Create: `serveur/programmes.py`
- Test: `tests/test_programmes.py`

**Interfaces:**
- Produces:
  - `class ProgrammeInvalide(ValueError)` (message en français).
  - `valider_programme(corps: dict, type_attendu: str | None = None) -> dict` : normalise et valide un programme (champs de la spec : `id`, `nom`, `type` `playlist|emission`, `actif`, `jours` (parmi `lun`..`dim`), `horaire` (playlist : `{"disponible": "00:00"}` ; émission : `{"debut","fin"}` HH:MM), `duree_cible_s` 300 à 21 600, `part_musique` (règle 0,75), `genres_voulus` `[{"genre","pct"}]` (somme des pct ≤ 100), `genres_refuses` `[str]` (un genre ne peut être à la fois voulu et refusé), playlist : `origine` `likes|decouvertes|thematique`, `lien` bool, `thematique` `{"mode": "fixe"|"par_jour", "texte": str}` ; émission : `ton`, `contenus` `[str]`, `nb_voix` 1 à 4, `voix` `[str]` de longueur `nb_voix`, `profil`).
  - `class RegistreProgrammes(donnees, maintenant=...)` : `liste(jour: date) -> list[dict]` (versions effectives au `jour`), `lire(id, jour=None) -> dict`, `enregistrer(id, corps) -> dict` (écrit une nouvelle version avec `effectif_a_partir_du` = `jour_effectif(maintenant())`), `jour_effectif(instant) -> date` (première journée cible dont la préparation n'a pas commencé : voir Global Constraints), `activer(id, actif: bool) -> dict`.
  - `prochaine_diffusion(programme: dict, instant: datetime) -> dict` : `{"etat": "a_venir"|"en_cours"|"disponible"|"desactive"|"aucune", "le": "AAAA-MM-JJTHH:MM"|null}` (heure de Paris ; règles de la spec « Prochaine diffusion »).
  - Fichier `<donnees>/programmes.json` : `{"programmes": {id: {"versions": [{"effectif_a_partir_du": "AAAA-MM-JJ", "contenu": {...}}]}}}`, écriture atomique comme `serveur/semaine.py` (fichier illisible isolé en `.corrompu-<horodatage>`, traité comme absent).

- [ ] **Step 1: Écrire les tests** `tests/test_programmes.py` : (a) `part_musique` 0,9 refusée pour une émission, 0,6 refusée pour une playlist, messages en français ; (b) genre voulu et refusé en même temps refusé ; somme des pct > 100 refusée ; (c) `enregistrer` avant `heure_debut` (horloge simulée 2026-12-09 16:59 Paris) donne `effectif_a_partir_du` = 2026-12-10, à 17:01 donne 2026-12-11 ; (d') `prochaine_diffusion` : matin lun-ven à 06:45, instant = jeudi 2026-12-10 07:00 → en cours ; à 08:31 → vendredi 11 à 06:45 ; vendredi 18:00 → lundi 14 à 06:45 ; playlist à minuit, instant jeudi 10:00 → `disponible` ; programme désactivé → `desactive` sans date ; changement d'heure d'hiver/été sans décalage ; (d) `lire(id, jour)` rend l'ancienne version avant la date d'effet et la nouvelle à partir de la date ; (e) fichier abîmé : `liste` rend `[]` et le fichier est isolé.
- [ ] **Step 2: Lancer au serveur et constater l'échec** : `... -- python -m unittest tests.test_programmes` → ModuleNotFoundError.
- [ ] **Step 3: Implémenter `serveur/programmes.py`** avec les signatures ci-dessus (heure de Paris par `serveur.cout.heure_paris`, comme `serveur/semaine.py`).
- [ ] **Step 4: Relancer** → tous passent.
- [ ] **Step 5: Commit** `git add serveur/programmes.py tests/test_programmes.py && git commit -m "feat: registre des programmes versionné"`.

### Task 2: Reprise des programmes actuels et résolveur vers `Reglages`

**Files:**
- Create: `serveur/programmes_reprise.py`
- Modify: `serveur/reglages.py` (`charger_reglages` applique le résolveur quand `programmes.json` existe)
- Test: `tests/test_programmes_reprise.py`

**Interfaces:**
- Consumes: `RegistreProgrammes`, `valider_programme` (Task 1) ; `Reglages`, `EmissionReglee`, `charger_reglages` existants.
- Produces:
  - `reprendre_existant(donnees) -> int` : crée les six programmes (matin, soir, weekend_jour depuis `reglages.emissions` ; classiques, decouverte, thematique depuis `reglages.lots_*` et `serveur.lots.NOMS_LOT`) avec leurs valeurs actuelles, `effectif_a_partir_du` = aujourd'hui ; idempotent (rend le nombre créé). `weekend_nuit` n'est pas repris. Part de musique des lots = part mesurée sur le dernier lot complet, plafonnée à [0,75 ; 1] (0,9 faute de mesure).
  - `appliquer_programmes(reglages: Reglages, registre: RegistreProgrammes, jour: date) -> Reglages` : remplace `emissions` (durée, période, ton, jours, nombre de chroniqueurs, `part_musique` par émission si présent), `lots_duree_cible_s`, désactive un lot ou une émission `actif=false` ; ne touche à aucun autre champ.
  - Pas de changement de comportement tant que `programmes.json` est absent ou que rien n'a été modifié : **test d'équivalence obligatoire** sur les vraies valeurs du profil `profils/maxime.json` et des réglages enregistrés (matin, soir, weekend_jour, lots) : `appliquer_programmes` rend des `Reglages` strictement égaux (`==`) à ceux de `charger_reglages` sans programmes, pour chaque jour de la semaine ; `Reglages.vers_json()` identique.

- [ ] **Step 1: Tests** : (a) équivalence : `appliquer_programmes` après `reprendre_existant` rend des `Reglages` égaux à l'entrée ; (b) programme `matin` modifié à 06:30 avec effet demain : `appliquer_programmes(r, reg, aujourd'hui)` garde 06:45, `(…, demain)` rend 06:30 ; (c) `actif=false` retire l'émission de `emissions_du_jour` ; (d) `reprendre_existant` deux fois ne crée rien la seconde fois.
- [ ] **Step 2: Lancer, constater l'échec.**
- [ ] **Step 3: Implémenter** ; dans `charger_reglages(donnees, jour=None)` : si `programmes.json` lisible, résoudre pour `jour` (défaut : aujourd'hui Paris). Les appelants de préparation passent le jour cible (`serveur/preparation.py` lignes ~564 ; `serveur/generation_lots.py` ~107 ; `serveur/planificateur.py`).
- [ ] **Step 4: Lancer `tests.test_programmes_reprise tests.test_reglages tests.test_lots_planification`** → verts.
- [ ] **Step 5: Commit.**

### Task 3: Routes `/programmes` et nom fixe

**Files:**
- Modify: `serveur/http.py` (routes), `docs/api.md` (section « Programmes »)
- Test: `tests/test_http_programmes.py`

**Interfaces:**
- Consumes: `RegistreProgrammes`, `reprendre_existant`.
- Produces (jeton comme les autres routes) :
  - `GET /programmes` → `{"jour": "AAAA-MM-JJ", "programmes": [programme + "version_effective", "prochaine_diffusion" (Task 1), "en_attente": {"effectif_a_partir_du", "contenu"} | null]}` ; au premier appel, `reprendre_existant` est exécuté.
  - `GET /programmes/<id>` ; `PUT /programmes/<id>` (corps = programme complet ; `400 {"erreur": "<français>"}` si invalide ; `200` avec `{"effectif_a_partir_du": ...}`) ; `PUT /programmes/<id>/actif` corps `{"actif": bool}`.
  - `POST` et `DELETE` répondent `501 {"erreur": "Création et suppression : étape 2"}`.
  - Le `nom` d'un programme est celui utilisé par `serveur/lots.py` (`nom_du_lot`) et par les prompts d'illustration (`prompt_lot` : nom fixe).

- [ ] **Step 1: Tests** (clients HTTP sur port libre, comme `tests/test_http_lots.py`) : liste après reprise = 6 programmes ; `PUT` valide → `effectif_a_partir_du` attendu ; `PUT` avec `part_musique` incohérente → 400 en français ; `PUT` sans jeton → 401 ; `POST` → 501 ; la génération d'un lot du lendemain avec un nom modifié porte ce nom, celle du jour garde l'ancien.
- [ ] **Step 2: Lancer, constater l'échec. Step 3: Implémenter** (suivre le style de `_reglages_put`). **Step 4: Relancer. Step 5: Commit.**

### Task 4: Catalogue fermé de genres

**Files:**
- Create: `outils/construire_catalogue_genres.py`, `serveur/genres_catalogue.json` (données versionnées), `serveur/genres_catalogue.py`
- Test: `tests/test_genres_catalogue.py`

**Interfaces:**
- Produces:
  - Fichier : `{"familles": [{"id","nom","genres": [{"id","nom","voisins": [id], "titre": {"uri","artiste","titre"} | null}]}]}` — environ une douzaine de familles (Rock, Pop, Électro, Hip-hop, Jazz, Chanson française, Métal, Reggae, Musiques du monde, Soul/R&B, Blues, Folk/Country, Classique, Bande originale) ; identifiants sans accents en minuscules.
  - `charger_catalogue() -> dict` ; `normaliser_genre(texte) -> str | None` (accents, casse, pluriels simples ; None si inconnu) ; `GET /genres/catalogue` (jeton) rend le fichier.
  - Script : lit une classification publique de genres (source à noter dans l'en-tête du fichier), cherche par la recherche Spotify un titre représentatif par genre (URI, sans écrire dans le compte), passe les noms dans la moulinette `serveur/genres_gouts.py` pour les voisins ; un genre sans titre trouvé a `titre: null`.

- [ ] **Step 1: Tests** : `normaliser_genre("Métal")`, `("metal")`, `("Metals")` rendent le même id ; inconnu → None ; chaque famille a au moins un genre ; ids uniques ; chaque `voisins` désigne un id existant.
- [ ] **Step 2: Constater l'échec. Step 3: Implémenter** module et route ; **exécuter le script au serveur** et vérifier le fichier à la main (pas de titre faux, pas d'artiste aimé).
- [ ] **Step 4: Relancer. Step 5: Commit** (le fichier de données est commité).

### Task 4b: Poids des genres du catalogue dans les likes

**Files:**
- Modify: `serveur/genres_catalogue.py`, `serveur/genres_gouts.py` (mode « vocabulaire fermé »), `serveur/http.py`, `docs/api.md`
- Test: `tests/test_genres_poids.py`

**Interfaces:**
- Consumes: catalogue (Task 4), likes/artistes pondérés déjà lus par `genres_gouts`, `ServiceGenres` (moteur d'écriture injecté, jamais d'appel réel en test).
- Produces: `calculer_poids(donnees, appeler) -> dict` `{"calcule_le", "etat": "pret"|"absent"|"echec", "genres": {id_genre: part 0..1}, "familles": {id_famille: part}}` (somme des feuilles = 1 quand `pret`) ; fichier `<donnees>/genres_poids.json` (écriture atomique, fichier abîmé isolé et traité comme absent) ; `GET /genres/catalogue` ajoute `poids` et `calcule_le` à chaque famille et genre (0 quand absent) ; `POST /genres/poids/recalculer` (202, en arrière-plan, une seule à la fois, comme `/gouts/genres/analyser`) ; recalcul automatique quand `PUT /gouts` change. Seuls des noms d'artistes et leurs poids vont au modèle, comme l'analyse actuelle ; aucun nom d'artiste n'est stocké dans le fichier de poids ni renvoyé.

- [ ] **Step 1: Tests** (moteur factice) : trois artistes aimés rattachés à « rock » et « pop » donnent des parts qui somment à 1 et des familles égales à la somme de leurs sous-genres ; un genre inconnu rendu par le modèle est ignoré ; sans likes `etat: "absent"` et tous les poids à 0 dans `GET /genres/catalogue` ; échec du modèle → `etat: "echec"` sans effacer le dernier calcul ; la réponse HTTP ne contient aucun nom d'artiste (chercher les noms de test dans la sortie JSON).
- [ ] **Step 2–5 : constater l'échec, implémenter, relancer, commit.**

### Task 5: Préférences de genre à la génération (consigne et vérification)

**Files:**
- Modify: `serveur/lots.py` (consigne et vérification pour les lots), `serveur/musique.py` (émissions), `serveur/generation_lots.py`
- Create: `serveur/verification_genres.py`
- Test: `tests/test_verification_genres.py`, `tests/test_lots_genres.py`

**Interfaces:**
- Consumes: programme résolu (`genres_voulus`, `genres_refuses`), `normaliser_genre`.
- Produces:
  - `classer_genres(appeler, titres: list[tuple[str, str]]) -> list[list[str]]` : un appel au moteur d'écriture (`appeler` injecté, jamais d'appel réel dans les tests) avec noms d'artistes et de titres seulement ; rend pour chaque titre les ids de genre du catalogue (liste vide = doute).
  - `filtrer_selon_preferences(titres, classes, voulus, refuses) -> (gardes, ecartes, parts)` : écarte tout titre classé dans un genre refusé **et tout titre douteux** ; `parts` = part mesurée de chaque genre voulu.
  - Les séries sont complétées jusqu'à la cible du genre voulu (à 5 points près) ou au mieux ; l'écart (« complète à 82 %, aucun titre jazz ») est écrit dans `lots/<id>/ecarts.json` et lu par `GET /programmes`.

- [ ] **Step 1: Tests** (moteur factice) : un titre classé « metal » avec « metal » refusé est écarté ; un titre douteux (liste vide) est écarté ; part de 30 % rock mesurée ; tous genres refusés → série vide, écart écrit, aucune boucle infinie (plafond de tentatives du repli existant).
- [ ] **Step 2–5 : constater l'échec, implémenter, relancer, commit.** Lancer ensuite `tests.test_lots_choix tests.test_lots_exclus tests.test_lots_blocage` : inchangés.

### Task 6: Planificateur et préparation lisent le résolveur

**Files:**
- Modify: `serveur/planificateur.py`, `serveur/preparation.py`, `serveur/generation_lots.py`
- Test: `tests/test_programmes_planification.py`

**Interfaces:**
- Consumes: `appliquer_programmes`, `RegistreProgrammes.jour_effectif`.
- Produces: la préparation du jour `J` utilise les versions effectives à `J` ; un lot ou une émission déjà préparé n'est jamais retouché ; un programme `actif=false` n'est pas généré.

- [ ] **Step 0 (non-régression) :** test dans `tests/test_programmes_planification.py` : avec un moteur d'écriture factice qui enregistre les consignes reçues, préparer un jour une fois avec les réglages seuls et une fois avec `programmes.json` issu de `reprendre_existant` ; les consignes enregistrées, le plan, `charte_empreinte` et `_empreinte_choix` sont identiques octet pour octet ; idem pour la génération d'un lot (nom, durée cible, consigne, prompt d'illustration).
- [ ] **Step 1: Test de bout en bout du service (données factices)** : une modification faite à 16:59 vaut pour les émissions de J+1 (préparées à 17:00) ; faite à 17:01 vaut pour J+2 ; l'émission déjà préparée garde son manifeste (empreinte inchangée) ; l'ordre de génération reste lots → matin → soir.
- [ ] **Step 2–5 : constater l'échec, implémenter, relancer** avec `tests.test_lots_planification tests.test_preparation*`, **commit**.

### Task 6b: Route `GET /generations` (état et ordre des générations attendues)

**Files:**
- Create: `serveur/generations.py`
- Modify: `serveur/http.py`, `docs/api.md`
- Test: `tests/test_generations.py`

**Interfaces:**
- Consumes: avancements des émissions (`serveur/avancement.py`), état des lots (`planificateur.json`, `lots/<id>/ecarts.json`), `RegistreProgrammes`.
- Produces: `etat_des_generations(donnees, instant) -> list[dict]` et `GET /generations` (jeton) : liste ordonnée (podcasts, puis matin, puis soir, selon l'ordre de génération réel) d'éléments `{"programme", "nom", "type", "jour_cible", "etat": "attente"|"en_cours"|"prete"|"partielle"|"echec", "pourcentage", "fin_prevue", "echeance", "raison": str|null (une phrase en français), "segment_en_cours": str|null, "duree_prete_s", "duree_visee_s"}`.

- [ ] **Step 1: Tests** : après une préparation factice, l'ordre est podcasts → matin → soir ; un lot en attente d'abonnement (`lots-seuil`) donne `etat: "attente"` et une `raison` en français sans code ; une émission partielle donne `partielle` avec le nombre de titres manquants ; un jour sans rien rend `[]`.
- [ ] **Step 2–5 : constater l'échec, implémenter, relancer, commit.**

### Task 7: Application — client API et état

**Files (app `Emission_Trajet_APK`)**:
- Modify: `lib/api/client_api.dart`, `lib/api/modeles.dart`
- Create: `lib/etat/programmes.dart`
- Test: `test/api/programmes_test.dart`, `test/etat/programmes_test.dart`

**Interfaces:**
- Produces: `class Programme` (champs de la spec), `Future<List<Programme>> ClientApi.programmes()`, `Future<void> ClientApi.sauverProgramme(Programme)`, `Future<void> ClientApi.activerProgramme(String id, bool actif)`, `Future<Catalogue> ClientApi.cataloguesGenres()` ; `ProgrammesEtat` (ChangeNotifier : `charger()`, `modifier(Programme)`, `erreur`, `enAttente`).

- [ ] **Step 1: Tests** : analyse JSON d'un programme émission et d'une playlist ; `modifier` garde la saisie et expose `erreur` si le service répond 400 ou est injoignable.
- [ ] **Step 2–5 : constater l'échec, implémenter, relancer (au serveur), commit.**

### Task 8: Application — onglet Programmes (cartes et formulaires)

**Files:**
- Create: `lib/ecrans/programmes_ecran.dart`, `lib/ecrans/programme_formulaire.dart`, `lib/ecrans/genres_pastilles.dart`
- Modify: `lib/ecrans/coque.dart` (entrée de navigation « Programmes »), `lib/ecrans/reglages_ecran.dart` (la section « Mes genres » reste, lien vers Programmes)
- Test: `test/ecrans/programmes_test.dart`, `test/ecrans/genres_pastilles_test.dart`

**Interfaces:**
- Consumes: `ProgrammesEtat`, `Catalogue` (Task 7).
- Produces: écran liste de cartes (nom, type, horaire, **ligne « Prochaine : jeudi 10 décembre à 06:45 » (ou « En cours », « Disponible depuis 00:00 », « Désactivé »)**, résumé « 3 h · 30 % rock · sans métal », mention « s'appliquera à partir du <jour> » et écart de génération s'il y en a, interrupteur actif) ; formulaire en étapes courtes (identité et horaire ; musique : origine, thématique fixe ou par jour, part de musique ; genres ; émission : contenus, ton ; voix) ; `GenresPastilles(catalogue, voulus, refuses, onChange)` : familles en grosses pastilles, appui ouvre les sous-genres, chaque pastille affiche son poids dans les likes (« Rock 31 % » avec une fine barre ; mention « estimé »), les familles sont triées par poids décroissant ; trois états par appui (neutre → voulu → refusé), curseur de pourcentage seulement sur un genre voulu, résumé en haut, appui long = écoute du titre représentatif par le lecteur Spotify existant.

- [ ] **Step 1: Tests de widgets** : un bandeau « À venir » en tête des onglets Émissions et Playlists (`lib/ecrans/ecouter_ecran.dart`, `lib/ecrans/musique_ecran.dart`) affiche une ligne par programme actif avec `prochaine_diffusion` formatée en français (jour de la semaine, date, heure) ; trois appuis successifs font passer une pastille neutre → voulu → refusé → neutre ; le curseur n'apparaît que sur « voulu » ; le résumé affiche « 30 % rock · sans métal » ; une carte modifiée affiche la date d'effet ; l'enregistrement en erreur garde la saisie.
- [ ] **Step 2–5 : constater l'échec, implémenter, relancer (au serveur), commit.**

### Task 8b: Application — zone « Générations » (remplace la section des Réglages)

**Files:**
- Create: `lib/ecrans/generations_vue.dart` (bandeau et vue ouverte), `lib/etat/generations.dart`
- Modify: `lib/ecrans/reglages_ecran.dart` (retirer la section « Construction de la journée »), `lib/ecrans/ecouter_ecran.dart`, `lib/ecrans/musique_ecran.dart` (bandeau en tête), `lib/api/client_api.dart` (`generations()`), supprimer `lib/ecrans/construction_journee.dart` une fois son contenu repris
- Test: `test/ecrans/generations_test.dart`

**Interfaces:**
- Consumes: `GET /generations` (Task 6b), `prochaine_diffusion` (Task 3).
- Produces: `BandeauGenerations` (résumé d'une ligne + anneau de progression, cliquable) et `GenerationsVue` (frise verticale, détail au toucher, rafraîchissement automatique à l'ouverture, fermeture par geste vers le bas) ; textes de la spec « Zone Générations ».

- [ ] **Step 1: Tests de widgets** : le bandeau montre « Prochaine : … » et l'anneau seulement quand une génération est en cours ; un appui ouvre la vue avec les lignes dans l'ordre reçu ; une ligne `attente` affiche sa `raison` en français ; un appui sur une ligne montre le segment en cours ; la section n'existe plus dans les Réglages ; l'erreur du service affiche « Impossible de lire l'état des générations » avec « Réessayer ».
- [ ] **Step 2–5 : constater l'échec, implémenter, relancer (au serveur), commit.**

### Task 9: Section Voix dans l'onglet

**Files:**
- Modify: `lib/ecrans/programme_formulaire.dart`, `lib/ecrans/programmes_ecran.dart` (section « Voix » : mes voix, créer une voix, voix du catalogue)
- Reuse: `lib/ecrans/mes_voix_ecran.dart`, `lib/ecrans/creer_voix_ecran.dart`, `lib/ecrans/voix_emissions_ecran.dart` (ce dernier est remplacé : le choix des voix par intervenant se fait dans le formulaire d'émission)
- Test: `test/ecrans/programmes_voix_test.dart`

**Interfaces:**
- Produces: le formulaire d'émission choisit `nb_voix` (1 à 4) et une voix par intervenant (nom, écoute d'échantillon) ; une voix créée devient aussitôt disponible dans tous les programmes ; le service écrit la liste dans `chroniqueurs[].voix` du profil de l'émission (mécanisme existant, `docs/api.md` « Équipes et voix »).

- [ ] **Step 1–5 comme ci-dessus**, avec un test : changer `nb_voix` de 2 à 3 ajoute un sélecteur ; la voix créée apparaît dans la liste.

### Task 10: Déploiement et recette avec les vraies données

- [ ] **Step 1:** Suite complète au serveur : `py -3.12 outils/tests_paralleles.py --serveur` (projet Emission_Trajet : la commande du lanceur) ; noter tout test préexistant en échec (`test_prompt_consultable_calcule_puis_trace_envoyee` l'est déjà) sans le masquer.
- [ ] **Step 2:** Déployer le service entre deux générations (`py -3.12 lancer.py service deployer --dossier <Emission_Trajet>`), vérifier `GET /programmes` : six programmes, valeurs identiques aux réglages actuels.
- [ ] **Step 3:** Construire l'APK au serveur (`flutter build apk`), demander l'accord du Directeur avant toute installation.
- [ ] **Step 4 (recette, vraies données) :** avant la reprise en production, sauvegarder `reglages.json` et le dernier `charte_empreinte` ; après le déploiement, vérifier sur la VRAIE préparation suivante que `charte_empreinte`, la durée cible, le ton, la période et les noms de lots sont identiques à la veille ;  modifier un programme à l'écran, constater la date d'effet affichée, vérifier que la génération suivante la prend ; refuser un genre sur une playlist et vérifier sur la vraie série qu'aucun titre de ce genre n'est présent ; écouter un échantillon de genre sur le téléphone. Tout point non vérifié est écrit « non fait ».
- [ ] **Step 5:** Mettre à jour `docs/api.md`, la mémoire du projet, et le compte rendu final.
