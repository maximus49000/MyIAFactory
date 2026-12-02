# Génération 3D locale — plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un service permanent sur le serveur OVH qui transforme un texte en fichier GLB (texte → image → maillage) sur processeur, sans ralentir FM_Stats.

**Architecture:** Nouveau projet git privé `Generation_3D` (identifiant de service `generation-3d`), service HTTP en bibliothèque standard Python avec une file à un seul travail, deux « moteurs » interchangeables (image, maillage) derrière des interfaces minces. Déployé par le moteur de MyIAFactory comme service permanent ; seule modification côté MyIAFactory : une entrée dans `LIMITES_PAR_SERVICE`.

**Tech Stack:** Python 3.12, `unittest`, Docker (image construite au serveur), FLUX schnell quantifié (texte → image, CPU), TripoSR (image → maillage, CPU), `trimesh` (décimation, export GLB).

**Spec:** `docs/superpowers/specs/2026-12-02-generation-3d-locale-design.md` (lire avec `docs/serveur-services.md`).

## Global Constraints

- Conteneur `--read-only` ; écriture sous `/data` et `/tmp` (256 Mo, `noexec`) seulement ; utilisateur non root quelconque ; tous les caches (Torch, Hugging Face, noyaux compilés) sous `/data`.
- `GET /sante` répond 200 sans jeton dans les 120 s après le démarrage : **aucun modèle chargé avant** (chargement paresseux à la première génération). Toute autre route sans jeton : 401 ou 403. Jeton dans `SERVICE_JETON`, port dans `SERVICE_PORT`, données dans `SERVICE_DONNEES`.
- Une seule génération à la fois ; `OMP_NUM_THREADS` égal au nombre de processeurs accordés.
- `.factory/service.json` : clés `nom` = `generation-3d`, `dockerfile`, `port_interne`, `sante`, `donnees` = `/data`, `variables`, `secrets` (16 Ko max).
- Poids de modèles jamais dans le dépôt ; poids sans accès restreint de préférence ; si un jeton Hugging Face est nécessaire, secret déclaré `HF_JETON`.
- Maillage décimé à environ 50 000 faces par défaut, couleurs par sommets, export GLB.
- Dépôt privé ; sa création et le premier push demandent l'accord du Directeur sur le moment.
- Les tests tournent **sur le serveur**, jamais au poste (règle permanente du Directeur) ; repli au poste seulement si le serveur est injoignable, et le dire.
- Aucun identifiant réel (IP, clé, jeton) dans un dépôt.

## Review Focus

- Texte vide, ou de plus de 1000 caractères, ou non ASCII : 400 avec un message clair, jamais un plantage de la file.
- `POST /generations` pendant qu'une génération tourne : accepté en file (jusqu'à 5 en attente), au-delà 429.
- `GET /generations/<id>` avec un id forgé (`../`, absolu, très long) : 404, jamais un fichier hors de `/data`.
- Redémarrage ou redéploiement pendant un travail : le travail passe à `echec` (« interrompu »), la file repart saine.
- `/data` qui se remplit : on ne garde que les 20 générations les plus récentes ; un disque plein donne `echec`, pas un service mort.
- Téléchargement de poids impossible (réseau, jeton absent) : `echec` avec la cause, `/sante` reste 200.

---

## File Structure (projet `Generation_3D`, dossier frère de MyIAFactory)

```
.factory/service.json        la déclaration du service
Dockerfile                   image : Python 3.12, dépendances épinglées, utilisateur ordinaire
serveur/app.py               point d'entrée : lit l'environnement, démarre le serveur HTTP
serveur/http.py              routes, authentification par jeton, validation des entrées
serveur/file.py              la file : un travail à la fois, états, persistance sous /data, nettoyage
serveur/moteurs.py           interfaces MoteurImage / MoteurMaillage et assemblage de la chaîne
serveur/moteur_image.py      texte → PNG (FLUX schnell quantifié, CPU)
serveur/moteur_maillage.py   PNG → GLB (TripoSR, décimation, export)
tests/                       test_http.py, test_file.py, test_chaine.py, test_moteurs_reels.py
```

### Task 1: Squelette du service (santé, jeton, validation)

**Files:** Create `.factory/service.json`, `serveur/app.py`, `serveur/http.py`, `tests/test_http.py`.

**Interfaces:**
- Produces: `serveur.http.creer_serveur(jeton: str, file: FileGenerations, port: int) -> ThreadingHTTPServer` ; `FileGenerations` est défini en tâche 2 (en tâche 1, un faux).

- [ ] **Step 1:** Écrire `tests/test_http.py` : `test_sante_sans_jeton_200`, `test_racine_sans_jeton_401`, `test_post_sans_jeton_401`, `test_post_texte_vide_400`, `test_post_texte_plus_de_1000_caracteres_400`, `test_post_texte_valide_202_avec_id`, `test_get_id_forge_404` (`../etc`, `/abs`, 200 caractères), `test_get_inconnu_404`. Serveur réel sur port libre, faux `FileGenerations`.
- [ ] **Step 2:** Lancer sur le serveur ; attendu : échec (module absent).
- [ ] **Step 3:** Implémenter `creer_serveur` : comparaison du jeton en temps constant (`hmac.compare_digest`), corps JSON limité à 8 Ko, id accepté seulement s'il correspond à `^[0-9a-f]{16}$`.
- [ ] **Step 4:** Écrire `.factory/service.json` (valeurs de la contrainte globale, `port_interne` 8080, `variables` : `NB_PROCESSEURS`) et `serveur/app.py`. Relancer : tout passe.
- [ ] **Step 5:** Commit.

