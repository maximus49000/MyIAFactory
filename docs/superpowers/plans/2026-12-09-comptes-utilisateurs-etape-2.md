# Comptes utilisateurs, étape 2 (deuxième compte complet, planificateur central, assistant de premier paramétrage) — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** donner à un second compte (JellyMarg, créé par le Directeur dans l'application) une radio complète et isolée
— sa racine de données, ses programmes, son historique, son Spotify, sa planification — préparée par un planificateur
central qui sert les comptes en parallèle (textes) et à tour de rôle (voix), sans changer un octet de ce que reçoit le
Directeur.

**Architecture :** chaque compte a une racine (`<données>` pour le Directeur, `<données>/comptes/<id>/` pour les autres,
même disposition) ; un petit module `serveur/racines.py` dit ce qui est commun (abonnement, coût, verrous d'écriture,
`cache/`, mesures de la machine, catalogue des profils de voix) et les modules qui touchent ces fichiers reçoivent un
second chemin `commun` qui vaut `donnees` par défaut (le Directeur ne voit aucune différence). Les objets partagés
(moteur d'écriture, fabrique de voix) offrent une **vue par compte** (`pour_compte`) qui garde leurs ressources
communes ; deux **guichets** arbitrent l'abonnement (N appels `claude -p` simultanés, N = 1 au déploiement) et les voix
(places inchangées, tour de rôle par compte). Côté HTTP, l'identité choisit un **contexte de compte** (objets construits
sur la racine du compte) et aucun gestionnaire ne lit plus la racine globale. Un `PlanificateurCentral` pilote un
`Planificateur` existant par compte (son `planificateur.json` dans sa racine). L'application ouvre la radio d'un compte
neuf par un assistant en trois étapes et range les clés Spotify par compte.

**Tech Stack :** Python 3.12, bibliothèque standard, `unittest` ; Flutter/Dart (`flutter_secure_storage`,
`shared_preferences`, `http`, `MockClient`).

**Spec :** `C:/Users/maxim/Downloads/MyIAFactory/docs/superpowers/specs/2026-12-09-comptes-utilisateurs-design.md` (lire
en entier, surtout « Planification parallèle », « Spotify par compte », « Application », « Décisions du Directeur »).
Étape 1 (déployée) : plan `docs/superpowers/plans/2026-12-09-comptes-utilisateurs-etape-1.md` ; revue finale et recette :
`C:/Users/maxim/Downloads/Emission_Trajet/.superpowers/sdd/2026-12-09-comptes-utilisateurs-etape-1/` (`final-review.md`,
`final-recette-deploy-report.md`).

**Dépôts et branches :** service `C:/Users/maxim/Downloads/Emission_Trajet` et application
`C:/Users/maxim/Downloads/Emission_Trajet_APK`, chacun sur une branche `comptes-2` créée depuis `comptes` (têtes au moment
du plan : service `0f28d4e`, application `8aef271` ; l'étape 1 n'est pas fusionnée). Rien n'est poussé ni déployé avant la
tâche 11. **Ordre d'exécution (décision du Directeur) : la playlist pour enfants (autre plan) passe AVANT l'étape 2** ; elle
est fusionnée en premier sur les branches, et `comptes-2` est rebasée sur elle avant la tâche 1 (Task 1, Step 0), pour que
les instantanés soient pris sur le code qui la contient.

## Global Constraints

