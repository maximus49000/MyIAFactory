# L'émission du trajet : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** une émission de radio personnelle préparée chaque nuit (Opus écrit, le serveur donne les voix, Spotify joue la musique) qui dure le trajet, avec notes et retours qui adaptent les émissions suivantes.

**Architecture :** un service permanent sur le serveur OVH (`emission-trajet`, même cadre que `generation-musique`) prépare à minuit, pour le lendemain, une réserve de segments audio courts et indépendants ; un APK Flutter (nouveau projet) les télécharge dès 6 h, compose au départ une suite qui remplit le trajet (durée inconnue, 4 h au plus), joue la musique par Spotify (compte Premium) et envoie notes et retours au service.

**Tech Stack :** Python 3.12 (service, conteneur lecture seule), API Anthropic (Opus 5.5, API par lots, cache), synthèse vocale sur processeur (modèle à choisir à la tâche 1), Flutter/Dart (APK), SDK App Remote de Spotify, plateforme `lancer.py service`.

**Spec :** `docs/superpowers/specs/2026-12-03-emission-du-trajet-design.md` (approuvée par le Directeur le 2026-12-03). Le plan en découle ; en cas de conflit, la spec l'emporte.

## Global Constraints

- Une émission dure le trajet, **inconnu, 4 h au plus** ; réserve préparée = 4 h par émission, 2 émissions par jour au plus ; prête à **6 h** ; préparation à **minuit** ; tolérance visée : quelques minutes.
- Titres des émissions choisis **2 jours à l'avance** ; textes écrits la veille de la diffusion ; l'au revoir annonce les sujets du lendemain.
- Budget : **moins de 100 € par mois** ; appels par lots avec cache ; **plafond mensuel paramétrable, 90 $ par défaut** (arrêt de la préparation + alerte au bureau de direction) ; chaque appel relève `usage` ; **vue de la consommation par jour, semaine et mois** (service et APK).
- Opus 5.5 : identifiant `claude-opus-5-5`, réflexion adaptative, effort réglé explicitement (`medium` par défaut sur ce modèle), pas de `tool_choice` forcé, pas de préremplissage, `fallbacks` côté serveur activés (annoncé au Directeur).
- Voix : prédéfinies du modèle choisi ; **jamais** la voix d'un tiers identifiable sans accord écrit dans le dépôt.
- Chroniques : formulations prudentes, aucun chiffre ni date précise qu'Opus ne peut étayer.
- Aucun identifiant réel (clé Anthropic, jeton Spotify, IP) dans un dépôt ; secrets du service par la plateforme ; jeton `Bearer` partout sauf `/sante`.
- Service : conteneur lecture seule, `/data` en volume, limites dans `LIMITES_PAR_SERVICE` (serveur_ovh/services/service.py), port libre dans 18000-18999 (18003 proposé), **voix en priorité basse** ; critère : latence de `/sante` de FM_Stats (:18000) inchangée pendant la préparation.
- Tests au serveur : `py -3.12 lancer.py tests --dossier <d> -- <commande>` ou `outils/tests_paralleles.py --serveur`, jamais au poste ; repli au poste seulement si le serveur est injoignable, et le dire.
- « Terminé » seulement après la recette de la tâche 13 avec de vraies données ; sinon écrire « non fait ».
- Dépôts à créer : `Emission_Trajet` (service) et `Emission_Trajet_App` (APK), privés, sous `C:\Users\maxim\Downloads\` ; **accord du Directeur** avant création des dépôts, ajout des limites et premier déploiement.

- **Tout est paramétrable depuis l'APK (exigence du Directeur, 2026-12-04)** : chaque réglage, la charte, les profils de trajet, les rubriques (portée, fréquence, obligation), le plafond de coût, la part de découvertes, etc. s'expose par l'API et a son écran dans l'APK. Les valeurs de Maxime sont une **surcharge** (« profil ») séparée des **défauts génériques** de l'application ; `POST /profil/reinitialiser` les supprime pour revenir aux défauts (sortie de l'application sur un secteur plus large). Aucune valeur personnelle dans le code ni dans les défauts ; stockage par identifiant d'utilisateur (un seul aujourd'hui).

## Review Focus

1. Trajet plus court que la réserve minimale (par exemple 5 min) ou plus long que la réserve (> 4 h) : suite cohérente, l'au revoir ne se coupe jamais.
2. Trajet qui change en route (embouteillage) : la suite se recompose sans répéter un segment déjà joué.
3. Réseau coupé pendant le trajet : les voix déjà téléchargées continuent ; un morceau Spotify manquant est remplacé par une transition parlée.
4. Préparation de minuit en échec ou plafond de coût atteint à mi-nuit : l'APK dispose de contenu de secours (chroniques bien notées déjà jouées) et le Directeur est alerté.
5. Morceau proposé par Opus introuvable ou indisponible sur Spotify : remplacé, la transition parlée qui l'annonçait n'est pas lue.

---

### Task 1 : Essai de voix chronométré (jalon bloquant)

**Files :**
- Create : `Emission_Trajet/essais/voix/` (scripts d'essai, jamais déployés), `docs/essai-voix.md` (résultats).

**Interfaces :**
- Produces : le modèle de voix retenu (nom, licence, révision figée, débit mesuré en secondes de calcul par seconde d'audio) et la décision « faisable / à revoir ».

- [ ] Étape 1 : lister 3 modèles de voix français pour processeur seul, **licence à vérifier à la source** (pas de clonage, deux voix distinctes exigées) ; écarter ceux dont la licence interdit l'usage prévu.
- [ ] Étape 2 : fabriquer sur le serveur (conteneur jetable, mêmes limites que le futur service, priorité basse) 10 minutes de texte français avec chaque modèle ; relever le facteur temps réel et la mémoire de pointe.
- [ ] Étape 3 : mesurer la latence de `/sante` de FM_Stats avant et pendant ; le Directeur écoute un extrait de chaque voix (jugement d'écoute : à ne pas faire à sa place).
- [ ] Étape 4 : **critère de passage** : la fabrication de 3 h d'audio parlé (cas de base) tient dans la fenêtre de minuit à 6 h avec la voix à moins de 70 % du temps disponible ; sinon, rapporter au Directeur (réduire la part parlée, la réserve, ou changer de modèle) avant toute suite.

### Task 2 : Essai de lecture Spotify dans l'APK (jalon bloquant)

**Files :**
- Create : `Emission_Trajet_App/` (squelette Flutter jetable), `docs/essai-spotify.md`.

**Interfaces :**
- Produces : la voie de lecture retenue (SDK App Remote ou autre), ou la conclusion « impossible », avec ce qui marche : lancer un morceau par URI, le mettre en pause, baisser/couper le son, jouer un fichier audio local entre deux morceaux, reprendre.

- [ ] Étape 1 : lire la documentation officielle du SDK App Remote (conditions : application Spotify installée, compte Premium, enregistrement de l'application dans le tableau de bord Spotify en mode développement avec le compte du Directeur).
- [ ] Étape 2 : essai réel sur le téléphone du Directeur : lancer un morceau, pause, lecture d'un MP3 local, reprise du morceau ; relever la coupure entre les deux.
- [ ] Étape 3 : vérifier la recherche d'un morceau par titre et artiste (API Web, jeton d'application) et la lecture des artistes les plus écoutés (jeton du Directeur) ; noter les portées (`scopes`) demandées.
- [ ] Étape 4 : conclure par écrit ; si la lecture mixte voix/musique est impossible, proposer au Directeur une variante (voix sur flux séparé, titres joués par lien profond, etc.) avant la tâche 12.

### Task 3 : Service `emission-trajet`, squelette déployé

**Files :**
- Create : `Emission_Trajet/.factory/service.json`, `.factory/reglages.json`, `Dockerfile`, `serveur/app.py`, `serveur/http.py`, `serveur/file.py`, `tests/test_http.py`.
- Modify : `serveur_ovh/services/service.py` (limites), `docs/serveur-services.md` (ligne), test des limites.

**Interfaces :**
- Produces : `GET /sante` public ; tout le reste sous jeton `Bearer` ; `valider(corps) -> dict` pour les requêtes JSON ; mêmes conventions que `Generation_Musique/serveur/http.py`.

- [ ] Étape 1 : test d'abord : `/sante` répond 200 sans jeton ; les autres routes répondent 401 sans jeton (`tests/test_http.py::test_sante_publique_le_reste_sous_jeton`).
- [ ] Étape 2 : copier le cadre de `Generation_Musique` (service.json, Dockerfile Python 3.12 épinglé, `python -I -B -u -m serveur.app`) sans y mettre de moteur.
- [ ] Étape 3 : **demander l'accord du Directeur**, puis créer le dépôt privé, ajouter `"emission-trajet": {"memoire_mo": ..., "cpus": ..., "processus": 1024, "fichiers": None}` dans `LIMITES_PAR_SERVICE` (valeurs issues de la tâche 1) et déployer par `py -3.12 lancer.py service deployer --dossier <Emission_Trajet>`.
- [ ] Étape 4 : vérifier `/sante`, le refus 401, et la latence de FM_Stats ; consigner dans la mémoire du projet.

### Task 4 : Réglages et profil de goûts

**Files :**
- Create : `serveur/reglages.py`, `tests/test_reglages.py`.

**Interfaces :**
- Produces : `PUT /reglages` / `GET /reglages` (corps : `{"themes":[str], "plafond_mensuel_usd": number, "emissions":[{"id":str, "periode":{"debut":"HH:MM","fin":"HH:MM"}, "ton":str, "chroniqueurs":1|2}]}` avec 1 ou 2 émissions ; `plafond_mensuel_usd` facultatif, 90 par défaut) ; `charger_reglages() -> Reglages`.

- [ ] Étape 1 : tests : refuse 0 ou 3 émissions, chroniqueurs hors {1,2}, thèmes vides, période invalide, plafond négatif ou nul (`test_reglages_refuse_...`) ; accepte 1 et 2 émissions ; le plafond par défaut est 90.
- [ ] Étape 2 : implémenter `valider_reglages(corps) -> Reglages` et le stockage atomique sous `/data/reglages.json`.
- [ ] Étape 3 : tests puis commit.

### Task 5 : Moteur d'écriture Opus, par lots, avec plafond mensuel

**Files :**
- Create : `serveur/ecriture.py`, `serveur/cout.py`, `tests/test_ecriture.py`, `tests/test_cout.py`.

**Interfaces :**
- Consumes : `Reglages` (tâche 4), `ProfilGouts` (tâche 10, valeur vide au départ).
- Produces : `planifier(reglages, profil, jour) -> PlanEmission` (titres et sujets choisis 2 jours à l'avance) ; `ecrire_segments(plan, profil) -> list[SegmentTexte]` où `SegmentTexte(id, type: "bonjour"|"chronique"|"transition"|"anecdote"|"reserve"|"aurevoir", texte, locuteur: int, duree_estimee_s, piste_suivante: PisteRef|None)` ; `Cout.enregistrer(usage)` (chaque appel est inscrit avec sa date, son usage et son coût sous `/data/cout.jsonl`), `Cout.consommation() -> {"jour": float, "semaine": float, "mois": float, "par_jour": [{"date","usd"}]}`, `PlafondAtteint` levée quand le cumul du mois dépasse `plafond_mensuel_usd` des réglages (90 par défaut, relu à chaque appel).

- [ ] Étape 1 : tests avec un faux client Anthropic : le plafond mensuel (celui des réglages, pas une constante) déclenche `PlafondAtteint` et aucun appel suivant n'est fait ; changer le plafond dans les réglages le prend en compte à l'appel suivant ; `consommation()` additionne correctement le jour, la semaine (lundi à dimanche) et le mois, et change de mois à minuit de Paris (`test_consommation_jour_semaine_mois`) ; `usage` (entrée, sortie, lecture de cache) est cumulé en dollars aux tarifs 4 / 20 / 0,20 par million, divisés par 2 en lots ; un texte qui contient un chiffre précis non étayé est refusé par le filtre de formulation prudente (`test_filtre_faits_precis`).
- [ ] Étape 2 : implémenter l'appel Opus en lots, consigne système stable en tête (cache), thèmes/ton/profil en fin ; deux chroniqueurs : dialogue avec étiquettes de locuteur ; effort explicite ; `fallbacks` activés ; vérification de `stop_reason` avant lecture du contenu.
- [ ] Étape 3 : `planifier` écrit les titres à J+2 ; `ecrire_segments` n'écrit que les textes du lendemain ; l'au revoir lit les titres de J+1 déjà planifiés.
- [ ] Étape 4 : tests puis commit.

### Task 6 : Choix des morceaux et résolution Spotify côté serveur

**Files :**
- Create : `serveur/musique.py`, `serveur/spotify.py`, `tests/test_musique.py`.

**Interfaces :**
- Consumes : `PlanEmission`, goûts Spotify (artistes les plus écoutés, lus avec le jeton du Directeur, déposé comme secret).
- Produces : `proposer_pistes(plan, goûts) -> list[PisteProposee(titre, artiste, anecdote)]` ; `resoudre(piste) -> PisteRef(uri, titre, artiste, duree_s) | None` (recherche Spotify, `None` si introuvable) ; `remplacer_introuvables(pistes) -> list[PisteRef]` (redemande à Opus, 2 essais au plus).

- [ ] Étape 1 : tests avec un faux Spotify : une piste introuvable est remplacée et sa transition d'annonce n'est pas conservée (`test_piste_introuvable_remplacee`) ; après 2 échecs, la piste est retirée et la suite reste cohérente.
- [ ] Étape 2 : implémenter `spotify.py` (recherche, lecture des artistes, rafraîchissement du jeton ; secrets lus depuis l'environnement, jamais journalisés).
- [ ] Étape 3 : l'anecdote sur le morceau est un segment de type `anecdote` rattaché à la piste ; vérification de prudence factuelle comme en tâche 5.
- [ ] Étape 4 : tests puis commit.

### Task 7 : Fabrication des voix

**Files :**
- Create : `serveur/voix.py`, `Dockerfile` (ajout du modèle retenu en tâche 1, révision et sha256 figés), `tests/test_voix.py`.

**Interfaces :**
- Consumes : `SegmentTexte`.
- Produces : `fabriquer(segment) -> SegmentAudio(id, chemin_mp3, duree_s)` ; pour deux chroniqueurs, un dialogue donne un seul fichier assemblé (voix 1 et voix 2 alternées avec silences courts).

- [ ] Étape 1 : tests avec une voix factice : la durée mesurée du fichier produit est celle qui est écrite dans `SegmentAudio` (pas l'estimation) ; le dialogue à deux garde l'ordre des répliques.
- [ ] Étape 2 : implémenter le moteur derrière une petite interface (`MoteurVoix.fabriquer(texte, voix) -> bytes`), exécutable lancé dans un processus fils en priorité basse (`nice`/`ionice`), groupe tué au délai, comme `generation-musique`.
- [ ] Étape 3 : poids téléchargés à la première fabrication, vérifiés par sha256, jamais avant `/sante`.
- [ ] Étape 4 : tests, déploiement, essai réel d'un segment au serveur avec relevé de latence de FM_Stats ; commit.

### Task 8 : Préparation de minuit et contenu de secours

**Files :**
- Create : `serveur/preparation.py`, `serveur/planificateur.py`, `tests/test_preparation.py`.

**Interfaces :**
- Consumes : tâches 4 à 7 et `Cout`.
- Produces : `preparer(jour) -> ManifesteEmission` par émission ; `planificateur` qui déclenche à 00:00 (fuseau de Paris) ; alerte au bureau de direction par la voie existante de la plateforme (à repérer à la tâche) ; `secours() -> list[SegmentAudio]` (chroniques bien notées déjà jouées).

- [ ] Étape 1 : tests : échec d'un appel = 2 reprises puis secours + alerte (`test_echec_nuit_secours_et_alerte`) ; plafond atteint = arrêt immédiat + alerte, les segments déjà fabriqués restent utilisables ; réserve couvre 4 h (somme des durées audio + durées des pistes ≥ 14 400 s) sinon complète avec des réserves courtes.
- [ ] Étape 2 : implémenter l'orchestration (plan → textes → pistes → voix), idempotente : relancer ne refait pas un segment déjà fabriqué.
- [ ] Étape 3 : tests, commit.

### Task 9 : API des émissions

**Files :**
- Modify : `serveur/app.py`, `serveur/http.py`.
- Create : `tests/test_api_emissions.py`.

**Interfaces :**
- Produces : `GET /emissions/<date>` → (amendé le 2026-12-04 : `{"date","emissions":[manifeste…],"prete"}`, une entrée par émission du jour, `prete` = toutes prêtes ; chaque manifeste a la forme suivante) manifeste JSON `{"emission_id","periode","ton","chroniqueurs","segments":[{"id","type","duree_s","audio":"/segments/<id>.mp3","piste":{"uri","titre","artiste","duree_s"}|null}],"teaser_demain":[str],"prete":bool}` ; `GET /segments/<id>.mp3` (octets, `audio/mpeg`) ; `POST /segments/<id>/lecture` (marque joué) ; `GET /consommation` → `{"jour","semaine","mois","plafond_mensuel_usd","par_jour":[...]}` (coût en dollars de l'API d'Anthropic, lu dans `Cout.consommation()`).

- [ ] Étape 1 : tests : manifeste absent avant la préparation (`prete: false`), complet après ; accès 401 sans jeton ; segment inconnu = 404.
- [ ] Étape 2 : implémenter, commit.

### Task 10 : Chroniques conservées, notes et retours

**Files :**
- Create : `serveur/memoire.py`, `serveur/gouts.py`, `tests/test_memoire.py`, `tests/test_gouts.py`.

**Interfaces :**
- Produces : `POST /chroniques/<id>/note` (`{"note": 1..5, "remarque": str|None}`) ; `GET /chroniques` (liste, rejouables) ; `calculer_profil(retours) -> ProfilGouts` (thèmes aimés, ton, longueur, sujets à éviter) injecté dans `planifier` et `ecrire_segments` de la tâche 5.

- [ ] Étape 1 : tests : une note basse sur un thème fait baisser sa place dans le profil ; une remarque « trop long » raccourcit la longueur cible ; le profil change visiblement la consigne envoyée à Opus (`test_profil_injecte_dans_la_consigne`).
- [ ] Étape 2 : implémenter le stockage sous `/data/chroniques/` et le recalcul du profil à chaque préparation de minuit.
- [ ] Étape 3 : tests, commit.
- **Ajout du 2026-12-04 (archive des rubriques, demande du Directeur)** : le service conserve chaque segment parlé (rubrique, chronique, anecdote) avec son audio, son **titre** et un **résumé d'une ligne** (écrits par Opus à l'écriture, filtre de prudence compris), sa date, son profil, sa rubrique, sa durée, sa note ; `GET /archive?rubrique=<id>&profil=&note_min=&du=&au=&q=&page=` (liste paginée, **groupable et triable par type de rubrique**), `GET /archive/rubriques` (types de rubrique avec compteurs et note moyenne), les segments restent rejouables par `GET /segments/<id>.mp3` ; rétention réglable (défaut : tout garder 90 jours, les segments notés 4 ou plus gardés sans limite, purge quotidienne sans toucher aux segments de l'émission du jour ni au contenu de secours) ; l'audio de l'archive ne contient jamais de contenu Spotify (métadonnées de pistes seulement). Tests : tri/groupage par rubrique, pagination, rétention (un segment noté ≥ 4 n'est jamais purgé), note qui met à jour le profil de goûts.

### Task 11 : APK, réglages et lien Spotify

**Files :**
- Create : `Emission_Trajet_App/lib/reglages/`, `test/reglages_test.dart`.

**Interfaces :**
- Consumes : `PUT /reglages` (tâche 4), voie Spotify retenue (tâche 2).
- Produces : écran de réglages (thèmes, 1 ou 2 émissions, période et ton de chacune, 1 ou 2 chroniqueurs, **plafond mensuel**), écran **Consommation** (jour, semaine, mois, courbe par jour, part du plafond atteinte, alerte visuelle au-delà de 80 %), lien du compte Spotify.

- [ ] Étape 1 : tests de logique : une période qui chevauche l'autre émission est refusée ; au plus 2 émissions ; le plafond saisi est envoyé tel quel et un plafond non positif est refusé ; la part du plafond atteinte est calculée sur le mois (`test_part_du_plafond`).
- [ ] Étape 2 : implémenter l'écran et l'envoi au service ; jeton du service stocké dans le stockage sécurisé du téléphone.
- [ ] Étape 3 : tests (au serveur, dossier envoyé et lancé dans un conteneur jetable), commit.

### Task 12 : APK, départ, assemblage et lecture

**Files :**
- Create : `Emission_Trajet_App/lib/trajet/composer.dart`, `lib/trajet/lecteur.dart`, `test/composer_test.dart`.

**Interfaces :**
- Consumes : manifeste (tâche 9), durée du GPS (service d'itinéraire à choisir ; entrée : temps saisi ou destination).
- Produces : `List<Segment> composer(Manifeste m, Duration cible, Set<String> dejaJoues)` (fonction pure : bonjour, puis chroniques et morceaux, réserve pour ajuster ; l'au revoir est réservé et joué à l'arrivée réelle) ; `recomposer(...)` quand la durée estimée change.

- [ ] Étape 1 : tests de `composer` : cible 5 min, 20 min, 90 min, 4 h, 6 h (plus que la réserve : rejoue des chroniques non écoutées des jours précédents) ; écart final ≤ tolérance (quelques minutes) ; jamais un segment déjà joué (`test_recomposer_sans_repetition`) ; trajet plus court que bonjour + au revoir : seulement bonjour et au revoir.
- [ ] Étape 2 : implémenter `composer`/`recomposer`, puis le lecteur : téléchargement des audios en Wi-Fi dès 6 h, lecture des chroniques ; **musique = lien profond qui ouvre le morceau dans Spotify (jamais de mélange, décision du 2026-12-04 : la chronique est jouée, puis le morceau s'ouvre dans Spotify ; reprise de l'APK à éprouver, durée du morceau par métadonnées)** ; réseau coupé : transition parlée à la place d'un morceau manquant (`test_morceau_manquant_remplace`).
- [ ] Étape 3 : écran de départ (temps ou destination), note et remarque à la fin d'une chronique, envoi au service ; **écran « Archive »** (demande du Directeur, 2026-12-04) : consulter les rubriques anciennes **triées par type de rubrique** (sections ou onglets par rubrique : éphéméride, jeux vidéo…), rejouer, noter, filtrer par date, profil ou note ; lecture hors ligne des segments téléchargés.
- [ ] Étape 4 : tests, commit.

### Task 13 : Recette de bout en bout (avec les vraies données)

- [ ] Étape 1 : réglages réels du Directeur ; une nuit réelle de préparation ; relever coût (`usage`), durée de fabrication, latence de FM_Stats.
- [ ] Étape 2 : un trajet réel : fin de l'émission à l'heure (écart relevé) ; morceaux Spotify lus ; titres dits.
- [ ] Étape 3 : donner une note ; vérifier qu'une émission suivante est visiblement adaptée.
- [ ] Étape 4 : compte rendu au Directeur : ce qui est fait, mesuré, **non fait** (jugements d'écoute à lui) ; mettre à jour la mémoire du projet.

## Ajouts du 2026-12-04 (retours après la première écoute)

- Tâche V-1 : écoute comparative des voix (catalogue Pocket TTS, filtrage des aigus, test du clonage de `julien`).
- Tâche V-2 : équipes par émission (prénoms, voix, caractère) dans la charte + API catalogue/échantillons + écran APK.
- Tâche V-3 : dialogues plus naturels (répliques courtes, interruptions) dans la consigne d'écriture.
- Tâche V-4 : habillage sonore synthétisé (jingles, virgules, lit sous la voix, fondus), réglable par profil.

- Tâche X-1 (demande du Directeur, 2026-12-04) : **extraits musicaux dans les capsules** (voir « Extraits musicaux dans les capsules » de la conception). Service : `serveur/extraits.py` (propositions Opus structurées, résolution Spotify, point de coupe, plafonds), charte `extraits`, manifeste (`extraits` par segment, `extraits_ignores`, `duree_extraits_s` dans `couverture_s`), `docs/api.md`. **Fait (tests faux client/faux Spotify).** Reste : le lecteur `/ecoute` et l'APK appliquent le contrat de lecture (pause de la voix, plein volume, sous la voix, fondu) ; recette de bout en bout avec la vraie voix et les vraies données (justesse de `au_s` et du refrain) : **non faite**.