### Task 2: La file de générations

**Files:** Create `serveur/file.py`, `tests/test_file.py`.

**Interfaces:**
- Produces: `class FileGenerations(dossier: Path, chaine: Callable[[str, Path], Path], max_attente: int = 5, garder: int = 20)` avec `soumettre(texte: str) -> str` (id de 16 hex ; lève `FilePleine` au-delà de `max_attente`), `etat(id: str) -> dict | None` (`{"id","statut","etapes":{nom:secondes},"erreur"}` ; `statut` ∈ `en_attente|en_cours|termine|echec`), `chemin(id: str, nom: str) -> Path | None` (`modele.glb` ou `image.png` existants). `chaine(texte, dossier_de_travail)` écrit `image.png` et `modele.glb` dans le dossier et rend le chemin du GLB.

- [ ] **Step 1:** Tests : `test_un_seul_travail_a_la_fois` (deux soumissions, la seconde ne démarre qu'après la fin de la première), `test_file_pleine_leve_FilePleine`, `test_echec_de_la_chaine_donne_echec_avec_cause`, `test_etat_persiste_sous_data` (nouvelle instance relit l'état), `test_travail_en_cours_au_redemarrage_passe_a_echec_interrompu`, `test_garde_les_20_plus_recentes`, `test_disque_plein_donne_echec_et_la_file_continue` (la chaîne lève `OSError(28)`).
- [ ] **Step 2:** Lancer ; attendu : échec.
- [ ] **Step 3:** Implémenter avec un fil de travail unique ; état dans `<dossier>/<id>/etat.json` écrit atomiquement (fichier temporaire puis `os.replace`).
- [ ] **Step 4:** Relancer ; tout passe. **Step 5:** Commit.

### Task 3: Routes complètes avec une chaîne factice

**Files:** Modify `serveur/http.py`, `serveur/app.py` ; Create `serveur/moteurs.py`, `tests/test_chaine.py`.

**Interfaces:**
- Produces: `class MoteurImage(Protocol): def generer(self, texte: str, dossier: Path) -> Path` ; `class MoteurMaillage(Protocol): def generer(self, image: Path, dossier: Path, faces: int) -> Path` ; `def assembler(image: MoteurImage, maillage: MoteurMaillage, faces: int = 50_000) -> Callable[[str, Path], Path]` (mesure et enregistre la durée de chaque étape dans `etapes.json`).

- [ ] **Step 1:** Tests de bout en bout avec de faux moteurs (écrivent un PNG et un GLB minimaux) : `test_post_puis_get_jusqu_a_termine`, `test_get_modele_glb_rend_les_octets_et_content_type_model_gltf_binary`, `test_get_image_png`, `test_durees_par_etape_presentes`, `test_get_modele_avant_la_fin_404`, `test_429_quand_la_file_est_pleine`.
- [ ] **Step 2:** Lancer ; attendu : échec. **Step 3:** Ajouter les routes `GET /generations/<id>`, `/modele.glb`, `/image.png`, `POST` (429 sur `FilePleine`) ; câbler `app.py` avec des moteurs lus à la demande. **Step 4:** Relancer ; tout passe. **Step 5:** Commit.

### Task 4: Moteur texte → image (réel, CPU)

**Files:** Create `serveur/moteur_image.py`, `tests/test_moteurs_reels.py` (marqués « lourds », lancés au serveur seulement).

**Interfaces:**
- Consumes: protocole `MoteurImage` (tâche 3).
- Produces: `class MoteurImageFlux(cache: Path, threads: int)` ; poids chargés au premier appel de `generer`, jamais à la construction.

- [ ] **Step 1:** Test : `test_construction_ne_charge_aucun_modele` (aucun fichier de poids lu, durée < 1 s) ; test lourd `test_generer_ecrit_un_png_512` (texte « a simple wooden office desk, white background »).
- [ ] **Step 2:** Choisir la bibliothèque d'inférence CPU de FLUX schnell et la quantification (au constructeur : mesurer mémoire et durée sur le serveur, noter le choix dans le dépôt, `docs/choix-moteur-image.md`) ; vérifier la licence des poids retenus au téléchargement. Implémenter : fond blanc uni demandé dans le texte, 512×512, peu d'étapes (schnell : 4), tous les caches sous `cache`.
- [ ] **Step 3:** Lancer au serveur, y compris le test lourd ; relever mémoire maximale et durée. **Step 4:** Commit.

### Task 5: Moteur image → maillage (réel, CPU)

**Files:** Create `serveur/moteur_maillage.py` ; Modify `tests/test_moteurs_reels.py`.