- Tests **uniquement au serveur**, jamais au poste (règle permanente du Directeur). Service, depuis MyIAFactory :
  `cd C:/Users/maxim/Downloads/MyIAFactory && py -3.12 lancer.py serveur-tests --dossier "C:\Users\maxim\Downloads\Emission_Trajet" --serveur -- python -m unittest <modules>`
  (suite complète `python -m unittest discover` en fin de tâches 4 et 7 ; l'erreur préexistante connue
  `test_illustrations…trace_envoyee` n'est pas un échec de ce plan). Application :
  `bash C:/Users/maxim/AppData/Local/Temp/claude/s/890583551166/scratchpad/flutter_serveur.sh "flutter pub get >/dev/null && flutter test <fichiers>"`
  (s'il a été effacé : le recréer comme décrit dans le plan de l'étape 1, hôte et clé lus dans la configuration locale du
  poste, jamais écrits dans un dépôt). Repli au poste seulement si le serveur est injoignable, et le dire.
- Aucun mot de passe, jeton, empreinte, sel, IP, hôte réel, Client ID ni clé dans un dépôt, un test, un journal, un
  message ou une URL ; valeurs de test fabriquées par `secrets` ou manifestement factices (`"client-factice-0001"`,
  `exemple.org`). **Ce plan ne contient aucun mot de passe** : celui de JellyMarg est tiré par l'écran d'administration.
- Le Directeur (`defaut`, racine `<données>`) ne voit **aucune** différence : `tests/instantane_comptes.json`
  (`tests.test_instantane_comptes`), `tests/instantane_genres.json` (`tests.test_lots_genres`) et le nouvel
  `tests/instantane_preparation.json` (tâche 1, `tests.test_instantane_preparation`) restent identiques à l'octet près à
  chaque tâche. Aucun fichier existant de sa racine n'est renommé, déplacé ni réécrit par la migration.
- Paramètre `commun` ajouté à un module = **défaut `donnees`** ; une ligne de `cout.jsonl` du Directeur n'a pas de champ
  `compte` (seules celles des autres comptes en ont un).
- FM_Stats reste prioritaire : le nombre de synthèses de voix simultanées (places de `FabriqueVoix`, `Places` de
  voix-essai, `VOIX_ESSAI_PARALLELES`) ne change pas ; les voix des comptes passent **à tour de rôle** dans ces places.
  Les textes peuvent aller en parallèle (`textes_paralleles`, réglage global, **1 au déploiement**, 2 seulement après la
  mesure de la tâche 11).
- Un compte ne voit, n'écoute ni ne modifie rien d'un autre : un identifiant de ressource d'un autre compte répond 404,
  jamais 403 ; isolation testée route par route (table complète `serveur.table_routes`). **Seule exception, voulue par le
  Directeur** : à l'ouverture d'une radio, les **définitions** de ses playlists (contenu de la version effective de ses
  programmes de type `playlist`) sont copiées dans le registre du nouveau compte — jamais ses lots, séries, historiques,
  goûts, écoutes ni jetons ; copie indépendante (modifiable ou supprimable par le nouveau compte sans toucher l'original).
- Messages visibles en français, phrases complètes, sans code brut ; heures de Paris (`serveur.cout.heure_paris`).
- Spotify : les jetons de l'utilisateur ne quittent jamais le téléphone (PKCE) ; le service fournit seulement le Client
  ID (non secret en PKCE). Clés du Directeur inchangées sur son téléphone (pas de préfixe pour `defaut`).
- Limites des conteneurs inchangées ; cœurs de génération d'images intouchés.
- Commits : messages en français, terminés par la ligne `Co-Authored-By:` du modèle qui exécute.
- Hors étape 2 (ne pas faire) : playlist partagée (`partages/`, invitation, fusion pondérée), playlist pour enfants,
  accent anglais.
- Une fonctionnalité n'est « terminée » qu'après la recette de la tâche 11 avec les vraies données ; sinon « non fait ».

## Review Focus

1. **Route oubliée qui lit encore la racine globale** (fermeture sur `donnees`, `registre_programmes`, `lectures`,
   `stockage_series`, `station` dans `creer_serveur`) : JellyMarg verrait les programmes du Directeur. Attendu : toute
   route lit le contexte du compte ; test `test_isolation_deux_radios_ouvertes_route_par_route` (marqueurs plantés chez
   le Directeur, absents de chaque réponse de `c1`) et `test_aucun_gestionnaire_ne_ferme_sur_une_racine` (tâche 4).
2. **État de module partagé qui porte une racine** : `ephemeride.brancher` pose une source globale dont la mémoire
   (`utilisateurs/defaut/ephemeride.json`) est celle du Directeur ; une émission de JellyMarg consommerait ses faits et
   changerait sa rubrique du lendemain. Attendu : source résolue par racine ; test
   `test_ephemeride_de_c1_ne_touche_pas_celle_du_directeur` (tâche 2).
3. **Attente silencieuse au guichet** : la préparation d'un compte attend des heures que l'autre libère l'abonnement et
   « Générations » dit seulement « en cours ». Attendu : l'attente est visible (« En attente : l'écriture d'une autre radio
   est en cours. ») et ne compte ni comme échec ni comme tentative ; tests `test_attente_visible_et_non_comptee`
   (tâche 3) et `test_attente_du_guichet_dans_generations` (tâche 7).
4. **Assistant interrompu ou envoyé deux fois** (double appui, deux téléphones) : programmes en double, radio à moitié
   ouverte. Attendu : brouillon repris tel quel ; ouverture atomique (marqueur `radio.json` écrit en dernier) ; second
   `POST /radio/ouvrir` → 409 « Votre radio est déjà ouverte. » sans rien écrire ; tests `test_ouvrir_deux_fois` et
   `test_ouverture_interrompue_reprend` (tâche 5), `assistant : reprise du brouillon` (tâche 9).
5. **Changement de compte sur le même téléphone** : le jeton de rafraîchissement Spotify ou l'accès gardé du compte
   précédent sert au suivant (likes du Directeur poussés dans les goûts de JellyMarg). Attendu : clés préfixées par compte,
   `LiaisonSpotify.oublierAcces()` et caches vidés au changement ; test
   `changement de compte : aucun jeton Spotify du compte précédent` (tâche 8).

---

## Constat sur le code actuel (sert à toutes les tâches)

- `serveur/http.py` `creer_serveur` construit sur `donnees` : `Cout`, `Lectures`, `StockageSeries`, `Station`,
  `RegistreProgrammes`, `ServiceGenres`, `ServicePoids`, la reprise des programmes ; les gestionnaires ferment sur ces
  noms et sur `preparations` (`self.server.preparations`), `occupe`, `exclusif`, `pistes`, `habillage`, `profils_voix`.
- `MoteurEcriture.donnees` (`serveur/ecriture.py`) sert à la fois au compte (charte, `rubriques`, `textes/`, `plans/`,
  `lots_en_cours.json`) et au commun (`ecriture.lock` via `verrou_ecriture`, `debit`) ; `MoteurAbonnement`
  (`serveur/ecriture_abonnement.py`) y ajoute `abonnement.json`, `quota_abonnement.json`, `cache/`,
  `reglages_abonnement(self.donnees)`.
- `Preparation` (`serveur/preparation.py`) : compte, sauf `production.observer` et `debit.*` (communs) ;
  `production.debut_calcule(donnees, diffusion)` mêle réglages du compte et mesure commune.
- `FabriqueVoix` (`serveur/voix.py`) : `dossier = <données>/voix` (MP3 des segments : **par compte**), `_places`,
  `_pocket`, `_verrou_chatterbox` (communs), `cache_habillage` sous `<données>/cache` (commun) avec les pistes importées
  `<données>/habillage/pistes` (par compte).
- État de module : les verrous de module (`cout._verrou`, `debit._verrou`, `gouts._verrou`, `rubriques._verrou`,
  `utilisateur._verrou`, `charte.VERROU_CHARTE`, `profils_voix._verrou`, …) ne protègent que des écritures courtes :
  partagés, ils sérialisent sans mélanger. `lots._verrou_du_lot` est déjà clé par racine. Deux états portent une racine :
  `voix.brancher_catalogue_profils` (catalogue commun : correct) et `ephemeride.brancher` (mémoire par utilisateur :
  **à corriger**, tâche 2). `construire_recherche` est unique et lève ses alertes chez le Directeur (**à rendre par
  compte**, tâche 6).
- `Planificateur` (`serveur/planificateur.py`) est déjà une machine d'état par racine ; seuls ses fils (`demarrer`) le
  lient au processus : le central appelle `tour()` et `tour_lots()` lui-même.
- Ouvrir une radio = écrire la surcharge `utilisateurs/defaut/reglages.json` de la racine du compte
  (`reglages.enregistrer_reglages`), puis `programmes_reprise.reprendre_existant` crée émissions et lots
  (`classiques`, `decouverte`, `thematique`) ; la charte vaut les défauts (`serveur/defauts.py`) tant qu'il n'en a pas.

## Rulings

Décisions prises seul faute de pouvoir demander ; coût si elles sont fausses.

- **Ruling : OAuth Spotify sur le téléphone seulement (PKCE, spec) ; le service rend `spotify_client_id` (variable
  `SPOTIFY_CLIENT_ID`) dans `GET /compte`, utilisé quand le téléphone n'a pas de Client ID pour ce compte.** Coût : si le
  Directeur voulait un flux côté serveur, une tâche de plus (stockage chiffré des jetons par compte).
- **Ruling : `textes_paralleles` (1 ou 2) vit dans `<données>/comptes/reglages_globaux.json`, pas dans `/reglages`**
  (sinon l'instantané du Directeur change) ; 1 au déploiement, 2 après mesure (tâche 11). Coût : nul, un fichier.
- **Ruling : fichiers communs** = `cout.jsonl`, `abonnement.json`, `quota_abonnement.json`, `ecriture*.lock`, `cache/`,
  `production.json`, `debit.json`, le catalogue des profils de voix et leurs références (sous `voix/`, hors MP3 de
  segments), `comptes/`. Tout le reste est par compte, y compris `habillage/pistes`, `faits/` (recherche web), la mémoire
  de l'éphéméride, les MP3 de segments. Coût : un fichier mal classé = une tâche de correction, isolation testée.
- **Ruling : profils de voix** : les autres comptes utilisent les profils validés du catalogue commun (lecture) ;
  création, essai, validation, refus, suppression réservés à l'administrateur (403 « Les voix personnalisées sont gérées
  par l'administrateur. »). Coût : JellyMarg ne crée pas sa voix à l'étape 2.
- **Ruling : réglages de coût globaux** (`plafond_mensuel_usd`, `budget_abonnement_usd`, `seuils_abonnement_pct`,
  `arret_abonnement_pct`) lus dans les réglages du Directeur ; pour un autre compte, `GET /reglages`/`GET /profil`
  rendent ces valeurs globales et un `PUT` qui les change → 400 « Ce réglage est commun à toutes les radios : seul
  l'administrateur le change. ». Coût : faible.
- **Ruling : `/consommation` d'un autre compte** = ses propres lignes + la vue globale de l'abonnement (pourcentage, utile
  pour comprendre un arrêt) ; celle du Directeur inchangée ; `GET /admin/consommation` par compte. Coût : faible.
- **Ruling : suppression d'un compte** = racine déplacée (renommage atomique) vers `<données>/comptes/supprimes/<id>-<AAAAMMJJ-HHMMSS>`,
  sans purge automatique ; désactivation = plus aucune génération, reprise à la réactivation. Coût : place disque.
- **Ruling : jeu de départ** : émissions 0 à 4 (profil `matin` si début avant 12:00, `soir` sinon ; ids `matin`,
  `soir`, `matin-2`, `soir-2`…) ; playlists = **au minimum toutes celles du Directeur** (décision du Directeur : « le jour de
  la création du compte, mets à minima les playlists de Maxime »), copiées comme définitions au jour de l'ouverture, mêmes
  ids et noms, proposées cochées dans l'assistant ; si l'une des trois de la spec manque chez lui, elle est ajoutée :
  `decouverte` (« Découverte »), `classiques` (« Mes favoris »), `thematique` (thème choisi, défaut « Carte Blanche » au
  thème du jour) ; champs non copiés : aucun dans la définition (les champs d'un programme sont des réglages), mais un
  champ qui désigne une ressource du Directeur (identifiant de lot, de série, de voix personnalisée non validée) est remis
  à sa valeur par défaut. `preparation.heure_debut` « 17:00 » (la règle actuelle du Directeur), le départ calculé la
  repousse au plus tard utile. Coût : un défaut à changer dans l'application.
- **Ruling : pas de mode « vidange » nouveau** : un arrêt marque chaque compte « interrompu, non compté » comme
  aujourd'hui et la reprise est idempotente ; la règle « déployer entre deux segments » vaut pour tous. Coût : une nuit
  de déploiement interrompt deux préparations au lieu d'une.
- **Ruling : échéances** : `debut_calcule` multiplie l'estimation par le nombre de comptes ayant une émission le même
  jour de diffusion (1 pour le Directeur seul : identique) ; une échéance menacée (fin prévue après l'échéance dans
  « Générations ») lève l'alerte `echeance-menacee` une fois par émission et par jour. Coût : départs un peu tôt.
- **Ruling : l'échantillon d'écoute d'une voix (`POST /voix/echantillon`) suit la vitesse Qwen3 de la charte du
  Directeur pour tous les comptes** (l'échantillonneur est unique). Coût : léger écart de vitesse à l'essai.
- **Ruling : une recherche web, une série d'alertes et un illustrateur par compte ouvert** ; les illustrateurs partagent
  un verrou (une image à la fois, comme aujourd'hui). Coût : recherches en double entre comptes.
- **Ruling : refus « compte non autorisé » de Spotify** = réponse 403 de l'API Web dont le corps contient « not
  registered » ou « developer dashboard » (sans casse). Coût : message générique si Spotify change son texte.
- **Ruling : l'action « rappel Spotify » du bureau de direction est remplacée à l'étape 2 par le dialogue de l'application
  après création d'un compte et une ligne du journal du service.** Coût : un rappel de moins hors de l'application.
- **Ruling : le contrôle d'isolation en production se fait avec un compte d'essai jetable**, jamais avec les identifiants
  de JellyMarg. Coût : nul.

---

## Fichiers

Service (`C:/Users/maxim/Downloads/Emission_Trajet`) :

| Fichier | Rôle |
|---|---|
| `serveur/racines.py` (créer) | `Racines`, `racine_compte`, `radio_ouverte`, liste des communs, `reglages_globaux` |
| `serveur/guichets.py` (créer) | `TourDeRole`, `GuichetTextes`, attentes visibles |
| `serveur/contexte.py` (créer) | `ServicesCompte`, `ContexteCompte`, `Contextes` (cache par compte) |
| `serveur/ouverture.py` (créer) | brouillon et ouverture de la radio, jeu de départ, déplacement d'une racine supprimée |
| `serveur/assemblage_comptes.py` (créer) | services par compte (préparation, lots, préparations à la demande, analyses, illustrateur, planificateur) |
| `serveur/planificateur_central.py` (créer) | `PlanificateurCentral` |
| `serveur/autorisation.py`, `serveur/http.py`, `serveur/app.py` (modifier) | racine par compte, contexte, nouvelles routes, assemblage |
| `serveur/ecriture.py`, `serveur/ecriture_abonnement.py`, `serveur/cout.py`, `serveur/preparation.py`, `serveur/production.py`, `serveur/voix.py`, `serveur/ephemeride.py`, `serveur/rubriques.py`, `serveur/generations.py` (modifier) | `commun`, vues `pour_compte`, guichets, source par racine, alertes |
| `docs/api.md` (modifier) | nouvelles routes, racines, guichets |
| `tests/instantane_preparation.py`, `tests/instantane_preparation.json` (créer) | instantané de la préparation du Directeur |
| `tests/test_racines.py`, `tests/test_guichets.py`, `tests/test_http_contexte.py`, `tests/test_ouverture.py`, `tests/test_assemblage_comptes.py`, `tests/test_planificateur_central.py`, `tests/test_instantane_preparation.py` (créer), `tests/test_http_comptes.py` (modifier) | tests |

Application (`C:/Users/maxim/Downloads/Emission_Trajet_APK`) :

| Fichier | Rôle |
|---|---|
| `lib/etat/connexion.dart` (modifier) | `stockageSpotify`, `radioOuverte`, `spotifyClientId` |
| `lib/spotify/stockage_par_compte.dart` (créer) | `StockageSecretPrefixe` |
| `lib/spotify/liaison.dart`, `lib/spotify/lecture_spotify.dart` (modifier) | Client ID du service, `ErreurSpotifyNonAutorise` |
| `lib/ecrans/spotify_section.dart`, `lib/ecrans/liste_titres_serie.dart`, `lib/services/fabrique_morceaux.dart`, `lib/spotify/source_pochettes.dart` (modifier) | stockage par compte |
| `lib/etat/fin_de_session.dart`, `lib/etat/reglages_locaux.dart` (modifier) | caches et reprises vidés au changement |
| `lib/ecrans/aide_spotify.dart` (créer) | aide « compte non autorisé » |
| `lib/ecrans/assistant_ecran.dart`, `lib/etat/assistant.dart` (créer) | assistant de premier paramétrage |
| `lib/app.dart` (modifier) | aiguillage vers l'assistant |
| `lib/api/client_api.dart` (modifier) | routes `/radio…`, `/admin/reglages-globaux`, `/admin/consommation` |
| `lib/ecrans/comptes_admin_ecran.dart` (modifier) | réglages globaux, consommation, rappel Spotify |
| `test/spotify/stockage_par_compte_test.dart`, `test/ecrans/assistant_test.dart`, `test/ecrans/comptes_admin_etape2_test.dart` (créer) | tests |

---

### Task 1: instantané de la préparation du Directeur (avant tout changement de code)

**Files:**
- Create: `tests/instantane_preparation.py`, `tests/instantane_preparation.json`, `tests/test_instantane_preparation.py`

**Interfaces:**
- Produces: `capturer(donnees: Path | None = None) -> dict` : prépare un dossier avec `tests.instantane_comptes.preparer_donnees`,
  puis rejoue, avec les faux moteur d'écriture, Spotify et voix déjà utilisés par `tests/test_preparation.py` (réponses
  fixes, aucun appel réel) :
  (1) `Preparation(...).preparer(date(2026, 12, 10))` — consignes et prompts envoyés au moteur dans l'ordre, morceaux
  choisis, plan, manifestes ;
  (2) un `Planificateur` sur la même racine, `maintenant` simulé de 2026-12-10 16:00 à 2026-12-11 12:00 Paris par pas de
  30 min, `tour()` et `tour_lots()` appelés à chaque pas avec un faux `GenerateurLots` — suite des appels
  `(instant, "preparer"|"lots", jour, types)` et contenu final de `planificateur.json` ;
  (3) l'inventaire `serveur.inventaire.inventorier(racine)` final, chemins relatifs.
  Rend `{"consignes": [...], "choix": [...], "plan": ..., "manifestes": {...}, "planification": [...],
  "planificateur": {...}, "inventaire": {...}}` ; chemins temporaires remplacés par `<donnees>`.
- Produces: `CHEMIN = Path(__file__).with_name("instantane_preparation.json")` ; `python -m tests.instantane_preparation
  [--sortie F|-]`.

- [ ] **Step 0: rebaser sur la playlist pour enfants.** Si la branche de la playlist pour enfants (autre plan) est
  fusionnée, créer `comptes-2` depuis `comptes` puis `git rebase <branche enfants fusionnée>` dans les deux dépôts ;
  conflits résolus en gardant les deux fonctionnalités ; `tests.test_instantane_comptes tests.test_lots_genres` au serveur
  (instantanés régénérés seulement si le plan enfants l'a déjà fait, jamais ici). Si elle n'est pas encore fusionnée :
  s'arrêter et le dire (l'ordre voulu par le Directeur est enfants d'abord). Noter dans le registre de suivi la tête de
  base retenue (elle remplace `0f28d4e` / `8aef271` dans tout le plan).
- [ ] **Step 1: écrire `tests/instantane_preparation.py`** sur le modèle de `tests/instantane_genres.py` (docstring : écrit
  AVANT l'étape 2, au serveur, sur `comptes` non modifiée).
- [ ] **Step 2: générer l'instantané au serveur sur la tête `0f28d4e` non modifiée** (`--sortie -` si le lanceur ne
  rapatrie pas le fichier). Attendu : fichier non vide, `consignes` non vide, `planification` contient un seul
  `preparer` pour `2026-12-10` et des `lots` pour `2026-12-12`.
- [ ] **Step 3: écrire le test**

```python
class InstantanePreparationTest(unittest.TestCase):
    def test_directeur_identique_a_l_instantane(self):
        attendu = json.loads(instantane_preparation.CHEMIN.read_text(encoding="utf-8"))
        self.assertEqual(instantane_preparation.capturer(), attendu)

    def test_deux_captures_identiques(self):     # déterminisme : sinon l'instantané ne prouve rien
        self.assertEqual(instantane_preparation.capturer(), instantane_preparation.capturer())
```

- [ ] **Step 4: lancer au serveur** `tests.test_instantane_preparation tests.test_instantane_comptes tests.test_lots_genres`.
  Attendu : OK.
- [ ] **Step 5: commit** `Comptes 2, tâche 1 : instantané de la préparation du Directeur`.

---

### Task 2: racines par compte et fichiers communs

**Files:**
- Create: `serveur/racines.py`, `tests/test_racines.py`
- Modify: `serveur/autorisation.py` (`racine_du_compte`, `Identite`), `serveur/cout.py`, `serveur/production.py`,
  `serveur/ecriture.py`, `serveur/ecriture_abonnement.py`, `serveur/preparation.py`, `serveur/voix.py`,
  `serveur/ephemeride.py`, `serveur/rubriques.py`, `tests/test_http_comptes.py`

**Interfaces:**
- Produces (`serveur/racines.py`) :
  - `DOSSIER_COMPTES = "comptes"`, `FICHIER_RADIO = "radio.json"`, `COMMUNS: tuple[str, ...]` (ruling « fichiers communs »)
  - `@dataclass(frozen=True) class Racines: compte: str; donnees: Path; commun: Path`
    (`Racines.directeur(donnees)` → `("defaut", donnees, donnees)`)
  - `racine_compte(donnees: Path, compte: str) -> Path` : `donnees` pour `defaut`, sinon `donnees / "comptes" / compte`
    (id validé par `utilisateur._ID`, sinon `ValueError`) ; ne crée rien.
  - `radio_ouverte(donnees: Path, compte: str) -> bool` : vrai pour `defaut` ; sinon vrai si `<racine>/radio.json` est un
    objet JSON avec `ouverte_le`.
  - `lire_reglages_globaux(donnees) -> dict` / `ecrire_reglages_globaux(donnees, valeurs) -> dict` :
    `<données>/comptes/reglages_globaux.json`, défauts `{"textes_paralleles": 1}`, `textes_paralleles` ∈ {1, 2} sinon
    `ValueError("textes_paralleles : 1 ou 2 attendu")` ; écriture par `comptes.ecrire_atomique`.
- Produces (`serveur/autorisation.py`) : `racine_du_compte(compte, donnees) -> Path` (= `racines.racine_compte`) ;
  `Identite` gagne `radio_ouverte: bool = True` (dernier champ, défaut). `_traiter` ne change pas encore (la règle 409
  passe à la tâche 4) : jusque-là il teste `not identite.radio_ouverte` à la place de `racine is None`.
- Produces (`commun`, défaut `donnees` partout) :
  - `Cout.enregistrer(..., compte: str | None = None)` : champ `"compte"` ajouté à la ligne seulement si `compte` n'est
    ni `None` ni `"defaut"` ; `Cout.consommation(compte: str | None = None)` (None : toutes les lignes ; sinon celles de ce
    compte, `"defaut"` = lignes sans champ `compte`) ; `Cout.par_compte() -> dict[str, dict]` (mois courant).
  - `production.debut_calcule(donnees, diffusion, commun=None, partage=1)` (estimation × `partage`).
  - `MoteurEcriture.__init__(..., commun=None, compte=None)` : `self.commun`, `self.compte` ; `verrou_ecriture` et `debit.*`
    sur `self.commun` ; `MoteurEcriture.pour_compte(racines: Racines) -> MoteurEcriture` : copie superficielle qui garde
    `cout`, `parametres`, guichet, `recherches` remis à `None` (l'assemblage les rebranche), et change `donnees`/`compte` ;
    `MoteurAbonnement` : `etat`, `cache/`, `quota_abonnement.json`, `reglages_abonnement(...)` sur `self.commun` ; coût
    inscrit avec `compte=self.compte`.
  - `Preparation.__init__(..., commun=None)` : `production.observer`/`debit.*` sur `self.commun`.
  - `FabriqueVoix.pour_compte(racines: Racines) -> FabriqueVoix` : même `moteur`, `encodeur`, `_places`, `_pocket`,
    `_verrou_chatterbox`, `_echecs_recents`, état de panne (objets partagés, pas copiés) ; `dossier = racines.donnees /
    "voix"` ; `cache_habillage = CacheHabillage(racines.commun / "cache", pistes=PistesImportees.pour_donnees(racines.donnees, …))`.
  - Éphéméride : `ephemeride.brancher(donnees, client=None)` garde sa signature mais enregistre une **source par racine** :
    `modrubriques.source_structuree(nom: str, donnees: Path)` rend `SourceEphemeride(donnees, client_commun)` (mise en
    cache par racine ; client Wikimedia et son cache sous le `commun` donné à `brancher`) ; les appelants de
    `sources_structurees[...]` passent la racine du moteur ou de la préparation.

- [ ] **Step 1: écrire les tests** (`tests/test_racines.py`)

```python
def test_racine_du_directeur_et_d_un_compte(self):
    self.assertEqual(racines.racine_compte(self.d, "defaut"), self.d)
    self.assertEqual(racines.racine_compte(self.d, "c1"), self.d / "comptes" / "c1")
    with self.assertRaises(ValueError):
        racines.racine_compte(self.d, "../x")

def test_radio_ouverte(self):          # defaut toujours ; c1 seulement avec radio.json {"ouverte_le": …}
def test_reglages_globaux_defauts_et_bornes(self):     # absent -> {"textes_paralleles": 1} ; 3 -> ValueError
def test_cout_ligne_du_directeur_sans_champ_compte(self):
    Cout(self.d).enregistrer(USAGE, objet="x")
    Cout(self.d).enregistrer(USAGE, objet="y", compte="c1")
    lignes = [json.loads(l) for l in (self.d / "cout.jsonl").read_text().splitlines()]
    self.assertNotIn("compte", lignes[0]); self.assertEqual(lignes[1]["compte"], "c1")
    self.assertEqual(Cout(self.d).consommation("c1")["mois"], cout_usd(USAGE))
def test_vue_du_moteur_ecrit_chez_le_compte_et_partage_le_commun(self):
    # faux moteur (tests/test_ecriture.py) ; vue c1 : textes/ et plans/ sous comptes/c1, ecriture.lock et cout.jsonl sous self.d
def test_vue_de_la_fabrique_partage_les_places(self):  # pour_compte(...)._places is fabrique._places ; dossier = comptes/c1/voix
def test_debut_calcule_partage(self):                  # partage=2 : départ plus tôt de l'estimation ; partage=1 : inchangé
def test_ephemeride_de_c1_ne_touche_pas_celle_du_directeur(self):   # Review Focus 2
    # brancher(self.d, faux client) ; source_structuree("faits_sources", racine c1)(jour, rubrique) puis raconte :
    # octets de self.d/utilisateurs/defaut/ephemeride.json inchangés ; comptes/c1/utilisateurs/defaut/ephemeride.json écrit
```

- [ ] **Step 2: lancer au serveur** `tests.test_racines`. Attendu : FAIL (`ModuleNotFoundError: serveur.racines`).
- [ ] **Step 3: implémenter** selon les interfaces (ne changer aucun comportement quand `commun`/`compte` sont absents).
- [ ] **Step 4: lancer au serveur** `tests.test_racines tests.test_cout tests.test_ecriture tests.test_ecriture_abonnement
  tests.test_preparation tests.test_production tests.test_voix tests.test_ephemeride tests.test_http_comptes
  tests.test_instantane_preparation tests.test_instantane_comptes tests.test_lots_genres`. Attendu : OK.
- [ ] **Step 5: commit** `Comptes 2, tâche 2 : racines par compte et fichiers communs`.

---

### Task 3: guichets de l'abonnement et des voix, réglages globaux

**Files:**
- Create: `serveur/guichets.py`, `tests/test_guichets.py`
- Modify: `serveur/ecriture.py` (`verrou_ecriture` → guichet), `serveur/voix.py` (acquisition des places par le tour de
  rôle), `serveur/http.py` (routes `/admin/reglages-globaux`, dans `_routes_compte`), `docs/api.md`

**Interfaces:**
- Consumes: `racines.lire_reglages_globaux`, `Racines`, `MoteurEcriture.compte`, `FabriqueVoix.pour_compte`.
- Produces (`serveur/guichets.py`) :
  - `class TourDeRole(places: int | Callable[[], int])` : `acquerir(compte: str, timeout: float | None = None) -> bool`,
    `liberer(compte: str) -> None`, gestionnaire de contexte `place(compte)` ; quand une place se libère, elle va au compte
    en attente **servi le moins récemment** (FIFO à l'intérieur d'un compte) ; jamais plus de `places` prises (le nombre
    est relu à chaque acquisition ; une baisse ne retire rien aux détenteurs) ; `en_attente() -> dict[str, int]`,
    `detenteurs() -> dict[str, int]`.
  - `class GuichetTextes(commun: Path, places: Callable[[], int])` : `@contextmanager entrer(compte: str)` = `TourDeRole`
    puis `flock` exclusif sur `ecriture.lock` (place 1) ou `ecriture-<k>.lock` (place k ≥ 2) dans `commun` ; réentrant
    dans un même fil (même règle que `verrou_ecriture` aujourd'hui) ; sans `fcntl` (poste) : pas de flock.
  - `guichet_textes(commun) -> GuichetTextes` (un par `commun`, places = `lire_reglages_globaux(commun)["textes_paralleles"]`)
  - `ATTENTE_VISIBLE_S = 60` ; `attentes(commun) -> dict[str, str]` : compte → phrase « En attente : l'écriture d'une autre
    radio est en cours. » ou « En attente : les voix d'une autre radio passent avant. » pour les comptes qui attendent
    depuis plus de 60 s.
- `verrou_ecriture(donnees)` reste exporté (appelants hors moteur, commande manuelle des lots) et devient
  `guichet_textes(donnees).entrer(UTILISATEUR_DEFAUT)` ; le moteur appelle `guichet_textes(self.commun).entrer(self.compte
  or "defaut")`.
- `FabriqueVoix` : le `TourDeRole` des voix est créé avec `self.fabrications` places et partagé par les vues
  `pour_compte` ; chaque acquisition de `_places` passe par lui avec le compte de la vue ; `_pocket` et
  `_verrou_chatterbox` inchangés (déjà partagés, comptés à l'intérieur d'une place).
- Routes admin : `GET /admin/reglages-globaux` → `200 {"textes_paralleles": n}` ; `PUT /admin/reglages-globaux`
  `{"textes_paralleles": 1|2}` → 200 / 400 (phrase de `ValueError`) ; journal `réglages globaux changés`.

- [ ] **Step 1: écrire les tests**

```python
def test_une_place_un_compte_comme_un_verrou(self):          # ordre d'entrée identique à threading.Lock
def test_tour_de_role_alterne_sous_contention(self):
    # 1 place ; A détient ; A attend 3 fois, B 3 fois ; ordre de service : B, A, B, A, B, A
def test_jamais_plus_de_places_que_permis(self):             # 20 fils, 2 places : maximum observé 2 (invariant FM_Stats)
def test_deux_places_deux_comptes_en_meme_temps(self):
def test_reentrant_dans_le_meme_fil(self):                   # planifier puis ecrire_segments : pas d'interblocage
def test_une_place_meme_fichier_ecriture_lock(self):         # nom du verrou de fichier inchangé pour N = 1
def test_attente_visible_et_non_comptee(self):                # Review Focus 3 : attentes(commun) après 60 s (horloge injectée)
def test_vues_de_la_fabrique_servies_a_tour_de_role(self):   # deux vues, faux moteur lent : synthèses alternées A/B
def test_admin_reglages_globaux(self):                        # 200, 400 pour 3, 404 pour c1 (non admin)
```

- [ ] **Step 2: lancer au serveur** `tests.test_guichets`. Attendu : FAIL (module absent).
- [ ] **Step 3: implémenter** `serveur/guichets.py`, le branchement du moteur et de la fabrique, les deux routes.
- [ ] **Step 4: lancer au serveur** `tests.test_guichets tests.test_ecriture tests.test_ecriture_abonnement tests.test_voix
  tests.test_voix_parallele tests.test_http_comptes tests.test_instantane_preparation tests.test_lots_genres`. Attendu : OK.
- [ ] **Step 5: commit** `Comptes 2, tâche 3 : guichets de l'abonnement et des voix, réglages globaux`.

---

### Task 4: HTTP — contexte par compte et isolation de toutes les routes

**Files:**
- Create: `serveur/contexte.py`, `tests/test_http_contexte.py`
- Modify: `serveur/http.py` (`creer_serveur`, tous les gestionnaires de `_routes`, `_traiter`), `serveur/autorisation.py`,
  `tests/test_http_comptes.py` (attentes 409 de l'étape 1), `docs/api.md`

**Interfaces:**
- Consumes: `Racines`, `racine_compte`, `radio_ouverte`, `Cout.consommation(compte)`, `Cout.par_compte()`.
- Produces (`serveur/contexte.py`) :
  - `@dataclass class ServicesCompte: preparations=None, occupe=None, exclusif=None, genres=None, poids=None,
    pistes=None, habillage=None` (tous facultatifs ; absent = la route répond 503 comme aujourd'hui)
  - `@dataclass class ContexteCompte: racines: Racines; registre_programmes; lectures; stockage_series; station;
    services: ServicesCompte` (+ propriété `donnees`)
  - `class Contextes(commun: Path, horloge, graine_station=None, services: Callable[[Racines], ServicesCompte] | None = None,
    directeur: ContexteCompte | None = None)` : `pour(compte: str) -> ContexteCompte` (construit une fois par compte,
    verrou ; la reprise `reprendre_existant` est faite à la construction comme aujourd'hui au démarrage) ; `oublier(compte)`.
- `creer_serveur(..., services_compte=None)` : construit le contexte du Directeur avec **les objets qu'il reçoit
  aujourd'hui** (`stockage_series`, `genres`, `poids`, `preparations`, `occupe`, `exclusif`, `pistes`, `habillage`) ;
  `serveur.contextes` exposé. `cout`, `echantillons`, `profils_voix`, `references_chatterbox`, `page_ecoute` restent
  uniques (communs).
- `_traiter` : après l'identification, `self.ctx = contextes.pour(identite.compte)` pour toute route de données ; tout
  gestionnaire lit `self.ctx.donnees`, `self.ctx.registre_programmes`, etc. ; **aucun gestionnaire ne ferme plus** sur
  `donnees`, `registre_programmes`, `lectures`, `stockage_series`, `station`, `genres`, `poids`, `preparations`,
  `occupe`, `exclusif`, `pistes`, `habillage` (et `self.server.preparations` disparaît au profit du contexte).
- Radio non ouverte : `ROUTES_AVANT_OUVERTURE` (dans `autorisation.py`) = `("GET","/gouts")`, `("PUT","/gouts")`,
  `("GET","/genres/catalogue")`, `("GET","/voix/catalogue")` + les routes `/radio…` de la tâche 5 ; toute autre route de
  données → `409 {"erreur": "Votre radio n'est pas encore ouverte : terminez le premier paramétrage dans l'application.",
  "code": "radio_non_ouverte"}`.
- Règles propres aux comptes non administrateurs : réglages de coût globaux (ruling) sur `GET/PUT /reglages` et
  `GET/PUT /profil` ; `/consommation` (ruling) ; routes d'écriture `/voix/profils…` → 403 (ruling) ;
  `PUT /voix/equipes/<profil>` et `POST /profil/reinitialiser` restent permis (racine du compte).
- `GET /admin/consommation` → `200 {"mois": "AAAA-MM", "comptes": [{"id", "identifiant", "nom", "usd_mois",
  "appels_mois"}]}` (dans `_routes_compte`).

- [ ] **Step 1: écrire les tests** (`tests/test_http_contexte.py` ; registre : `defaut` admin, `c1` ouvert par
  `racines` + `radio.json` + réglages minimaux écrits à la main, `c2` non ouvert ; chez le Directeur,
  `instantane_comptes.preparer_donnees` plus des marqueurs `MARQUEUR-DIRECTEUR` dans un nom de programme, la charte, les
  goûts, un lot et un segment)

```python
def test_aucun_gestionnaire_ne_ferme_sur_une_racine(self):     # Review Focus 1, contrôle statique
    interdits = {"donnees", "registre_programmes", "lectures", "stockage_series", "station", "genres", "poids",
                 "preparations", "occupe", "exclusif", "pistes", "habillage"}
    G = self.serveur.RequestHandlerClass
    for nom, f in vars(G).items():
        if callable(f) and hasattr(f, "__code__"):
            self.assertFalse(interdits & set(f.__code__.co_freevars), nom)

def test_isolation_deux_radios_ouvertes_route_par_route(self):   # Review Focus 1, contrôle dynamique
    avant = inventaire.inventorier(self.d, exclure=("comptes/",))
    for methode, motif in self.serveur.table_routes:
        code, corps = appeler(self.port, EXEMPLES[motif], methode, corps=CORPS.get(motif), jeton=self.jeton_c1)
        self.assertNotEqual(code, 500, (methode, motif))
        self.assertNotIn("MARQUEUR-DIRECTEUR", json.dumps(corps), (methode, motif))
    self.assertEqual(inventaire.inventorier(self.d, exclure=("comptes/",)), avant)

def test_identifiant_du_directeur_404_pour_c1(self):     # segment, lot, série, illustration, programme du Directeur
def test_radio_non_ouverte_409_sauf_routes_permises(self):   # c2 : 409 code radio_non_ouverte ; PUT /gouts 200
def test_reglages_de_cout_globaux_pour_c1(self):          # GET rend ceux du Directeur ; PUT différent -> 400 phrase exacte
def test_consommation_de_c1_seulement_ses_lignes(self):
def test_profils_de_voix_en_lecture_pour_c1(self):        # GET 200 ; POST /voix/profils 403 phrase exacte
def test_admin_consommation_par_compte(self):
def test_directeur_inchange(self):                        # instantane_comptes.capturer() == instantane_comptes.json
```

  `EXEMPLES` et `CORPS` reprennent ceux de `tests/test_http_comptes.py` (même couverture de toute la table, test
  `test_toute_route_a_un_exemple`). Dans `tests/test_http_comptes.py`, l'attente « 409 partout » de
  `test_isolation_route_par_route_compte_sans_racine` devient « 409 code `radio_non_ouverte` sauf
  `ROUTES_AVANT_OUVERTURE` ».

- [ ] **Step 2: lancer au serveur** `tests.test_http_contexte`. Attendu : FAIL (module absent).
- [ ] **Step 3: implémenter** `serveur/contexte.py` et la réécriture des gestionnaires (remplacement mécanique des noms
  fermés par `self.ctx.<nom>` ; aucun autre changement de logique).
- [ ] **Step 4: lancer au serveur** la **suite complète** (`python -m unittest discover`). Attendu : OK hors l'erreur
  préexistante connue, instantanés compris.
- [ ] **Step 5: commit** `Comptes 2, tâche 4 : contexte par compte, isolation de toutes les routes`.

---

### Task 5: ouverture de la radio d'un compte (routes de l'assistant, jeu de départ, suppression)

**Files:**
- Create: `serveur/ouverture.py`, `tests/test_ouverture.py`
- Modify: `serveur/http.py` (routes `/radio…`, `GET /compte`, `DELETE /admin/comptes/<id>`, `POST /admin/comptes`),
  `serveur/autorisation.py` (`ROUTES_AVANT_OUVERTURE`), `docs/api.md`

**Interfaces:**
- Consumes: `racine_compte`, `radio_ouverte`, `ContexteCompte`, `reglages.enregistrer_reglages`,
  `programmes_reprise.reprendre_existant`, `RegistreProgrammes.enregistrer`, `racines.FICHIER_RADIO`.
- Produces (`serveur/ouverture.py`) :
  - `class OuvertureInvalide(ValueError)` (phrase française), `class DejaOuverte(Exception)`
  - `MAX_EMISSIONS = 4`, `HEURE_DEBUT_NOUVEAU = "17:00"`, `THEME_DEFAUT = ""` (Carte Blanche au thème du jour)
  - `propositions_playlists(donnees: Path, jour: date) -> list[dict]` : lit **en lecture seule** le registre du Directeur
    (`RegistreProgrammes(donnees).liste(jour)`, type `playlist`) et rend `[{"id", "nom", "contenu": dict, "origine":
    "directeur"}]`, complété par `decouverte`, `classiques`, `thematique` (`"origine": "defaut"`) s'ils manquent ; registre
    du Directeur illisible ou absent : les trois par défaut seulement (journalisé). Seul point du code d'un autre compte
    qui lit la racine du Directeur ; il ne lit que `programmes.json`.
  - `valider_brouillon(corps: dict, propositions: list[dict]) -> dict` : `{"emissions": [{"debut": "HH:MM",
    "duree_min": 10..360, "jours": [..JOURS]}] (0 à 4), "playlists": [{"id": <id d'une proposition>, "actif": bool,
    "theme"?: str ≤ 120}], "spotify_relie": bool}` ; une proposition absente du brouillon vaut `actif: true` (cochée par
    défaut) ; id inconnu ou champ inconnu refusés.
  - `lire_brouillon(racine) -> dict | None`, `ecrire_brouillon(racine, brouillon) -> None` (`<racine>/assistant.json`)
  - `ouvrir(racine: Path, brouillon: dict, maintenant: datetime) -> dict` : refuse si `radio.json` existe
    (`DejaOuverte`) ; écrit dans cet ordre la surcharge des réglages (émissions dérivées du brouillon : `id`, `profil`
    selon le ruling, `periode` = début, début + durée, `ton` et `chroniqueurs` des défauts, `jours`, `duree_cible_s` ;
    `preparation.heure_debut` = `HEURE_DEBUT_NOUVEAU` ; `lots.activee` vrai si une playlist l'est), puis la reprise des
    programmes, puis chaque playlist proposée posée par `RegistreProgrammes.enregistrer` avec la définition copiée
    (`copy.deepcopy`, ressources du Directeur remises par défaut selon le ruling) et son activation, le thème du
    brouillon s'il y en a un, puis
    **en dernier** `radio.json` `{"ouverte_le": ISO}` ; une erreur avant la fin laisse la radio fermée et ne double
    rien au nouvel essai (reprise idempotente). Rend la vue de `GET /programmes`.
  - `deplacer_racine_supprimee(donnees, compte, maintenant) -> Path | None` (ruling suppression).
- Routes (contexte du compte ; permises avant ouverture) :
  - `GET /radio` → `200 {"ouverte": bool, "ouverte_le": ISO|null, "brouillon": {...}|null, "propositions":
    [{"id", "nom", "origine", "de", "resume"}]}` (`de` : nom affiché du compte du Directeur au registre, `null` pour
    `origine: defaut` ; `resume` : une phrase française tirée de la définition, ex. « 1 h, découvertes,
    chaque jour » ; Directeur : ouverte, sans brouillon ni propositions)
  - `PUT /radio/brouillon` → 200 brouillon validé (400 phrase) ; 409 « Votre radio est déjà ouverte. » si ouverte
  - `POST /radio/ouvrir` (corps = brouillon complet) → `201 {"ouverte": true, "programmes": [...]}` ; 400 ; 409
    « Votre radio est déjà ouverte. »
- `GET /compte` gagne `"radio_ouverte": bool` et `"spotify_client_id": str | null` (`SPOTIFY_CLIENT_ID` lu au démarrage,
  passé à `creer_serveur(spotify_client_id=…)` ; jamais journalisé).
- `POST /admin/comptes` crée le dossier de la racine (vide) ; journal `rappel Spotify : ajouter <identifiant> à la liste
  des utilisateurs du tableau de bord développeur`. `DELETE /admin/comptes/<id>` : registre et sessions comme à l'étape 1,
  puis `deplacer_racine_supprimee`, `contextes.oublier(id)` ; réponse `{"supprime": id, "donnees": "déplacées"}`.

- [ ] **Step 1: écrire les tests**

```python
def test_ouvrir_cree_le_jeu_de_depart(self):
    r = ouverture.ouvrir(self.racine, BROUILLON_DEUX_EMISSIONS, MAINTENANT)
    ids = {p["id"] for p in r["programmes"]}
    self.assertLessEqual({"matin", "soir", "decouverte", "classiques", "thematique"}, ids)   # + celles du Directeur
    self.assertEqual(noms(r)["classiques"], "Mes favoris")
    self.assertTrue(racines.radio_ouverte(self.d, "c1"))
    self.assertEqual(charger_reglages(self.racine).heure_debut_preparation, "17:00")

def test_playlists_du_directeur_copiees(self):      # décision du Directeur
    # Directeur : instantane_comptes.preparer_donnees + une playlist « MARQUEUR-PLAYLIST » ; ouverture de c1 sans rien décocher :
    # c1 a toutes les playlists du Directeur (mêmes ids, contenus égaux hors ressources remises par défaut), actives
    avant = inventaire.inventorier(self.d, exclure=("comptes/",))
    ouverture.ouvrir(self.racine, BROUILLON_SANS_CHOIX, MAINTENANT)
    self.assertEqual(inventaire.inventorier(self.d, exclure=("comptes/",)), avant)     # rien du Directeur touché
    # aucun lot, série, historique, goût du Directeur sous comptes/c1 (seul programmes.json porte ses définitions)

def test_copie_independante(self):                   # PUT /programmes/<id> par c1 : registre du Directeur inchangé ; DELETE idem
def test_playlist_decochee_inactive(self):
def test_registre_du_directeur_illisible_trois_par_defaut(self):
def test_zero_emission_seulement_des_playlists(self):
def test_brouillon_invalide_phrases(self):          # 5 émissions, "25:00", durée 0, champ inconnu : phrases exactes
def test_ouvrir_deux_fois(self):                     # Review Focus 4 : DejaOuverte, inventaire inchangé
def test_ouverture_interrompue_reprend(self):        # panne simulée avant radio.json : radio fermée ; 2e essai : pas de doublon
def test_rien_n_est_genere_avant_ouverture(self):    # aucun fichier sous textes/, voix/, manifestes/, lots/
def test_http_brouillon_puis_ouverture(self):        # PUT /radio/brouillon, GET /radio, POST /radio/ouvrir 201, GET /programmes 200
def test_compte_porte_radio_ouverte_et_client_id(self):   # valeur factice "client-factice-0001" ; Directeur : radio_ouverte vrai
def test_suppression_deplace_la_racine(self):        # dossier sous comptes/supprimes/, plus de comptes/c1 ; id c1 jamais réutilisé
def test_directeur_inchange(self):                   # instantanés
```

- [ ] **Step 2: lancer au serveur** `tests.test_ouverture`. Attendu : FAIL.
- [ ] **Step 3: implémenter** `serveur/ouverture.py`, les routes, les ajouts à `GET /compte` et aux routes admin.
- [ ] **Step 4: lancer au serveur** `tests.test_ouverture tests.test_http_contexte tests.test_http_comptes
  tests.test_programmes_reprise tests.test_instantane_comptes`. Attendu : OK.
- [ ] **Step 5: commit** `Comptes 2, tâche 5 : ouverture de la radio d'un compte`.

---

### Task 6: assemblage des services par compte

**Files:**
- Create: `serveur/assemblage_comptes.py`, `tests/test_assemblage_comptes.py`
- Modify: `serveur/app.py` (`assembler`, `main`), `serveur/recherche.py` / `serveur/recherche_emission.py` (construction
  par racine si nécessaire)

**Interfaces:**
- Consumes: `construire_dependances` (inchangé), `MoteurEcriture.pour_compte`, `FabriqueVoix.pour_compte`, `Racines`,
  `ServicesCompte`, `generation_lots.construire`, `illustrations.construire`.
- Produces (`serveur/assemblage_comptes.py`) :
  - `@dataclass class AssemblageCompte: racines; preparation; planificateur; preparations; lots; collecteur; services:
    ServicesCompte; illustrateur`
  - `class AssembleurComptes(dep, commun: Path, *, verrou_images: threading.Lock)` :
    `directeur(assemblage_actuel) -> AssemblageCompte` (enveloppe les objets construits par `assembler` **sans en créer
    d'autres** : le Directeur garde ses instances) ; `pour(racines: Racines) -> AssemblageCompte` (autre compte : vue du
    moteur avec sa propre `RecherchesParEmission` et `construire_recherche(moteur_vue, racine, collecteur)`, vue de la
    fabrique, `AlerteCollecteur(AlerteJournal(racine))`, `Preparation(racine, …, commun=commun)`, `GenerateurLots`,
    `Planificateur(racine, preparation.preparer, …, debut_calcule=lambda d: production.debut_calcule(racine, d, commun,
    partage()), lots=…)` **non démarré**, `Preparations`, `ServiceGenres`/`ServicePoids` sur la racine avec l'appelant du
    moteur vue, `PistesImportees.pour_donnees(racine)`, `EchantillonsHabillage` sur le cache commun, illustrateur sur
    `StockageSeries(racine)` prenant `verrou_images` autour de chaque demande d'image) ;
    `services(racines) -> ServicesCompte` (pour `Contextes`).
  - `partage` : appelable fourni par le planificateur central (tâche 7) ; défaut `lambda: 1`.
- `app.main` : `assembler` inchangé pour le Directeur ; `AssembleurComptes` construit seulement si `dep` existe ;
  `creer_serveur(..., services_compte=assembleur.services)` ; le démarrage des planificateurs passe à la tâche 7 (jusque-là
  `assemblage.planificateur.demarrer()` reste tel quel).

- [ ] **Step 1: écrire les tests** (faux `dep` : faux moteur, fausse fabrique, faux Spotify des tests existants)

```python
def test_directeur_garde_ses_instances(self):        # directeur(a).preparation is a.preparation, etc.
def test_compte_ecrit_chez_lui(self):                 # preparer(jour) de c1 : manifestes/, textes/, voix/ sous comptes/c1 ;
                                                      # rien de nouveau hors comptes/c1 sauf cout.jsonl, ecriture*.lock, cache/
def test_alertes_de_c1_chez_c1(self):                 # une alerte levée par c1 absente de /alertes du Directeur
def test_recherche_de_c1_chez_c1(self):               # faits/ sous comptes/c1
def test_illustrations_une_a_la_fois(self):           # deux illustrateurs, faux client lent : jamais deux demandes simultanées
def test_planificateur_de_c1_non_demarre(self):       # aucun fil lancé par pour()
def test_directeur_inchange(self):                    # instantane_preparation identique
```

- [ ] **Step 2: lancer au serveur** `tests.test_assemblage_comptes`. Attendu : FAIL.
- [ ] **Step 3: implémenter** `serveur/assemblage_comptes.py` et le branchement dans `app.py`.
- [ ] **Step 4: lancer au serveur** `tests.test_assemblage_comptes tests.test_http_contexte tests.test_preparation
  tests.test_lots_planification tests.test_illustrations tests.test_instantane_preparation`. Attendu : OK (hors l'erreur
  préexistante connue d'illustrations).
- [ ] **Step 5: commit** `Comptes 2, tâche 6 : services assemblés par compte`.

---

### Task 7: planificateur central

**Files:**
- Create: `serveur/planificateur_central.py`, `tests/test_planificateur_central.py`
- Modify: `serveur/app.py` (démarrage/arrêt), `serveur/generations.py` (`echeance_menacee`, phrases des attentes et de
  l'alerte), `docs/api.md`

**Interfaces:**
- Consumes: `AssembleurComptes.directeur/pour`, `RegistreComptes.lister`, `radio_ouverte`, `guichets.attentes`,
  `Planificateur.tour/tour_lots/_ne_pas_compter_la_relance`, `generations.etat_des_generations`.
- Produces (`serveur/planificateur_central.py`) :
  - `class PlanificateurCentral(donnees: Path, registre: RegistreComptes, assembleur: AssembleurComptes, directeur:
    AssemblageCompte | None, *, intervalle_s=30.0, maintenant=None)` :
    `comptes_actifs() -> list[str]` (`defaut` s'il a un planificateur, puis les comptes `actif` à radio ouverte, ordre du
    registre ; registre illisible : la liste précédente, journalisé une fois) ;
    `tour_tous() -> None` (un passage : met à jour la liste ; pour chaque compte sans fil d'émissions en cours, lance
    `planificateur.tour()` dans un fil nommé `planificateur-<id>` ; idem `tour_lots()` dans `planificateur-lots-<id>` ;
    puis `verifier_echeances()`) ; `partage(diffusion: date) -> int` (comptes actifs ayant une émission ce jour-là, ≥ 1) ;
    `verifier_echeances() -> None` (alerte `echeance-menacee` une fois par (compte, diffusion, émission)) ;
    `demarrer()`, `arreter(delai_s=10.0)` (pour chaque planificateur : `_ne_pas_compter_la_relance()`, attente des fils
    comme aujourd'hui).
  - Compte désactivé, supprimé ou dont la radio n'est plus ouverte : plus aucun tour lancé ; un fil en cours termine
    son appel (la préparation s'arrête au prochain point où elle relit son état : aucune écriture dans une racine
    déplacée — `Preparation` vérifie l'existence de sa racine avant chaque lot et lève `CompteRetire` sinon, rattrapé
    sans alerte).
- Produces (`serveur/generations.py`) : `echeance_menacee(donnees, instant) -> list[str]` (phrases « La préparation de
  <nom> risque d'être en retard d'environ N min. » pour les éléments dont `fin_prevue` dépasse `echeance`) ; les éléments
  « en cours » d'un compte qui attend au guichet portent `raison` = phrase de `guichets.attentes`.
- `app.main` : `PlanificateurCentral(...).demarrer()` remplace `assemblage.planificateur.demarrer()` ; arrêt symétrique.

- [ ] **Step 1: écrire les tests** (horloge injectée, faux assembleur, `tour_tous()` appelé à la main, fils joints)

```python
def test_un_seul_compte_meme_suite_que_l_instantane(self):
    # rejoue la simulation de tests.instantane_preparation via tour_tous() : même "planification" et même planificateur.json
def test_deux_comptes_preparent_en_meme_temps(self):     # faux preparer bloquant : deux fils planificateur-defaut et -c1 vivants
def test_textes_serialises_si_une_place(self):            # faux moteur passant par le guichet : jamais deux appels simultanés
def test_attente_du_guichet_dans_generations(self):       # Review Focus 3 : raison « En attente : … » pour c1, aucun échec compté
def test_compte_desactive_pendant_la_preparation(self):   # plus de tour après désactivation ; racine déplacée : CompteRetire, rien écrit
def test_redemarrage_reconstruit_depuis_les_etats(self):  # planificateur.json de chaque racine : « interrompu » repris
def test_partage_avance_le_depart(self):                  # deux comptes avec émission le 11 : partage == 2 ; seul : 1
def test_echeance_menacee_une_alerte(self):
def test_registre_illisible_garde_la_liste(self):
```

- [ ] **Step 2: lancer au serveur** `tests.test_planificateur_central`. Attendu : FAIL.
- [ ] **Step 3: implémenter** selon les interfaces.
- [ ] **Step 4: lancer au serveur** la **suite complète**. Attendu : OK hors l'erreur préexistante connue.
- [ ] **Step 5: commit** `Comptes 2, tâche 7 : planificateur central, comptes en parallèle`.

---

### Task 8: application — Spotify par compte et changement de compte

**Files:**
- Create: `lib/spotify/stockage_par_compte.dart`, `lib/ecrans/aide_spotify.dart`, `test/spotify/stockage_par_compte_test.dart`
- Modify: `lib/etat/connexion.dart`, `lib/spotify/liaison.dart`, `lib/spotify/lecture_spotify.dart`,
  `lib/ecrans/spotify_section.dart`, `lib/ecrans/liste_titres_serie.dart`, `lib/services/fabrique_morceaux.dart`,
  `lib/spotify/source_pochettes.dart`, `lib/etat/fin_de_session.dart`, `lib/etat/reglages_locaux.dart`

**Interfaces:**
- Consumes: `GET /compte` → `id`, `radio_ouverte`, `spotify_client_id` (tâche 5).
- Produces :
  - `class StockageSecretPrefixe implements StockageSecret` (`StockageSecretPrefixe(StockageSecret base, String compte)`) :
    clés `compte.<id>.<clé>` ; pour `defaut` aucun préfixe (clés actuelles du Directeur).
  - `ConnexionEtat.stockageSpotify` (getter : `StockageSecretPrefixe(stockage, compte?['id'] ?? 'defaut')`),
    `bool get radioOuverte` (`compte?['radio_ouverte'] != false`), `String get spotifyClientIdService`.
  - `LiaisonSpotify(..., clientIdService: String Function()? )` : `clientId()` rend le Client ID stocké, sinon celui du
    service ; `spotify_section` cache le champ « Client ID » quand celui du service existe (il reste modifiable sous
    « Avancé »).
  - `class ErreurSpotifyNonAutorise extends ErreurSpotify` levée par `LectureSpotify` sur le refus du ruling ;
    `AideSpotify` (dialogue) : « Ce compte Spotify n'est pas encore autorisé pour la radio. Demandez à l'administrateur de
    l'ajouter. » puis le mode opératoire de la spec (lien https://developer.spotify.com/dashboard, « Settings », onglet
    « User Management », nom et adresse du compte Spotify, enregistrer).
  - Les quatre lieux qui construisent `LiaisonSpotify` utilisent `etat.connexion.stockageSpotify`.
  - `oublierSessionLocale()` (appelée au changement de compte) ajoute : `LiaisonSpotify.oublierAcces()`,
    `ReglagesLocaux.oublierReprises()` (efface `reprise_lot`, `reprise_serie`).

- [ ] **Step 1: écrire les tests**

```dart
test('defaut : clés sans préfixe (téléphone du Directeur inchangé)', () async { ... });
test('c1 : clés préfixées, jamais lues par defaut', () async { ... });
test('Client ID du service utilisé si aucun n’est stocké', () async { ... });
test('403 « not registered » : ErreurSpotifyNonAutorise', () async { ... });          // MockClient
testWidgets('refus non autorisé : aide avec le lien du tableau de bord', ...);
test('changement de compte : aucun jeton Spotify du compte précédent', () async { ... });   // Review Focus 5
test('changement de compte : reprises de lecture effacées', () async { ... });
```

- [ ] **Step 2: lancer au serveur** `flutter test test/spotify/stockage_par_compte_test.dart`. Attendu : FAIL.
- [ ] **Step 3: implémenter** selon les interfaces.
- [ ] **Step 4: relancer au serveur** ce fichier plus `test/widget_test.dart test/ecrans/session_securite_test.dart
  test/etat/connexion_comptes_test.dart`. Attendu : `All tests passed!`
- [ ] **Step 5: commit** `Comptes 2, tâche 8 : Spotify par compte et changement de compte`.

---

### Task 9: application — assistant de premier paramétrage

**Files:**
- Create: `lib/etat/assistant.dart`, `lib/ecrans/assistant_ecran.dart`, `test/ecrans/assistant_test.dart`
- Modify: `lib/api/client_api.dart`, `lib/app.dart`

**Interfaces:**
- Consumes: routes `/radio`, `/radio/brouillon`, `/radio/ouvrir` (tâche 5) ; `LiaisonSpotify.relierEtConstruire`,
  `ClientApi` `PUT /gouts` ; `AideSpotify` (tâche 8).
- Produces :
  - `ClientApi.radio()`, `ClientApi.enregistrerBrouillon(Map<String, dynamic>)`, `ClientApi.ouvrirRadio(Map<String, dynamic>)`
  - `class AssistantEtat extends ChangeNotifier` : `brouillon`, `etape` (0 Spotify, 1 Émissions, 2 Playlists, 3
    Récapitulatif), `charger()` (reprend le brouillon du service), `enregistrer()` (à chaque « Suivant »), `ouvrir()`.
  - `AssistantEcran` : étape 1 « Votre Spotify » (bouton « Relier Spotify » → `relierEtConstruire` puis `PUT /gouts` ;
    `spotify_relie` vrai ; refus non autorisé → `AideSpotify` ; « Plus tard » permis, la radio s'ouvre sans goûts) ;
    étape 2 « Vos émissions » : nombre 0 à 4, pour chacune heure de début, durée, jours, avec les sélecteurs de
    `ProgrammeFormulaire` (`_choixHeureReel` rendu public `choisirHeure`) ; étape 3 « Vos playlists » : une ligne par
    proposition de `GET /radio` (nom, `resume`, interrupteur **coché par défaut** ; mention « Comme sur la radio de
    <de> » pour `origine: directeur`, `de` = nom affiché du Directeur rendu par le service dans chaque proposition, jamais
    écrit dans le code), champ « Thème »
    pour `thematique` (vide = « Carte Blanche, un thème par jour ») ; texte « Vous pourrez les modifier ou les supprimer
    ensuite dans Programmes. » ; récapitulatif,
    bouton « Ouvrir ma radio » → `POST /radio/ouvrir`, puis `connexion.majCompte` (`radio_ouverte` vrai) et la coque.
    Texte sous le bouton : « Les premières émissions arrivent à la prochaine préparation. »
  - `AppEmission.home` : configurée, pas `doitChanger`, `!radioOuverte` → `AssistantEcran` ; sinon comme aujourd'hui.

- [ ] **Step 1: écrire les tests**

```dart
testWidgets('compte neuf : l’assistant remplace la coque', ...);
testWidgets('Directeur : jamais d’assistant', ...);
testWidgets('assistant : reprise du brouillon', ...);          // Review Focus 4 : GET /radio rend etape 2, l’écran s’y ouvre
testWidgets('émissions : 0 à 4, heure et durée envoyées', ...);
testWidgets('playlists : propositions du Directeur cochées par défaut, décocher envoie actif false', ...);
testWidgets('playlists : sans registre du Directeur, Découverte, Mes favoris, Thématique', ...);
testWidgets('ouvrir : POST /radio/ouvrir puis la coque', ...);
testWidgets('409 déjà ouverte : la coque, sans erreur', ...);
testWidgets('Spotify plus tard : ouverture permise', ...);
```

- [ ] **Step 2: lancer au serveur** `flutter test test/ecrans/assistant_test.dart`. Attendu : FAIL.
- [ ] **Step 3: implémenter** selon les interfaces.
- [ ] **Step 4: relancer au serveur** ce fichier plus `test/widget_test.dart test/ecrans/coque_test.dart`. Attendu :
  `All tests passed!`
- [ ] **Step 5: commit** `Comptes 2, tâche 9 : assistant de premier paramétrage`.

---

### Task 10: application — administration de l'étape 2

**Files:**
- Create: `test/ecrans/comptes_admin_etape2_test.dart`
- Modify: `lib/api/client_api.dart`, `lib/ecrans/comptes_admin_ecran.dart`

**Interfaces:**
- Consumes: `GET/PUT /admin/reglages-globaux` (tâche 3), `GET /admin/consommation` (tâche 4), réponse de `DELETE
  /admin/comptes/<id>` (tâche 5).
- Produces :
  - `ClientApi.reglagesGlobaux()`, `ClientApi.modifierReglagesGlobaux(int textesParalleles)`,
    `ClientApi.consommationParCompte()`
  - `ComptesAdminEcran` : section « Réglages communs » (« Écritures en parallèle » : 1 ou 2, aide « 2 seulement après la
    mesure de la mémoire ») ; consommation du mois par compte sous chaque compte (« 3,20 $ ce mois, 41 appels ») ; après
    création réussie, dialogue « Dernière étape pour <nom> » avec le mode opératoire Spotify de la spec et le lien
    (bouton « Ouvrir le tableau de bord Spotify » par `Ouvreur`) ; confirmation de suppression : « Supprimer le compte
    <nom> ? Ses sessions seront fermées et ses données mises de côté sur le serveur. »

- [ ] **Step 1: écrire les tests**

```dart
testWidgets('réglages communs : lecture et passage à 2', ...);
testWidgets('consommation affichée par compte', ...);
testWidgets('création : dialogue du rappel Spotify avec le lien', ...);
testWidgets('suppression : nouveau texte de confirmation', ...);
```

- [ ] **Step 2: lancer au serveur** `flutter test test/ecrans/comptes_admin_etape2_test.dart`. Attendu : FAIL.
- [ ] **Step 3: implémenter.**
- [ ] **Step 4: relancer au serveur** la suite Flutter complète (`flutter analyze && flutter test`). Attendu : aucune
  erreur d'analyse nouvelle, `All tests passed!`
- [ ] **Step 5: commit** `Comptes 2, tâche 10 : administration de l'étape 2`.

---

### Task 12: application — plusieurs comptes Spotify par utilisateur (ajout du Directeur du 2026-12-10, à exécuter après la tâche 8 et avant la tâche 11)

**Demande du Directeur :** « J'ai changé de compte Spotify et cela lance toujours Spotify sur mon premier compte. Je souhaite,
pour un même utilisateur, pouvoir lier plusieurs comptes Spotify et sélectionner vers lequel on reverse la musique. » Décision :
le compte choisi sert à **lancer la musique** ; les **goûts** (likes, profil) restent ceux du compte Spotify **principal**
(le premier lié), avec une case « ce compte alimente mes goûts » par compte, décochée par défaut pour les suivants.

**Causes constatées du défaut actuel (à corriger toutes les deux) :** (1) la liaison par le navigateur du téléphone réutilise la
session Spotify déjà ouverte et reprend le premier compte sans le dire ; l'application n'affiche jamais quel compte est lié ;
(2) le lecteur intégré (`PontSpotifyWeb`, jeton du compte lié) est essayé d'abord, mais s'il échoue l'application bascule en
silence sur l'App Remote du Spotify du téléphone, connecté au premier compte (`lib/services/fabrique_morceaux.dart`,
`PontSpotifyBascule`).

**Files:**
- Create: `lib/spotify/comptes_spotify.dart`, `lib/ecrans/comptes_spotify_ecran.dart`, `test/spotify/comptes_spotify_test.dart`,
  `test/ecrans/comptes_spotify_ecran_test.dart`
- Modify: `lib/spotify/liaison.dart`, `lib/spotify/autorisation.dart`, `lib/spotify/lecture_spotify.dart` (lire `GET /v1/me` :
  `id`, `display_name`), `lib/ecrans/spotify_section.dart`, `lib/services/fabrique_morceaux.dart`,
  `lib/services/pont_spotify_bascule.dart`, `lib/spotify/synchro.dart`, `lib/etat/fin_de_session.dart`

**Interfaces:**
- Produces: `class CompteSpotify {String id; String nom; bool principal; bool alimenteGouts;}` ; `class ComptesSpotify` (au-dessus de
  `StockageSecretPrefixe`) : `Future<List<CompteSpotify>> liste()`, `Future<CompteSpotify> ajouter()` (autorisation avec
  `show_dialog=true` ; lit `/v1/me` pour l'identifiant et le nom affichés ; refuse un compte déjà lié : « Ce compte Spotify est déjà
  lié. »), `Future<void> choisirPourLaLecture(String id)`, `Future<void> retirer(String id)`, `Future<void> alimenteGouts(String id, bool)`,
  `String? idActif`. Clés par compte Spotify : `<préfixe du compte radio>spotify.<idSpotify>.rafraichissement` etc. ; le compte
  principal d'un téléphone existant est **migré sans perte** : ses clés actuelles (`spotify_rafraichissement`…) sont lues comme celles
  du premier compte lié (le Directeur ne perd pas sa liaison), son identifiant et son nom étant lus au premier lancement.
- `LiaisonSpotify` travaille toujours pour le compte ACTIF ; changer de compte actif vide les accès gardés en mémoire
  (`oublierAcces()`), arrête la lecture en cours et efface les reprises de lecture.
- Lecture : le lecteur intégré joue avec le jeton du compte actif ; **le repli sur l'App Remote du Spotify du téléphone n'est permis que
  si le compte connecté dans ce Spotify est le compte actif** (vérifier par `PontSpotifySdk` si l'API le permet ; sinon repli
  désactivé et message clair : « Le lecteur intégré n'a pas démarré pour le compte <nom>. Ouvrez Spotify, vérifiez que ce compte est
  connecté, ou choisissez un autre compte. ») ; jamais de bascule silencieuse vers un autre compte. L'écran affiche en permanence
  le nom du compte actif.
- **Encart « Spotify » (demande du Directeur du 2026-12-10) :** un seul écran/encart « Spotify » réunit TOUT ce qui concerne Spotify : comptes liés (nom, actif, principal), ajout/retrait, Client ID (replié sous « Avancé » tant que celui du service existe), état de la liaison et dernière synchronisation des goûts (« Mettre à jour »), lecteur utilisé (intégré / Spotify du téléphone) et son état, aide « compte non autorisé », abonnement Premium requis. Rien de Spotify ne reste dispersé ailleurs dans les paramètres (`spotify_section.dart` y est fondu ; les autres écrans y renvoient par un lien « Régler Spotify »).
- **Changement de compte de lecture facile, sans nouvelle acceptation (précision du Directeur du 2026-12-10) :** une fois un compte lié (autorisation donnée une seule fois), le choisir pour la lecture est un simple appui sur « Utiliser celui-ci » : aucun écran Spotify, aucune nouvelle autorisation, aucun mot de passe. Le jeton de rafraîchissement de chaque compte lié reste rangé sur le téléphone et sert au basculement. Seul un compte dont l'accès a été révoqué ou a expiré demande à être relié de nouveau, et uniquement lui, avec un message qui le dit (« Il faut relier de nouveau le compte <nom>. »). Les comptes Spotify liés et le choix du compte de lecture concernent **uniquement l'utilisateur actif** (celui qui est connecté sur le téléphone) : rangés sous son préfixe de compte (`StockageSecretPrefixe`), jamais partagés ni visibles d'un autre utilisateur, et jamais en réglage global.
- Goûts : la synchronisation (`synchro.dart`) n'utilise que les comptes cochés « alimente mes goûts » (le principal par défaut).

- [ ] **Step 1: écrire les tests** (noms exacts) : `ajouter : force l'écran de choix du compte (show_dialog)`, `ajouter : refuse un compte déjà lié`,
  `un téléphone existant : le compte actuel devient le principal sans perte`, `choisir : les accès du précédent sont oubliés et la
  lecture arrêtée`, `choisir : aucune autorisation Spotify n'est redemandée (le jeton gardé sert), basculement instantané`, `compte révoqué : seul ce compte demande une nouvelle liaison, les autres restent utilisables`, `retirer le compte actif : repasse au principal, jamais à un compte non choisi`, `retirer le dernier compte : liaison vide
  proprement`, `repli App Remote refusé quand le compte du téléphone n'est pas le compte actif : message, pas de lecture`, `goûts : seuls les
  comptes cochés sont synchronisés`, `changement de compte radio : aucun compte Spotify du compte précédent n'est visible`, widget `écran Mes comptes
  Spotify : noms, actif, principal, ajouter, utiliser, retirer (confirmation)`. Aucun jeton dans un journal, un message ou un test réel.
- [ ] **Step 2: lancer au serveur** puis voir échouer ; **Step 3: implémenter** ; **Step 4: relancer** ces fichiers plus `test/widget_test.dart`
  `test/ecrans/session_securite_test.dart test/etat/connexion_comptes_test.dart` et la suite complète à la fin.
- [ ] **Step 5: compilation de l'APK avec `--dart-define=HOTE_RETOUR=…`** (sinon l'adresse de retour Spotify devient `exemple.invalid` : erreur
  `redirect_uri` constatée le 2026-12-10) puis recette sur le téléphone : lier un second compte, voir son nom, le choisir, lancer un titre,
  vérifier dans Spotify que la lecture est sur ce compte.
- [ ] **Step 6: commit** `Comptes 2, tâche 12 : plusieurs comptes Spotify par utilisateur`.

---

### Task 13: application — refonte de l'ergonomie des paramètres (ajout du Directeur du 2026-12-10, après les tâches 9 et 12, avant la tâche 11)

**Demande du Directeur :** « On reverra l'UX des paramètres : la liste à la Prévert n'est pas claire et risque de mauvais paramétrage. »
Cette tâche est d'abord une **conception à valider par le Directeur sur maquette**, puis un chantier d'implémentation : rien n'est codé avant
son accord sur la maquette (compte d'abord, code ensuite).

- [ ] **Step 1: inventaire** de tout ce qui est réglable dans l'application (écrans `reglages_ecran.dart`, `spotify_section.dart`, `mes_voix_ecran.dart`,
  `comptes_admin_ecran.dart`, `enfants_ecran.dart`, programmes, lots, séries, coûts…), avec pour chaque réglage : où il est, ce qu'il change,
  qui peut le changer (utilisateur / administrateur), s'il est dangereux (coût, arrêt de génération, suppression, filtre explicite), et son défaut.
- [ ] **Step 2: proposition de regroupement** : peu de rubriques claires (par exemple Mon compte, Spotify, Voix, Mes émissions et playlists, Coûts et
  abonnement, Enfants, Administration réservée au Directeur), réglages courants visibles et réglages rares sous « Avancé », phrases claires
  (ce que ça change, valeur recommandée), valeurs dangereuses protégées (confirmation avec conséquence écrite, jamais d'enregistrement
  automatique d'une valeur à risque), validation à l'enregistrement avec message en français, bouton « Rétablir les valeurs recommandées ».
  Livrable : un document de conception `docs/superpowers/specs/AAAA-MM-JJ-ux-parametres-design.md` et **une maquette** (écrans de la
  navigation et de deux rubriques) montrée au Directeur ; **attendre son accord**.
- [ ] **Step 3 (après accord) : plan d'implémentation détaillé** et exécution par tâches, tests widget par rubrique, aucun réglage perdu
  (chaque réglage de l'inventaire retrouvé à sa nouvelle place : test de couverture par l'inventaire), compilation de l'APK avec
  `--dart-define=HOTE_RETOUR=…`.

---

### Task 14: préférences à la création de la radio et playlists de démarrage copiées (ajouts du Directeur du 2026-12-10, après les tâches 9 et 13, avant la tâche 11)

**Demande du Directeur (verbatim)** : « dans l'interface de création de compte, on rajoute une étape de récupération des préférences pour pouvoir transmettre les poids dès la première génération. »

**Constat qui commande la conception** (journal du 2026-12-10, compte test1) : la génération d'un compte démarre dès l'ouverture de sa radio (ses lots, quelques secondes après). Les routes `/gouts*` ne sont pas disponibles avant l'ouverture (seules les routes de `/radio` le sont). Les préférences doivent donc être **saisies avant l'ouverture et écrites par l'ouverture elle-même, avant que le planificateur voie le compte**, sinon la première génération part sans poids.

**Conception retenue (à confirmer par le Directeur, défauts proposés)**
- Service : le brouillon de radio porte un bloc `gouts` facultatif (genres voulus/refusés avec poids 0–100 %, artistes préférés) ; l'ouverture l'écrit dans les goûts du compte, en même temps que le reste, avant la mise en service du compte (même atomicité que `radio.json` écrit en dernier). Mêmes validations que `PUT /gouts` et `PUT /gouts/genres` ; blocs absents = comportement actuel (aucun changement).
- Application : une étape « Vos goûts » dans l'assistant (Task 9), entre le choix des playlists et l'ouverture : catalogue de genres (`GET /genres/catalogue`) avec curseurs de poids, genres refusés, artistes préférés ; « Passer » possible ; reprise après interruption comme les autres étapes.
- Si un compte Spotify est déjà lié à ce moment, proposer de partir de ses « j'aime » : hors de cette tâche (dépend de la tâche 12), proposé seulement en option.
- **Décision du Directeur (2026-12-10, verbatim)** : « et on copie les playlists demandées (pas forcément les radios par contre). on ne copie les playlists que du jour de la création du compte et pas celle d'avant. » Conséquences : (1) à l'ouverture, pour chaque **playlist** choisie dans l'assistant, le lot **généré du compte maître pour le jour de la création du compte** (date de Paris du moment de l'ouverture) est copié dans la racine du compte, comme copie indépendante, pour que la playlist soit jouable tout de suite ; (2) **jamais** une émission (« radio »), jamais un lot d'un jour antérieur, jamais la playlist enfants, ni séries, historique, goûts, jetons du maître ; (3) si le maître n'a pas de lot prêt pour ce jour pour une playlist demandée, rien n'est copié pour elle (le compte génère le sien, sans erreur) ; (4) à partir du lendemain, le compte génère ses propres lots avec ses préférences ; (5) la copie est écrite **avant** la mise en service du compte (avant que le planificateur ne le voie, pour qu'il ne régénère pas un lot déjà présent) ; (6) le Directeur voit « Playlists reprises du <date> » dans l'assistant (consentement explicite : ces lots viennent de ses goûts) et peut décocher la copie par playlist ; (7) coût de la copie (fichiers audio et pochettes) borné et vérifié, copie atomique, reprise sûre après interruption.

**Tests (au minimum)** : un compte ouvert avec préférences a ses poids dans ses goûts **avant** le premier passage du planificateur (test d'ordre) ; sans préférences, comportement inchangé (instantanés identiques) ; préférences invalides refusées avec message en français ; l'étape reprend après redémarrage de l'application ; aucune préférence du Directeur n'est visible ou copiée ; seuls les lots de playlists demandées du jour de création sont copiés (aucune émission, aucun lot antérieur, pas la playlist enfants) ; sans lot prêt côté maître : rien copié, pas d'erreur ; l'ouverture n'est jamais bloquée par la copie ; un lot copié n'est pas régénéré par le planificateur.

### Task 15: catalogue enfants élargi (demande du Directeur du 2026-12-10)

**Demande (verbatim)** : « Et regarde plus large pour prendre en compte un maximum de musique pour enfant ! C'est moi qui vérifie pour ceux de tous et chacun pourra rajouter ses musiques pour son / ses enfants. »
**Constat** : le catalogue livré (commit 0d3e170) = 61 albums, contrôlés le 2026-12-10 : 53 « sûr » vérifiés, 8 « proposé » (série attendue différente du nom réel). `outils.catalogue_enfants chercher` n'a que 4 requêtes fixes (berceuses, comptines, contes pour enfants, yoga enfants) + noms de séries.
**À faire** : élargir fortement les requêtes de `chercher` (séries, artistes, thèmes d'enfance : animaux, dinosaures, voitures, princesses, nuit/dodo, voyage en voiture, anniversaire, fêtes, apprentissage, langues, instruments, classique pour enfants, bande originale jeunesse, etc.), tout entre en « proposé » non vérifié, listé nommément ; le Directeur coche seul (aucune liste d'artistes de confiance) ; filtre explicite inchangé ; chacun peut ajouter ses albums pour ses enfants (existe : sources « ajoutées », par compte : à vérifier que c'est bien propre à l'utilisateur). Les 8 déclassés : le Directeur décide.

### Task 16: thèmes d'émission larges et mot libre (demande du Directeur du 2026-12-10)

**Demande (verbatim)** : « concernant les types des émissions je souhaite que l'on voit large comme thème (littérature sport etc. Voit large et propose pleins de thèmes. L'utilisateur pourra lui aussi proposer des thèmes via un mot libre. »
**À faire** : un catalogue de thèmes d'émission très large (littérature, sport, cinéma, sciences, histoire, cuisine, voyage, jeux vidéo, technologie, économie, nature, humour, etc.) proposé à la création/édition d'une émission (assistant et paramètres), plus un champ « mot libre » ; le thème choisi pilote le contenu des chroniques (consigne de rédaction + sources) ; validations (longueur, caractères, refus du contenu inapproprié), limites par compte, jamais de blocage de génération. Conception à faire (brainstorming) avant le code : où le thème entre dans la préparation, quelles sources, coût.


**Conception validée par le Directeur le 2026-12-10 (« Go ! »), commune aux tâches 16 et 17** — état des lieux : `.superpowers/sdd/2026-12-09-comptes-utilisateurs-etape-2/themes-etat-des-lieux.md` (Emission_Trajet).
- Catalogue `serveur/themes_catalogue.json` par familles, chaque thème : `id`, `nom`, `famille`, `cible` (`emission` | `playlist` | `les_deux`), pour les playlists `sous_categorie` (`situation` | `type_de_son`), consigne facultative ; servi par `GET /themes/catalogue` (lecture, tout compte connecté). Large : émissions (littérature, sport, cinéma, séries, sciences, espace, histoire, géographie, cuisine, voyage, jeux vidéo, technologie, économie, nature, animaux, santé, humour, art, mode, auto-moto, bricolage, jardinage, société, psychologie, mythes…), playlists situations (route, sport, travail/concentration, soirée, endormissement, cuisine, ménage, voyage, réveil, pluie, plage, lecture…) et types de son (acoustique, électro, instrumental, années 70/80/90/2000, chill, rock, jazz, classique, rap…).
- Mot libre : 2 à 60 caractères imprimables, 8 mots au plus, texte brut, refus par `ephemeride.texte_suspect`, mots interdits et `noms_reels_interdits`, injection de consignes ; UN validateur partagé pour les trois entrées (assistant, programme, réglages) tolérant les anciennes valeurs (jamais de blocage de ce qui est déjà stocké), bornant aussi le `texte` des programmes à 120 caractères.
- Émission : `programme.themes = [{"id"}|{"libre"}]` (0 à 6) qui remplace `contenus` (devenu actif) ; à défaut `reglages.themes` s'applique ; entrée dans `planifier`/`_demande_titres` et rappels de segment, à l'intérieur d'un bloc balisé de données (jamais en clair) ; contrôle de dérive : au moins un sujet du plan reprend un mot du thème, sinon UNE reprise puis une alerte visible (jamais de blocage).
- Playlist : `thematique.themes` (0 à 3) sur tout programme playlist ; mode « par jour » = orientation donnée à `choisir_theme`, mode « fixe » = le thème lui-même ; passé à `generer_lot` pour tous les types (`_consigne_serie` le reçoit déjà) ; le thème fixe passe le filtre `_theme_refuse` ; le thème devient sujet de recherche web : budgets de recherche inchangés.
- Copie de démarrage (tâche 14) : aucun lot de la racine n'est copié pour un programme dont l'utilisateur a choisi un thème (étendre la règle de Carte Blanche).
- Limites par compte : ajouter la modification des thèmes aux limites (`limites_compte.py`) pour les comptes non administrateurs.
- Application : puces par famille + champ « Autre thème » à l'étape « Contenus et ton » des émissions, à l'étape musique des playlists, dans l'assistant et les paramètres ; mêmes composants ; le catalogue vient de `GET /themes/catalogue` (jamais écrit en dur).

### Task 17: thèmes de playlists larges (situation, type de son) et mot libre (demande du Directeur du 2026-12-10)

**Demande (verbatim)** : « Pareil pour les playlists si je crée une playlist je peux définir aussi un thème particulier (une situation / un type de son / etc). Pareil voit large pour les thématiques potentielles des playlists »
**À faire** : à la création d'une playlist, un thème particulier au choix dans un catalogue large (situations : route, sport, travail, soirée, endormissement, cuisine, ménage, voyage… ; types de son : acoustique, électro, instrumental, années 80…) plus un mot libre ; branché sur la thématique existante des playlists (`thematique`, modes par jour/fixe) ; mêmes validations et limites que la tâche 16.

### Task 11: recette de bout en bout avec les vraies données

Autorisations permanentes du Directeur : déployer le service, relancer, fusionner une PR de ce dépôt aux tests verts.
Tout ce qui n'est pas fait est écrit « non fait » ; l'étape n'est pas « terminée » sans cette recette. **[Directeur]**
marque ce que lui seul fait.

- [ ] **Step 0: garde-fous.** Sauvegarde datée du volume (hors `cache/`, espace disque vérifié) ; image actuelle gardée
  pour le retour arrière ; aucune préparation en cours ; déploiement entre deux segments, jamais autour de 17:00 ni la
  nuit.
- [ ] **Step 1: preuve sur une copie des vraies données.** Copie du volume ; avec `0f28d4e` puis `comptes-2` :
  `python -m tests.instantane_comptes --donnees <copie>` identiques ; relevés `serveur.inventaire` avant/après démarrage
  de `comptes-2` : aucun fichier modifié ni supprimé, seul `comptes/reglages_globaux.json` peut s'ajouter. Copie effacée.
- [ ] **Step 2: déploiement** (`py -3.12 lancer.py service deployer --dossier "C:\Users\maxim\Downloads\Emission_Trajet"`) ;
  routes de lecture du Directeur avant/après identiques hors champs horaires ; journal sans secret ; `/ecoute` 200.
- [ ] **Step 3: compte d'essai jetable** créé par le jeton de service : connexion, changement imposé, 409
  `radio_non_ouverte`, ouverture par `POST /radio/ouvrir`, puis **contrôle d'isolation route par route** avec sa session
  contre les vraies données (aucun marqueur du Directeur : noms de ses programmes, de ses chroniqueurs, d'un de ses lots ;
  identifiants de ses segments et lots → 404) ; suppression (racine déplacée sous `comptes/supprimes/`).
- [ ] **Step 4: APK `comptes-2`** construit au serveur ; **[Directeur]** l'installe ; son téléphone garde sa session, son
  Spotify (clés non préfixées) et ne voit jamais l'assistant.
- [ ] **Step 5: JellyMarg.** **[Directeur]** crée le compte dans « Comptes » (mot de passe provisoire tiré par l'écran,
  transmis par lui, jamais écrit ailleurs) ; **[Directeur]** l'ajoute au tableau de bord Spotify (mode opératoire du
  dialogue) ; **[JellyMarg]** installe l'APK, se connecte, change son mot de passe, suit l'assistant (Spotify relié, goûts
  envoyés, émissions choisies, playlists du Directeur proposées cochées) ; vérifier `GET /programmes` de son compte par le journal de l'application,
  jamais par ses identifiants.
- [ ] **Step 6: mesure du parallélisme.** Une préparation à la demande des deux comptes en même temps avec
  `textes_paralleles` = 1, puis = 2 : pic de mémoire du conteneur (`docker stats`), durée des textes, temps de réponse de
  FM_Stats `/sante` et d'une page lourde (comparés à une mesure sans préparation). Passer à 2 seulement si la mémoire
  reste sous 80 % de la limite et FM_Stats sans écart mesurable ; consigner les chiffres dans le compte rendu.
- [ ] **Step 7: une nuit réelle avec les deux comptes** : deux préparations parallèles, échéances tenues (ou alerte
  `echeance-menacee` vue dans « Générations »), voix à tour de rôle (journal), FM_Stats non ralenti (mesure), aucune donnée
  croisée (Générations, Programmes, Playlists de chacun) ; le lendemain : historique de JellyMarg seulement chez elle,
  Carte Blanche du Directeur conforme à ce qu'elle aurait été.
- [ ] **Step 8: compte rendu** au Directeur (heure de Paris) : fait, « non fait », mesures, valeur retenue de
  `textes_paralleles` ; PR des deux dépôts (`comptes-2`), fusion aux tests verts selon l'autorisation permanente.

---

## Auto-relecture (faite)

- **Couverture de la spec, étape 2** : racines par compte et fichiers communs (T2), réglages globaux (T3 `textes_paralleles`,
  T4 réglages de coût), planificateur central et guichets (T3, T7), parallélisme mesuré (T11 étape 6), clés Spotify par
  compte et Client ID fourni par le service (T5, T8), aide « compte non autorisé » (T8, T10), assistant (T5, T9),
  administration dans l'application (T10), compte JellyMarg et étape Spotify (T11), isolation route par route (T4, T11),
  historique « seulement pour celui qui l'a écouté » (historique par racine, T2/T4/T6), échéance menacée et attente
  visible (T3, T7), reprise au redémarrage (T7), consommation attribuée par compte (T2, T4), suppression avec données mises
  de côté (T5), playlists du Directeur copiées comme définitions à l'ouverture et cochées par défaut (décision du
  Directeur ajoutée après la rédaction : T5, T9), rebase sur la playlist pour enfants fusionnée d'abord (T1 Step 0).
  Volontairement hors étape : playlist partagée, enfants, accent anglais ; « vidange » (ruling).
- **Cohérence des noms** : `Racines`, `racine_compte`, `radio_ouverte`, `lire_reglages_globaux`, `pour_compte`,
  `TourDeRole`, `GuichetTextes`, `guichet_textes`, `attentes`, `ServicesCompte`, `ContexteCompte`, `Contextes.pour`,
  `ROUTES_AVANT_OUVERTURE`, `ouverture.ouvrir`, `AssembleurComptes.directeur/pour/services`, `PlanificateurCentral.tour_tous`,
  `echeance_menacee`, `StockageSecretPrefixe`, `stockageSpotify`, `ErreurSpotifyNonAutorise`, `AssistantEtat` : mêmes noms
  dans toutes les tâches.
- **Proportion** : les corps de fonctions sont laissés à l'exécutant ; seuls les noms, signatures, valeurs de la spec,
  phrases exactes et assertions sont fixés.