**Interfaces:**
- Consumes: protocole `MoteurMaillage`.
- Produces: `class MoteurMaillageTripoSR(cache: Path, threads: int)` ; `generer(image, dossier, faces)` retire le fond, reconstruit, **décime à `faces` faces** (± 10 %), exporte `modele.glb` avec couleurs par sommets.

- [ ] **Step 1:** Tests lourds : `test_glb_valide_et_decime` (recharger le GLB avec `trimesh`, faces ≤ 55 000, couleurs de sommets présentes), `test_image_vide_donne_une_erreur_claire` (PNG tout blanc : lève `ValueError("aucun objet détecté")`). Test léger : `test_construction_ne_charge_aucun_modele`.
- [ ] **Step 2:** Implémenter ; résolution du maillage réglée pour tenir dans la mémoire accordée. **Step 3:** Lancer au serveur ; relever mémoire et durée. **Step 4:** Commit.

### Task 6: Image Docker et chaîne réelle câblée

**Files:** Create `Dockerfile` ; Modify `serveur/app.py`, `tests/test_chaine.py`.

- [ ] **Step 1:** Test : `test_app_demarre_et_sante_200_sans_charger_de_modele` (processus réel, mesure : `/sante` en < 5 s, mémoire résidente < 300 Mo).
- [ ] **Step 2:** Dockerfile : base Python 3.12 slim, dépendances **épinglées**, utilisateur sans privilège, `HF_HOME`, `TORCH_HOME`, `XDG_CACHE_HOME` sous `/data/cache`, `OMP_NUM_THREADS` lu de `NB_PROCESSEURS`. Câbler les vrais moteurs par défaut ; les faux seulement quand `MOTEURS_FACTICES=1` (tests).
- [ ] **Step 3:** Construire et lancer l'image **au serveur** avec les limites du service (`--read-only`, `/tmp` 256 Mo `noexec`, `--memory`, `--cpus`) : `/sante` 200, `/` sans jeton 401, une génération réelle aboutit. Si un composant exige l'exécution depuis `/tmp`, s'arrêter et le dire au Directeur (ne pas assouplir le cadre). **Step 4:** Commit.

### Task 7: Limites dans MyIAFactory

**Files:** Modify `serveur_ovh/services/service.py` (table `LIMITES_PAR_SERVICE`), `tests/test_serveur_service_hote.py`.

- [ ] **Step 1:** Test dans le style de celui ajouté par le commit b44c3a4 : `limites("generation-3d")` rend `{"memoire_mo": 28672, "cpus": "6", "processus": 1024, "fichiers": None}`, et un autre service garde les limites par défaut.
- [ ] **Step 2:** Lancer (`py -3.12 outils/tests_paralleles.py --serveur --touches`) ; attendu : échec. **Step 3:** Ajouter l'entrée `"generation-3d"` ; relancer ; passe. **Step 4:** Commit sur une branche, PR, fusion selon l'autorisation permanente de ce dépôt. Les valeurs (28 Go, 6 processeurs) sont un point de départ à ajuster à la tâche 8.

### Task 8: Recette réelle (avec le Directeur)

Pas de code. Chaque sous-étape marquée « accord » demande l'accord explicite du Directeur sur le moment.

- [ ] **Step 1 (accord) :** créer le dépôt GitHub **privé**, pousser, enregistrer le projet au bureau avec l'action « Service permanent » sur serveur.
- [ ] **Step 2 (accord) :** premier déploiement réel (`py -3.12 lancer.py service deployer --dossier <projet>`) ; le Directeur copie le jeton depuis la zone Services. Vérifier `etat` : `actif`, santé 200.
- [ ] **Step 3 :** relever la latence et la santé de FM_Stats **au repos** (10 mesures), puis **pendant** une génération (10 mesures), et la charge disque. Si un effet est mesurable : baisser `cpus` et `NB_PROCESSEURS` (entrée de la tâche 7) jusqu'à l'annuler, redéployer, recommencer.
- [ ] **Step 4 :** générer trois objets du bureau (une machine à café, un bureau, un tableau Kanban ; textes anglais écrits par le constructeur), relever durée par étape et mémoire maximale, ouvrir chaque GLB et regarder l'image intermédiaire.
- [ ] **Step 5 :** compte rendu au Directeur : qualité, durées, effet sur FM_Stats, comparaison qualitative à Tripo, recommandation (rester sur A ou passer à B). Écrire `docs/recette-generation-3d.md` dans le projet. Toute étape non faite est dite « non faite ».

---

## Auto-relecture

- **Couverture du design :** interface asynchrone (tâches 1-3), moteurs interchangeables (3-5), cadre du conteneur (6), limites (7), recette en quatre points dont FM_Stats (8), dépôt privé (8), reprise après redémarrage et nettoyage (2), poids paresseux (4-6).
- **Cohérence des types :** `FileGenerations.soumettre/etat/chemin`, `assembler`, `MoteurImage.generer(texte, dossier)`, `MoteurMaillage.generer(image, dossier, faces)` identiques dans les tâches 1 à 6.
- **Hors plan, volontairement :** intégration au bureau et passage à un GPU loué (non-buts du design).
