# Playlist enfants Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Une playlist pour enfants dans la radio Emission_Trajet : histoires courtes lues (pistes d'albums Spotify sûrs) et
chansons pour enfants, intermèdes enfantins écrits par l'IA, voix transposée vers l'aigu, sources ajoutées par
l'utilisateur, filtre explicite actif ; créée et réglée depuis l'application, rangée par compte.

**Architecture:** Un quatrième type de lot **facultatif** `enfants` (n'existe que si l'utilisateur crée le programme
`enfants`). Un module de sources par compte (`serveur/enfants_sources.py`) résout catalogue commun + sources ajoutées en
pistes filtrées ; un module de composition et de génération (`serveur/lots_enfants.py`) enchaîne une histoire puis deux
chansons par série, avec un intermède par série écrit en UN appel au moteur (charte `serveur/charte_enfants.py`) et lu
par la voix de la playlist transposée par ffmpeg. Routes `/enfants`, écran de réglage dans l'app.

**Tech Stack:** Python 3.12 (service, `unittest`), API Web Spotify (jeton d'application côté service, jeton PKCE de
l'utilisateur côté téléphone), ffmpeg, voix-essai (Qwen3), Flutter/Dart (application).

**Spec:** `docs/superpowers/specs/2026-12-09-playlist-enfants-design.md` (et la liste validée
`docs/superpowers/specs/2026-12-09-playlist-enfants-sources-de-depart.md`).

Dépôts : service `C:\Users\maxim\Downloads\Emission_Trajet` (chemins `serveur/…`, `tests/…`, `outils/…`, `docs/…`),
application `C:\Users\maxim\Downloads\Emission_Trajet_APK` (chemins `lib/…`, `test/…`).

## Global Constraints

- Branche `enfants` créée depuis `comptes` dans les deux dépôts (Ruling : branche à part — why : l'étape 2 des comptes
  avance en parallèle sur `comptes` — cost if wrong : un rebase). Commits :
  `git -c user.name=maximus49000 -c user.email=39053717+maximus49000@users.noreply.github.com commit -m "…"`, message
  terminé par la ligne d'attribution de la session.
- **Tests au serveur seulement**, depuis `C:\Users\maxim\Downloads\MyIAFactory` :
  `py -3.12 lancer.py serveur-tests --dossier "C:\Users\maxim\Downloads\Emission_Trajet" --serveur -- python -m unittest <modules>`
  (ci-dessous `TESTS <modules>`). Flutter : `bash C:/Users/maxim/AppData/Local/Temp/claude/s/890583551166/scratchpad/flutter_serveur.sh "<commandes flutter>"`
  (ci-dessous `FLUTTER "<…>"`). Jamais `unittest`, `pytest` ni `flutter test` au poste ; serveur injoignable : le dire.
- Aucun identifiant réel (clé, jeton, IP, hôte, mot de passe) dans un fichier ; les identifiants d'albums Spotify sont
  publics et permis.
- Politique Spotify : on ne garde que uri, titre, artiste, durée, explicite ; **aucune donnée venue de Spotify dans une
  consigne envoyée à l'IA**.
- Messages en français, sans code brut ; heures de Paris (`serveur.cout.heure_paris`).
- Jamais d'impasse : tout manque a un repli, son motif est journalisé.
- Sans programme `enfants`, rien ne change : `tests.test_lots_genres` et `tests.test_instantane_comptes` restent verts
  **sans toucher** `tests/instantane_genres.json` ni `tests/instantane_comptes.json`.
- Ne pas modifier la conception ni les plans des comptes. Nouvelles routes dans `_routes` ; si la tâche 4 de l'étape 2
  des comptes (`self.ctx`) est déjà fusionnée, lire la racine par `self.ctx.donnees` au lieu de la variable fermée
  `donnees` (le second arrivé s'adapte).
- Valeurs fixées par la spec : histoire 40 à 480 s ; album `suite` ≤ 3 pistes et ≤ 900 s ; chanson 40 à 420 s ; une
  histoire ne revient pas avant 14 jours, une chanson avant 3 jours ; 2 chansons par série ; durée cible 3 600 s ;
  part de musique 0,95 ; adresse « tu » ; voix `qwen3:vivian`, hauteur +3 demi-tons, vitesse 1,0 ; hauteur de -4 à
  +6 ; saison `noel` du 12-01 au 01-06 inclus ; 30 sources ajoutées au plus ; 500 pistes par playlist au plus ; cache
  d'album 30 jours ; intermède de 15 à 70 mots, phrases de 12 mots demandées (refus au-delà de 15).

## Review Focus

- Album du catalogue retiré de Spotify ou non jouable en France : ignoré, signalé dans la vue, le lot se fait avec les
  autres (test `test_album_disparu_ignore_et_signale`, tâche 3).
- Spotify injoignable à la première génération (aucun cache) : lot incomplet avec alerte française, jamais une
  exception vers le planificateur (test `test_spotify_injoignable_sans_cache_lot_incomplet_alerte`, tâche 8).
- Playlist ajoutée entièrement explicite, ou trop longue : 0 piste retenue affichée, ou refus clair
  (`test_playlist_toute_explicite_zero_piste_retenue`, tâche 3 ; `test_playlist_trop_longue_400`, tâche 9).
- Planificateur et commande manuelle sur le même lot enfants en même temps : jamais deux séries au même rang
  (`test_deux_generations_meme_jour_une_seule_serie_par_rang`, tâche 8).
- Voix ou hauteur changée après un lot fait : le lot fait garde son audio, le suivant prend la nouvelle voix
  (`test_changer_de_voix_ne_touche_que_le_lot_suivant`, tâche 8).

---

### Task 1: Spotify — pistes d'album, recherche d'albums, liens et sonde réelle

**Files:**
- Modify: `serveur/spotify.py`
- Create: `outils/sonde_spotify_enfants.py`, `tests/test_spotify_enfants.py`
- Modify: `docs/memoire.md` (constats de la sonde, sans secret)

**Interfaces:**
- Consumes: `ClientSpotify` (`_transport`, `_obtenir_jeton`, `_nettoyer`, `_norm`), faux transport de `tests/test_musique.py`.
- Produces (`serveur/spotify.py`) :
  - `ID_SPOTIFY = re.compile(r"[0-9A-Za-z]{22}")`
  - `@dataclass(frozen=True) class PisteAlbum: uri: str; titre: str; artiste: str; duree_s: float; explicite: bool | None; numero: int`
  - `class AlbumIntrouvable(ErreurSpotify)`
  - `ClientSpotify.pistes_album(album_id: str, marche: str = "FR") -> list[PisteAlbum]` : `GET /v1/albums/{id}/tracks?market=FR&limit=50&offset=k`, suit `next`, 200 pistes au plus ; `is_playable` faux : écartée ; 400/404 : `AlbumIntrouvable` ; autre non-200 : `ErreurSpotify` ; un 401 : nouveau jeton, une fois.
  - `ClientSpotify.infos_album(album_id: str, marche: str = "FR") -> dict` : `{"id", "nom", "artistes": [str], "nb_pistes": int}`.
  - `ClientSpotify.chercher_albums(requete: str, marche: str = "FR") -> list[dict]` : `{"id", "nom", "artistes"}`, `type=album`, `limit=LIMITE_RECHERCHE`, requête passée par `_nettoyer`.
  - `lien_spotify(texte: str) -> tuple[str, str] | None` : `("album" | "playlist", id)` pour `https://open.spotify.com/[intl-xx/]album|playlist/<id>[?…]` et `spotify:album|playlist:<id>` ; sinon `None`.

- [ ] **Step 1: Write the failing tests** (`tests/test_spotify_enfants.py`, faux transport qui sert `/v1/albums/…`)

```python
def test_pistes_album_pagine_et_garde_explicite(self):      # 2 pages (50 + 3) -> 53 PisteAlbum, explicite repris tel quel
    self.assertEqual(len(pistes), 53); self.assertIs(pistes[0].explicite, False); self.assertIsNone(pistes[1].explicite)
def test_piste_non_jouable_ecartee(self): ...               # is_playable False -> absente
def test_album_introuvable_404(self):
    with self.assertRaises(AlbumIntrouvable): client.pistes_album("2R6tq1D6rMqnShHIn7YxJB")
def test_aucun_secret_dans_les_erreurs(self): ...           # 500 -> ErreurSpotify dont le message ne contient ni secret ni jeton
def test_chercher_albums_nettoie_la_requete(self): ...      # 'artist:"x"' n'arrive jamais dans q
def test_lien_spotify(self):
    self.assertEqual(lien_spotify("https://open.spotify.com/intl-fr/playlist/37i9dQZF1DXcBWIGoYBM5M?si=ab"),
                     ("playlist", "37i9dQZF1DXcBWIGoYBM5M"))
    self.assertEqual(lien_spotify("spotify:album:2R6tq1D6rMqnShHIn7YxJB"), ("album", "2R6tq1D6rMqnShHIn7YxJB"))
    for faux in ("https://open.spotify.com/track/2R6tq1D6rMqnShHIn7YxJB", "https://exemple.invalid/album/2R6tq1D6rMqnShHIn7YxJB", "abc"):
        self.assertIsNone(lien_spotify(faux))
```

- [ ] **Step 2: Run** `TESTS tests.test_spotify_enfants` — Expected: FAIL (`ImportError: PisteAlbum`).
- [ ] **Step 3: Implement** the interfaces above in `serveur/spotify.py` (même boucle 401 que `_chercher`, mêmes journaux sans corps de réponse).
- [ ] **Step 4: Run** `TESTS tests.test_spotify_enfants tests.test_musique` — Expected: PASS.
- [ ] **Step 5: Sonde réelle.** `outils/sonde_spotify_enfants.py` (`python -m outils.sonde_spotify_enfants [--playlist <id d'une playlist publique d'un tiers>]`) imprime, pour `2R6tq1D6rMqnShHIn7YxJB`, `7dxrjUTMoKP5KRj0HcNecE`, `05ADedWZv5kgGD59W748SS` : statut de `infos_album` et `pistes_album`, nombre de pistes, présence du champ `explicit`, durées min/max ; résultat de `chercher_albums("Petit Ours Brun")` ; statut HTTP brut de `GET /v1/playlists/<id>/items` avec le jeton d'application. La lancer **sur le serveur, dans le conteneur du service** (variables `SPOTIFY_*` de son environnement). Écrire les constats dans `docs/memoire.md` (« Playlist enfants : sonde Spotify du <date> »). **Si `albums/{id}/tracks` est refusé : arrêter le plan et rendre ce blocage** (la conception en dépend). Le statut de la playlist dit seulement si le téléphone est obligatoire (attendu : oui).
- [ ] **Step 6: Commit** `git add serveur/spotify.py outils/sonde_spotify_enfants.py tests/test_spotify_enfants.py docs/memoire.md` ; message « Enfants, tâche 1 : pistes d'album, recherche d'albums, liens, sonde Spotify ».

### Task 2: Catalogue commun des sources sûres et recherche « seulement les sûrs »

**Files:**
- Create: `serveur/enfants_catalogue.json`, `serveur/enfants_catalogue.py`, `outils/catalogue_enfants.py`, `tests/test_enfants_catalogue.py`

**Interfaces:**
- Consumes: `PisteAlbum`, `ClientSpotify.infos_album / pistes_album / chercher_albums`, `ID_SPOTIFY`, `spotify._norm`.
- Produces (`serveur/enfants_catalogue.py`) :
  - `CHEMIN_CATALOGUE = Path(__file__).with_name("enfants_catalogue.json")` ; JSON `{"version": 1, "artistes_surs": [str], "albums": [{"id", "genre": "histoires"|"chansons", "serie": str, "statut": "sur"|"propose", "saison": null|"noel", "suite": bool, "nom": str, "artistes": [str], "ajoute_le": "AAAA-MM-JJ", "nouveau": bool}]}`
  - `@dataclass(frozen=True) class AlbumCatalogue` (mêmes champs, `artistes: tuple[str, ...]`)
  - `charger_catalogue(chemin: Path = CHEMIN_CATALOGUE) -> tuple[list[AlbumCatalogue], frozenset[str]]` (albums, artistes sûrs normalisés) ; `ValueError` en français si identifiant répété ou mal formé, genre, statut ou saison inconnus.
  - `en_saison(album: AlbumCatalogue, jour: date) -> bool` (`noel` : du 12-01 au 01-06 inclus ; `None` : toujours).
  - `classer_candidat(infos: dict, pistes: list[PisteAlbum], artistes_surs: frozenset[str]) -> str` : `"sur"` seulement si tous les artistes de l'album (normalisés) sont dans `artistes_surs`, au moins une piste, et **aucune** piste `explicite` vraie ou inconnue ; sinon `"propose"`.

Contenu de départ : les **61** albums de la liste validée, tous `statut: "sur"` : 39 `histoires` (Contes Marlène Jobert ×6,
Grimm, Pierre et le Loup, Petit Ours Brun ×6, P'tit Loup ×3, Mini-Loup, Babar ×2, Tom-Tom et Nana ×2, SamSam ×2, Petite
Taupe, Cornebidouille, Ariol, Monsieur Loup, Mes Premières Belles Histoires ×2, Pomme d'Api, Belles Histoires ×3, J'aime
Lire ×2, Animal Vraiment Non Identifié, Contes qui rassurent, Petites histoires du soir), 18 `chansons` (Anne Sylvestre ×5,
Aldebert ×3, Henri Dès ×5, Dorothée ×3, Pierre Perret, Petit Ours Brun chansons), 4 `histoires` `saison: "noel"`.
`nom`/`artistes` vides : remplis par `verifier`. `artistes_surs` : remplie par `verifier` avec les artistes des albums
validés. Ruling : « sûr » = artiste déjà présent dans la liste validée + zéro piste explicite — why : seule règle
vérifiable par le code qui ne laisse pas entrer un album d'imitation — cost if wrong : des albums sûrs restent
« proposés » (l'utilisateur les coche).

- [ ] **Step 1: Write the failing tests**

```python
def test_catalogue_contient_toute_la_liste_validee(self):
    albums, _ = charger_catalogue()
    self.assertEqual(len(albums), 61)
    self.assertEqual(sum(a.genre == "histoires" and a.saison is None for a in albums), 39)
    self.assertEqual(sum(a.genre == "chansons" for a in albums), 18)
    self.assertEqual(sum(a.saison == "noel" for a in albums), 4)
    self.assertTrue(all(a.statut == "sur" for a in albums))
    self.assertIn("2R6tq1D6rMqnShHIn7YxJB", {a.id for a in albums})
def test_en_saison_noel(self):   # 2026-11-30 False, 2026-12-01 True, 2027-01-06 True, 2027-01-07 False
def test_classer_candidat(self): # artiste hors liste -> propose ; une piste explicite True -> propose ; None -> propose ; sinon sur
def test_catalogue_invalide_refuse(self):   # identifiant répété -> ValueError
```

- [ ] **Step 2: Run** `TESTS tests.test_enfants_catalogue` — Expected: FAIL.
- [ ] **Step 3: Implement** le JSON de départ et `serveur/enfants_catalogue.py`.
- [ ] **Step 4: Implement** `outils/catalogue_enfants.py` : `verifier` (chaque album : `infos_album` + `pistes_album` ; remplit `nom`, `artistes` ; album introuvable ou avec piste explicite : passé `propose` avec une note au rapport ; reconstruit `artistes_surs` à partir des albums restés `sur`) et `chercher` (requêtes : chaque `serie`, chaque artiste sûr, puis « berceuses », « comptines », « contes pour enfants », « yoga enfants » ; album nouveau : `classer_candidat`, ajouté avec `nouveau: true`, `ajoute_le` = jour de Paris). Écriture atomique, albums triés par `genre`, `serie`, `id`. Rapport imprimé : ajoutés `sur`, ajoutés `propose`, déclassés.
- [ ] **Step 5: Run** `TESTS tests.test_enfants_catalogue` — Expected: PASS.
- [ ] **Step 6: Commit** (fichiers de la tâche) ; message « Enfants, tâche 2 : catalogue des sources sûres ». L'exécution réelle de l'outil est faite à la recette (tâche 11).

### Task 3: Sources et réglages par compte

**Files:**
- Create: `serveur/enfants_sources.py`, `tests/test_enfants_sources.py`

**Interfaces:**
- Consumes: `charger_catalogue`, `en_saison`, `AlbumCatalogue`, `PisteAlbum`, `ClientSpotify.pistes_album / infos_album`, `AlbumIntrouvable`, `ErreurSpotify`, `serveur.voix.nom_qwen3` (et la forme `profil:<id>`).
- Produces (`serveur/enfants_sources.py`) :
  - Constantes : `HISTOIRE_MIN_S = 40`, `HISTOIRE_MAX_S = 480`, `SUITE_MAX_S = 900`, `SUITE_MAX_PISTES = 3`, `CHANSON_MIN_S = 40`, `CHANSON_MAX_S = 420`, `CACHE_ALBUM_J = 30`, `AJOUTEES_MAX = 30`, `PISTES_PLAYLIST_MAX = 500`, `REGLAGES_DEFAUT = {"filtre_explicite": True, "voix": "qwen3:vivian", "hauteur": 3.0, "choix": {}}`.
  - `@dataclass(frozen=True) class PisteSource: uri: str; titre: str; artiste: str; duree_s: float; source_id: str; genre: str; suite: tuple[PisteAlbum, ...] = ()` (une histoire en plusieurs pistes : `suite` les porte dans l'ordre, `duree_s` = total).
  - `class SourcesEnfants(donnees: Path, spotify=None, catalogue: tuple | None = None, maintenant=None)` — fichiers sous `<donnees>/lots/enfants/` : `reglages.json`, `sources/<album|playlist>-<id>.json`, `albums/<id>.json` (cache) :
    - `reglages() -> dict` (défauts complétés ; fichier abîmé : isolé en `.corrompu-<horodatage>`, défauts, journal)
    - `modifier(changements: dict) -> dict` — clés permises `filtre_explicite` (bool), `voix` (`qwen3:<nom>` ou `profil:<id>`), `hauteur` (-4 à 6), `choix` ({identifiant de source: bool}, sources connues seulement) ; `ValueError` en français.
    - `ajouter_album(album_id: str, genre: str) -> dict` ; `ajouter_playlist(playlist_id: str, nom: str, genre: str, pistes: list[dict]) -> dict` (piste : `{"uri": "spotify:track:<id>", "titre", "artiste", "duree_s" > 0, "explicite": bool|None}` ; plus de `PISTES_PLAYLIST_MAX` : `ValueError`) ; déjà ajoutée ou plus de `AJOUTEES_MAX` : `ValueError`.
    - `retirer(source_id: str) -> None` (`album-<id>` | `playlist-<id>` ; un album du catalogue ne se retire pas, il se décoche : `ValueError`).
    - `vue(jour: date) -> dict` : `{"reglages": {"filtre_explicite", "voix", "hauteur"}, "sources": [{"id", "type": "catalogue"|"album"|"playlist", "genre", "nom", "artistes", "statut": "sur"|"propose"|"ajoutee", "saison", "en_saison", "cochee", "nouveau", "pistes": int|None, "ecartees": int|None, "lisible": bool}]}` (catalogue d'abord, sûrs puis proposés, puis ajoutées).
    - `pistes_actives(jour: date) -> tuple[list[PisteSource], list[PisteSource], dict]` : (histoires, chansons, bilan `{"ecartees_explicite", "ecartees_duree", "sources_illisibles": [id]}`). Sources cochées (sûr : coché par défaut, proposé : décoché, ajoutée : cochée) et en saison. Album du catalogue : cache rafraîchi après `CACHE_ALBUM_J` jours, cache périmé gardé si Spotify ne répond pas, aucun cache : source illisible. Filtre actif : `explicite` différent de `False` écarté ; inactif : l'explicite n'entre que depuis une source ajoutée. Durées : bornes ci-dessus ; album `suite` : une seule `PisteSource` si ≤ `SUITE_MAX_PISTES` et ≤ `SUITE_MAX_S`, sinon toutes ses pistes écartées (durée). Ne lève jamais (sauf `PlafondAtteint`, `KeyboardInterrupt`).

- [ ] **Step 1: Write the failing tests** (faux client Spotify, deux dossiers temporaires)

```python
def test_reglages_par_defaut(self): self.assertEqual(s.reglages()["voix"], "qwen3:vivian"); self.assertTrue(s.reglages()["filtre_explicite"])
def test_filtre_explicite_ecarte_vrai_et_inconnu(self): ...
def test_filtre_inactif_explicite_seulement_depuis_une_source_ajoutee(self): ...
def test_histoires_hors_40_480_ecartees_et_comptees(self): ...
def test_suite_courte_une_seule_histoire_dans_l_ordre(self): ...   # 3 pistes, 700 s -> 1 PisteSource, suite = 3 pistes
def test_proposes_decoches_par_defaut_et_cochables(self): ...
def test_saison_noel_hors_saison_ignoree(self): ...
def test_album_disparu_ignore_et_signale(self): ...                # AlbumIntrouvable -> sources_illisibles, vue lisible False, autres pistes servies
def test_cache_perime_garde_si_spotify_en_panne(self): ...
def test_playlist_toute_explicite_zero_piste_retenue(self): ...    # vue : pistes 0, ecartees n
def test_deux_comptes_ne_se_voient_pas(self): ...                  # SourcesEnfants(dossier_a) / (dossier_b) indépendants
def test_reglages_abimes_isoles(self): ...
def test_valeurs_refusees_message_francais(self): ...              # hauteur 7, voix "pocket", choix d'une source inconnue
```

- [ ] **Step 2: Run** `TESTS tests.test_enfants_sources` — Expected: FAIL.
- [ ] **Step 3: Implement** `serveur/enfants_sources.py` (écritures atomiques comme `serveur/programmes.py`, `_ecrire_atomique`).
- [ ] **Step 4: Run** `TESTS tests.test_enfants_sources` — Expected: PASS.
- [ ] **Step 5: Commit** ; message « Enfants, tâche 3 : sources et réglages par compte ».

### Task 4: Type de lot `enfants` facultatif (séries, programmes, planification, station) sans régression

**Files:**
- Modify: `serveur/series.py`, `serveur/lots.py` (constantes et deux fonctions), `serveur/programmes.py`, `serveur/programmes_reprise.py`, `serveur/generation_lots.py`, `serveur/planificateur.py`, `serveur/generations.py`, `serveur/station.py`, `serveur/illustrations.py`, `outils/generer_lots.py`
- Create: `tests/test_enfants_type.py`

**Interfaces:**
- Produces :
  - `serveur/series.py` : `TYPES_LOT = ("decouverte", "thematique", "classiques", "enfants")`, `ORIGINES = ("like", "decouverte", "histoire", "chanson")`.
  - `serveur/lots.py` : `TYPES_OPTIONNELS = ("enfants",)` ; `ORDRE_JOUR = ("enfants", "classiques", "decouverte", "thematique")` ; `NOMS_LOT["enfants"] = "Playlist enfants"` ; `type_attendu(type_lot: str, progs: dict) -> bool` (facultatif : programme présent et `actif` vrai ; autres : `(progs.get(t) or {}).get("actif", True)`) ; `types_par_defaut(progs: dict) -> tuple[str, ...]` (ordre `ORDRE_JOUR`, filtrés par `type_attendu`). Ruling : `enfants` en tête de l'ordre — why : lot bon marché et prioritaire, fait avant qu'un seuil d'abonnement n'arrête la nuit — cost if wrong : les lots adultes commencent quelques minutes plus tard.
  - `serveur/programmes.py` : `IDS_OPTIONNELS = ("enfants",)` ; `_playlist(corps, ident)` accepte `origine: "enfants"` seulement pour `ident == "enfants"` (sinon `ProgrammeInvalide("Origine : « enfants » est réservée à la playlist enfants")`) ; `PROGRAMME_ENFANTS_DEFAUT` = `{"id": "enfants", "nom": "Playlist enfants", "type": "playlist", "actif": True, "jours": list(JOURS), "duree_cible_s": 3600, "part_musique": 0.95, "genres_voulus": [], "genres_refuses": [], "horaire": {"disponible": "00:00"}, "origine": "enfants", "lien": False, "thematique": {"mode": "par_jour", "texte": ""}, "adresse": "tu"}` ; `class ProgrammeExistant(ProgrammeInvalide)` ; `RegistreProgrammes.creer_optionnel(ident: str, corps: dict) -> dict` (ident hors `IDS_OPTIONNELS` : `ProgrammeInvalide` ; déjà présent : `ProgrammeExistant` ; validé ; **effectif le jour même** (Paris) ; rend le contenu avec `effectif_a_partir_du`).
  - `serveur/programmes_reprise.py` : `LOTS_OPTIONNELS = (("enfants", "enfants"),)` ; `programmes_des_lots` ajoute leurs paramètres (mêmes clés que les autres lots, sans bornes de thèmes) **seulement s'ils existent** ; `LOTS`, `reprendre_existant` et `appliquer_programmes` inchangés.
  - `serveur/generation_lots.py` : `types_actifs(jour)` = `types_par_defaut(progs)` ; `generer(jour, types=None, …)` : `types` absent = `types_par_defaut(progs)` ; type facultatif demandé explicitement sans programme effectif ce jour : dernière version du registre (`RegistreProgrammes.lire(ident)`) s'il en a une, sinon ignoré (journal « playlist enfants non créée ») ; `GenerateurLots.manquants_du_jour(jour) -> tuple[str, ...]` (types facultatifs attendus ce jour sans aucun lot enregistré ; jamais d'exception).
  - `serveur/planificateur.py` : `_types_attendus` rend `types_par_defaut({})` là où il rendait `ORDRE_JOUR` ; `_tour_lots` : pour aujourd'hui et demain, `manquants_du_jour` → `_generer_jour(t, jour, manquants)` ; `_generer_jour` : l'état `fait` d'un jour ne bloque plus une demande dont **tous** les types sont facultatifs et absents de `faits` (rien d'autre ne change).
  - `serveur/generations.py` : `types, progs = types_par_defaut({}), {}` sans registre.
  - `serveur/station.py` : `series_disponibles` ignore les lots dont le type est dans `TYPES_OPTIONNELS`.
  - `serveur/illustrations.py` : `_NOMS_TYPE["enfants"] = "children's stories and songs"`, `_MOTIFS_TYPE["enfants"] = "A soft picture-book scene for young children: friendly animals, warm colours, a cosy story-time mood."` ; `prompt_lot` n'utilise aucun titre de série pour un lot `enfants`.
  - `outils/generer_lots.py` : `--types` choix `ORDRE_JOUR`, défaut `None` (le générateur décide).

- [ ] **Step 1: Write the failing tests** (`tests/test_enfants_type.py`)

```python
def test_sans_programme_enfants_types_attendus_inchanges(self):
    self.assertEqual(types_par_defaut({}), ("classiques", "decouverte", "thematique"))
def test_programme_enfants_actif_attendu_en_premier(self):
    self.assertEqual(types_par_defaut({"enfants": {"actif": True}})[0], "enfants")
def test_programme_enfants_inactif_non_attendu(self): ...
def test_origine_enfants_reservee(self): ...                 # id "maplaylist" + origine "enfants" -> ProgrammeInvalide
def test_creer_optionnel_effectif_aujourdhui(self): ...      # maintenant 2026-12-10 09:00 Paris -> effectif_a_partir_du "2026-12-10"
def test_creer_optionnel_deux_fois_refuse(self): ...         # ProgrammeExistant
def test_programmes_des_lots_sans_enfants_identique(self): ...   # mêmes clés et valeurs qu'avant (registre repris seul)
def test_station_ignore_les_lots_enfants(self): ...
def test_planificateur_genere_le_lot_enfants_manquant_meme_jour_fait(self): ...   # état du jour "fait" pour les 3 adultes
def test_planificateur_sans_enfants_ne_demande_rien_de_plus(self): ...
def test_prompt_illustration_enfants_sans_titres(self): ...
```

- [ ] **Step 2: Run** `TESTS tests.test_enfants_type` — Expected: FAIL.
- [ ] **Step 3: Implement** les interfaces ci-dessus ; relire chaque usage de `ORDRE_JOUR` et `TYPES_LOT` (`grep -n "ORDRE_JOUR\|TYPES_LOT" serveur outils`) : un défaut « tous les types » devient `types_par_defaut(...)`.
- [ ] **Step 4: Run** `TESTS tests.test_enfants_type tests.test_lots_genres tests.test_instantane_comptes tests.test_station tests.test_programmes tests.test_programmes_planification tests.test_programmes_reprise tests.test_lots_planification tests.test_generations tests.test_series tests.test_illustrations` — Expected: PASS, instantanés inchangés (`git diff --stat tests/*.json` vide).
- [ ] **Step 5: Commit** ; message « Enfants, tâche 4 : type de lot facultatif, sans régression ».

### Task 5: Composition des séries (histoire puis chansons, rotation)

**Files:**
- Create: `serveur/lots_enfants.py` (partie composition), `tests/test_lots_enfants_composition.py`

**Interfaces:**
- Consumes: `PisteSource`.
- Produces (`serveur/lots_enfants.py`) :
  - `JOURS_HISTOIRE = 14`, `JOURS_CHANSON = 3`, `CHANSONS_PAR_SERIE = 2`, `HISTORIQUE_MAX = 5000`
  - `class HistoriqueEnfants(donnees: Path)` : `<donnees>/lots/enfants/historique.json` = `{uri: "AAAA-MM-JJ"}` ; `derniere_fois(uri: str) -> str | None` ; `enregistrer(jour: str, uris: Iterable[str]) -> None` (atomique ; au-delà de `HISTORIQUE_MAX`, les plus anciennes sortent).
  - `composer_series(jour: date, histoires: list[PisteSource], chansons: list[PisteSource], historique: HistoriqueEnfants, duree_cible_s: float, graine: str, deja: Iterable[str] = ()) -> tuple[list[list[PisteSource]], list[str]]` : (groupes, motifs de repli). Un groupe = 1 histoire + `CHANSONS_PAR_SERIE` chansons, jusqu'à ce que la somme des durées atteigne `duree_cible_s`. Une piste (uri, ou première uri d'une suite) n'apparaît jamais deux fois dans le lot ni dans `deja`.

Algorithme (le reste est déterminé par les tests) :
```
histoires éligibles = pas entendues depuis JOURS_HISTOIRE jours ; triées par durée ; poids 3 / 2 / 1 par tiers (court -> long)
premier groupe du lot (deja vide) : l'histoire éligible la plus courte ; ensuite : tirage pondéré (random.Random(graine))
aucune éligible : la moins récemment entendue (motif « histoires toutes entendues récemment : la moins récente repasse »)
aucune histoire du tout : groupe de 3 chansons (motif « aucune histoire disponible »)
chanson : source tirée uniformément parmi les sources qui ont une chanson éligible (JOURS_CHANSON), puis piste ; même repli
moins de 3 pistes possibles pour un groupe : arrêt, motif « plus assez de pistes » (jamais de boucle sans fin)
```

- [ ] **Step 1: Write the failing tests**

```python
def test_premiere_serie_ouvre_sur_l_histoire_la_plus_courte(self): ...
def test_une_histoire_puis_deux_chansons(self): ...
def test_histoire_pas_reprise_avant_14_jours(self): ...          # entendue il y a 13 j : absente ; 14 j : permise
def test_chanson_pas_reprise_avant_3_jours(self): ...
def test_repli_quand_tout_est_entendu_jamais_d_impasse(self): ... # groupes non vides, motif présent
def test_chaque_source_pese_autant(self): ...                     # source A 100 chansons, B 2 : B >= 35 % des tirages sur 200 groupes
def test_jamais_deux_fois_dans_le_lot(self): ...
def test_suite_compte_comme_une_histoire(self): ...
def test_sans_histoire_groupes_de_chansons(self): ...
def test_meme_graine_meme_lot(self): ...
def test_historique_borne(self): ...
```

- [ ] **Step 2: Run** `TESTS tests.test_lots_enfants_composition` — Expected: FAIL.
- [ ] **Step 3: Implement** `HistoriqueEnfants` et `composer_series`.
- [ ] **Step 4: Run** `TESTS tests.test_lots_enfants_composition` — Expected: PASS.
- [ ] **Step 5: Commit** ; message « Enfants, tâche 5 : composition des séries ».

### Task 6: Charte et intermèdes enfantins

**Files:**
- Create: `serveur/charte_enfants.py`, `tests/test_charte_enfants.py`

**Interfaces:**
- Consumes: `serveur.lots._demander(moteur, cid, consigne, schema, lire)`, `serveur.lots._propre_lu`, `ErreurEcriture`, `PlafondAtteint`, `PisteSource`.
- Produces (`serveur/charte_enfants.py`) :
  - `FORMATS = ("histoire", "devinette", "comptine", "on_bouge", "le_savais_tu")` ; `SCHEMA_INTERMEDES` = objet `{"fil": string, "intermedes": [{"format": enum FORMATS, "texte": string}]}`, tout requis, rien d'autre.
  - `MOTS_INTERDITS: frozenset[str]` (au moins : mort, mourir, meurt, tuer, tué, sang, arme, fusil, guerre, bombe, attentat, accident, maladie, hôpital, alcool, bière, vin, cigarette, drogue, sexe, politique, élection, président, actualité, match, football, foot, score, championnat, ligue, fm_stats, spotify, publicité, cauchemar, terrifiant, horrible).
  - `consigne_intermedes(n: int, jour: date, fils_recents: list[str]) -> str` : public 3 à 6 ans ; tutoiement ; phrases de 12 mots au plus ; 15 à 70 mots ; formats en alternance ; un « fil du jour » = un personnage **inventé** et son petit univers, différent de `fils_recents`, jamais un personnage existant de livre, de disque ou de dessin animé ; saison du `jour` (sans date ni chiffre) ; interdits (actualité, sport, marques, chiffres, dates, mort, violence, peur forte, sujets d'adultes, vouvoiement) ; `n` intermèdes. **Aucun paramètre ne porte un titre ou un artiste.**
  - `intermede_valable(texte: str) -> str | None` : `None` si conforme, sinon le motif (« trop court », « trop long », « phrase trop longue » au-delà de 15 mots, « chiffre », « vouvoiement », « mot interdit : … »).
  - `INTERMEDES_SECOURS: tuple[str, ...]` (au moins 12, tous valables, tutoiement).
  - `ecrire_intermedes(moteur, n: int, jour: date, fils_recents: list[str], graine: str) -> tuple[str, list[str], dict]` : (fil, `n` textes distincts, mesures `{"refuses", "secours"}`) ; un seul appel `_demander(moteur, f"enfants-{graine}", …)` ; texte refusé ou manquant : secours tiré par la graine, jamais deux fois le même dans le lot ; `ErreurEcriture` : fil `""` et que des secours ; `PlafondAtteint` remonte.
  - `annonce(piste: PisteSource, graine: str) -> str` (histoire : « Et maintenant, une histoire : {titre}. » et variantes ; chanson : « Une chanson : {titre}, avec {artiste}. » et variantes ; `_propre_lu`) ; `accueil(nom: str, fil: str) -> str` ; `conclusion(nom: str, derniere: PisteSource | None) -> str` (tutoiement, modèles écrits).

Ruling : public 3 à 6 ans — why : « type Petit Ours Brun » vise cet âge — cost if wrong : la consigne et la liste de secours à réécrire.

- [ ] **Step 1: Write the failing tests**

```python
def test_intermede_valable(self):
    self.assertIsNone(intermede_valable("Coucou ! Aujourd'hui, Lulu la tortue cherche son chapeau. Où est-il caché ? Dans le jardin, sous une feuille !"))
    self.assertEqual(intermede_valable("Vous allez adorer cette histoire, les amis, elle est vraiment très belle et douce."), "vouvoiement")
    self.assertTrue(intermede_valable("Il y a 3 lapins dans le pré, ils sautent et ils jouent tout le temps ensemble.").startswith("chiffre"))
    self.assertTrue(intermede_valable("Le loup voulait tuer le petit cochon, mais il a eu très peur et il est parti.").startswith("mot interdit"))
def test_secours_tous_valables_et_au_moins_12(self): ...
def test_un_seul_appel_pour_tout_le_lot(self): ...          # FauxMoteur : 1 appel pour n = 7
def test_intermede_refuse_remplace_par_un_secours(self): ...
def test_moteur_en_panne_que_des_secours(self): ...
def test_plafond_remonte(self): ...
def test_consigne_tutoiement_et_age(self): ...              # « 3 à 6 ans », « tu », fils récents cités comme interdits
def test_annonce_et_conclusion_tutoient(self): ...
```

- [ ] **Step 2: Run** `TESTS tests.test_charte_enfants` — Expected: FAIL.
- [ ] **Step 3: Implement** `serveur/charte_enfants.py`.
- [ ] **Step 4: Run** `TESTS tests.test_charte_enfants` — Expected: PASS.
- [ ] **Step 5: Commit** ; message « Enfants, tâche 6 : charte et intermèdes enfantins ».

### Task 7: Voix « d'enfant » : transposition et échantillon

**Files:**
- Modify: `serveur/voix.py` (`EncodeurFfmpeg.transposer`, `_wav_transpose`, `FabriqueVoix._ligne_voisine`, `valider_demande_echantillon`, `FabriqueEchantillon.fabriquer`), `serveur/voix_voisin.py` (`reglages_qwen3`), `serveur/http.py` (`_voix_echantillon` transmet `hauteur`), `docs/voix.md`
- Create: `tests/test_voix_hauteur.py`

**Interfaces:**
- Produces :
  - `serveur/voix.py` : `HAUTEUR_MIN, HAUTEUR_MAX = -4.0, 6.0` ; `EncodeurFfmpeg.transposer(wav: bytes, demi_tons: float) -> bytes` (filtre `asetrate=24000*r,aresample=24000,atempo=1/r`, `r = 2 ** (demi_tons / 12)`, mono 24 kHz 16 bits ; hors bornes : `ErreurVoix`) ; `_wav_transpose(encodeur, wav, demi_tons) -> bytes` (encodeur sans `transposer` ou valeur 0 : WAV inchangé).
  - `reglages_qwen3` recopie `hauteur` quand une source la donne (clé **absente** sinon : empreintes inchangées).
  - `_ligne_voisine` : après `_wav_accelere`, `_wav_transpose` si `reglages.get("hauteur")`.
  - `POST /voix/echantillon` accepte `hauteur` (nombre de -4 à 6) pour une voix `qwen3:` ou `profil:` seulement (sinon 400 « hauteur : seulement pour une voix Qwen3 ou un profil de voix ») ; `FabriqueEchantillon.fabriquer(voix, texte, filtre="aucun", temp=None, pas=None, hauteur=None)`.
- Dépendance signalée, **pas une tâche** : une vraie voix d'enfant relève du projet voisin Voix_Essai (modèle à description de voix, ou référence enregistrée avec l'accord du parent via les profils de voix) ; à écrire dans `docs/voix.md`, section « Voix d'enfant ».

- [ ] **Step 1: Write the failing tests** (`tests/test_voix_hauteur.py`)

```python
def test_empreinte_sans_hauteur_inchangee(self):
    # écrire D'ABORD ce test avec l'empreinte calculée par le code actuel (segment qwen3:vivian, réglages {"vitesse": 1.15}) : il passe avant la modification et doit passer après
def test_transposer_commande_ffmpeg(self): ...        # popen factice : arguments contiennent "asetrate=" et "atempo="
def test_hauteur_hors_bornes(self): ...               # 6.5 -> ErreurVoix
def test_transpose_apres_vitesse(self): ...           # encodeur factice : appels ["accelerer", "transposer"] dans cet ordre
def test_sans_hauteur_aucune_transposition(self): ...
def test_echantillon_hauteur_qwen3(self): ...
def test_echantillon_hauteur_refusee_pour_pocket(self): ...
```

- [ ] **Step 2: Run** `TESTS tests.test_voix_hauteur` — Expected: FAIL sauf `test_empreinte_sans_hauteur_inchangee` (PASS, garde-fou).
- [ ] **Step 3: Implement** les interfaces ; documenter `hauteur` et la dépendance dans `docs/voix.md`.
- [ ] **Step 4: Run** `TESTS tests.test_voix_hauteur tests.test_voix tests.test_voix_qwen3 tests.test_catalogue_voix tests.test_profils_voix tests.test_http_profils_voix tests.test_lots_genres` — Expected: PASS.
- [ ] **Step 5: Commit** ; message « Enfants, tâche 7 : transposition de la voix et échantillon ».

### Task 8: Génération du lot enfants

**Files:**
- Modify: `serveur/lots_enfants.py` (génération), `serveur/lots.py` (`generer_lots_du_jour`), `serveur/generation_lots.py` (`GenerateurLots.generer`)
- Create: `tests/test_lots_enfants.py`

**Interfaces:**
- Consumes: `SourcesEnfants.pistes_actives / reglages`, `composer_series`, `HistoriqueEnfants`, `ecrire_intermedes`, `annonce`, `accueil`, `conclusion`, `lots.reglages_voix_julien`, `lots.duree_serie_s`, `lots._verrou_du_lot`, `lots._alerter`, `series.Serie / Titre / construire_lot`, `StockageSeries`, `serveur.ecriture.SegmentTexte`.
- Produces (`serveur/lots_enfants.py`) :
  - `synthetiser_intermede(serie_id: str, texte: str, voix, reglages: dict, *, alerte=None, donnees=None) -> str` : segment `enfant-<serie_id>-<sha256(texte|voix|hauteur)[:12]>`, `equipe=[reglages["voix"]]`, réglages voisins = `reglages_voix_julien(donnees)` dont `reglages_voix[voix]` reçoit `{"vitesse": 1.0, "hauteur": reglages["hauteur"]}` ; voix remplacée par Pocket : fichier supprimé, alerte `capsule-voix`, `""` (comme `synthetiser_capsule`).
  - `generer_lot_enfants(jour, *, moteur, stockage, voix, sources: SourcesEnfants, historique: HistoriqueEnfants, duree_cible_s: float = 3600, nom_programme: str | None = None, alerte=None, donnees=None, arret_abonnement=None) -> Lot` : lot `<jour>-enfants`, séries `<jour>-enfants-<k>` ; sous `_verrou_du_lot` ; reprise (séries enregistrées gardées, uris dans `deja`, capsule muette refaite) ; `lot.theme` = fil du jour (fils des 30 derniers jours lus dans le stockage) ; capsule = (accueil si première série) + intermède + annonce de la première piste ; titres `origine` `histoire` / `chanson` (une suite = ses pistes dans l'ordre) ; série écrite, historique enfants rempli, lot réécrit après chaque série ; `arret_abonnement` vérifié avant chaque série ; conclusion (modèle + dernière chanson du catalogue, même voix) ; `complet` seulement à la cible avec tout l'audio ; incomplet : alerte `lot-incomplet` en français ; `PlafondAtteint` remonte après l'écriture du lot. Le registre de la semaine adulte n'est jamais touché.
  - `lots.generer_lots_du_jour` : `type_lot == "enfants"` → `generer_lot_enfants(...)` avec `sources_enfants` et `historique_enfants` retirés de `reglages` (comme `sources_datees`) et `duree_cible_s` / `nom_programme` du programme ; les autres types : appel identique à aujourd'hui.
  - `GenerateurLots.generer` : construit `SourcesEnfants(self.donnees, spotify=self.spotify)` et `HistoriqueEnfants(self.donnees)` seulement si `"enfants"` est dans les types.
- Ruling : la conclusion finit par une chanson du catalogue, jamais un titre aimé — why : le lot enfants ne lit jamais les goûts adultes — cost if wrong : aucun.

- [ ] **Step 1: Write the failing tests** (faux moteur JSON, fausse fabrique de voix qui note `equipe` et `chatterbox`, faux Spotify, dossier temporaire)

```python
def test_lot_complet_histoire_puis_chansons_et_conclusion(self): ...
def test_aucune_donnee_spotify_dans_les_consignes(self):
    for consigne in moteur.consignes:
        for p in histoires + chansons:
            self.assertNotIn(p.titre, consigne); self.assertNotIn(p.artiste, consigne)
def test_voix_et_hauteur_de_la_playlist(self): ...     # equipe == ["qwen3:vivian"] ; reglages_voix["qwen3:vivian"]["hauteur"] == 3.0
def test_repli_pocket_refuse_lot_incomplet_alerte(self): ...
def test_reprise_ne_refait_pas_les_series(self): ...
def test_registre_adulte_intact_historique_enfants_rempli(self): ...
def test_arret_abonnement_lot_incomplet(self): ...
def test_moteur_en_panne_lot_complet_avec_secours(self): ...
def test_spotify_injoignable_sans_cache_lot_incomplet_alerte(self): ...
def test_deux_generations_meme_jour_une_seule_serie_par_rang(self): ...      # deux fils sur le même lot : ids de séries uniques
def test_changer_de_voix_ne_touche_que_le_lot_suivant(self): ...
def test_generer_lots_du_jour_adultes_appel_identique(self): ...             # generer_lot reçoit les mêmes arguments qu'avant pour les 3 types
```

- [ ] **Step 2: Run** `TESTS tests.test_lots_enfants` — Expected: FAIL.
- [ ] **Step 3: Implement** les interfaces.
- [ ] **Step 4: Run** `TESTS tests.test_lots_enfants tests.test_lots_enfants_composition tests.test_lots_assemblage tests.test_lots_planification tests.test_lots_genres tests.test_lots_blocage tests.test_lots_carte_blanche` — Expected: PASS.
- [ ] **Step 5: Commit** ; message « Enfants, tâche 8 : génération du lot enfants ».

### Task 9: Routes HTTP `/enfants` et documentation

**Files:**
- Modify: `serveur/http.py` (`creer_serveur(..., spotify=None)`, gestionnaires, `_routes`), `serveur/app.py` (transmet le client Spotify), `docs/api.md` (section « Playlist enfants »)
- Create: `tests/test_http_enfants.py`

**Interfaces:**
- Consumes: `SourcesEnfants`, `RegistreProgrammes.creer_optionnel`, `PROGRAMME_ENFANTS_DEFAUT`, `ProgrammeExistant`, `lien_spotify`, `AlbumIntrouvable`, `ErreurSpotify`, `_programme_vue`.
- Produces (toutes routes privées, dans `_routes`, racine du compte comme les autres) :
  - `GET /enfants` → 200 `{"programme": <vue du programme> | null, "reglages": {...}, "sources": [...]}` (`SourcesEnfants.vue(jour de Paris)`).
  - `POST /enfants` → 201 `{"programme": …}` ; existe déjà : 409 `{"erreur": "La playlist enfants existe déjà."}`.
  - `PUT /enfants` corps `{filtre_explicite?, voix?, hauteur?, choix?}` → 200 vue ; 400 message de `ValueError`.
  - `POST /enfants/sources` corps `{"lien": str, "genre": "histoires"|"chansons", "nom"?: str, "pistes"?: [...]}` → 201 vue. Album : résolu par le service (client absent : 503 « Spotify n'est pas configuré sur le service. ») ; playlist sans `pistes` : 400 « Une playlist se lit depuis le téléphone : mettez l'application à jour. » ; lien invalide : 400 « Lien Spotify d'album ou de playlist attendu. » ; `AlbumIntrouvable` : 404 « Album introuvable sur Spotify (lien périmé ou album absent en France). » ; `ErreurSpotify` : 502 « Spotify ne répond pas : réessayez plus tard. » ; trop de pistes : 400.
  - `DELETE /enfants/sources/<id>` → 204 ; album du catalogue : 400 « Un album du catalogue se décoche, il ne se retire pas. ».
  - Une `SourcesEnfants` est construite par requête sur la racine du compte (aucun état partagé hors client Spotify).

- [ ] **Step 1: Write the failing tests** (serveur de test comme `tests/test_http_programmes.py`)

```python
def test_get_enfants_sans_programme(self): ...            # programme null, 61 sources
def test_post_enfants_cree_puis_409(self): ...
def test_programmes_inchanges_sans_creation(self): ...     # GET /programmes identique avant/après GET /enfants
def test_put_reglages_et_refus_francais(self): ...
def test_ajout_album_et_playlist(self): ...
def test_playlist_trop_longue_400(self): ...
def test_lien_invalide_400_et_album_introuvable_404(self): ...
def test_retrait_catalogue_refuse(self): ...
def test_sans_jeton_401(self): ...
def test_deux_racines_isolees(self): ...                   # deux serveurs, deux dossiers : réglages indépendants
```

- [ ] **Step 2: Run** `TESTS tests.test_http_enfants` — Expected: FAIL.
- [ ] **Step 3: Implement** ; documenter les routes, corps et réponses dans `docs/api.md`.
- [ ] **Step 4: Run** `TESTS tests.test_http_enfants tests.test_http_programmes tests.test_http_comptes tests.test_http_lots tests.test_instantane_comptes tests.test_http` — Expected: PASS.
- [ ] **Step 5: Commit** ; message « Enfants, tâche 9 : routes /enfants ».

### Task 10: Application — créer, régler et écouter la playlist enfants

**Files:**
- Create: `lib/etat/enfants.dart`, `lib/ecrans/enfants_ecran.dart`, `lib/spotify/lien_spotify.dart`, `test/etat/enfants_test.dart`, `test/ecrans/enfants_ecran_test.dart`, `test/spotify/lien_spotify_test.dart`
- Modify: `lib/api/client_api.dart`, `lib/api/modeles.dart`, `lib/spotify/lecture_spotify.dart`, `lib/ecrans/programmes_ecran.dart`, `lib/ecrans/programme_formulaire.dart`, `lib/etat/filtres_playlists.dart`, `lib/etat/likes_session.dart`, `lib/ecrans/lecteur_ecran.dart`, `lib/ecrans/liste_titres_serie.dart`, `lib/ecrans/lots_ecran.dart`, `lib/ecrans/series_ecran.dart`, `lib/ecrans/station_ecran.dart`

**Interfaces:**
- Consumes: routes de la tâche 9 ; `POST /voix/echantillon` avec `hauteur`.
- Produces :
  - `ClientApi` : `Future<VueEnfants> enfants()`, `Future<VueEnfants> creerEnfants()`, `Future<VueEnfants> modifierEnfants(Map<String, dynamic> changements)`, `Future<VueEnfants> ajouterSourceEnfants({required String lien, required String genre, String? nom, List<Map<String, dynamic>>? pistes})`, `Future<void> retirerSourceEnfants(String id)` ; `echantillon(..., double? hauteur)`.
  - `modeles.dart` : `VueEnfants {Programme? programme; bool filtreExplicite; String voix; double hauteur; List<SourceEnfants> sources}`, `SourceEnfants {id, type, genre, nom, artistes, statut, saison, enSaison, cochee, nouveau, pistes, ecartees, lisible}`.
  - `lien_spotify.dart` : `({String type, String id})? lienSpotify(String texte)` (mêmes cas que `lien_spotify` Python).
  - `LectureSpotify.pistesPlaylist(String acces, String id) -> Future<List<Map<String, dynamic>>>` : `GET /v1/playlists/{id}/items?market=FR&limit=50` paginé, 500 pistes au plus, `{"uri", "titre", "artiste", "duree_s", "explicite"}` ; 403/404 : `ErreurSpotify` au message « Spotify ne laisse lire que vos playlists (créées par vous ou collaboratives). » (texte ajusté au constat de la sonde, tâche 1).
  - `EnfantsEtat` (`ChangeNotifier`) : `charger()`, `creer()`, `cocher(id, bool)`, `filtreExplicite(bool)`, `voix(String, double)`, `ajouter(String lien, String genre)` (playlist : lue par `pistesPlaylist` puis envoyée), `retirer(id)` ; `erreur` en français.
  - `EnfantsEcran` : sections « Sûres » (cochées), « Proposées » (décochées), « De saison », « Ajoutées » ; pastille « nouveau » ; « 0 piste retenue » si `pistes == 0` ; bouton « Ajouter une playlist ou un album » (champ lien + choix Histoires/Chansons, Chansons par défaut pour une playlist) ; interrupteur « Exclure les titres explicites » ; choix de la voix (catalogue Qwen3 et mes voix) + curseur hauteur (-4 à +6, pas 1) + « Écouter » (phrase fixe enfantine).
  - `ProgrammesEcran` (section Playlists) : tuile « Créer la playlist enfants » si `programme == null`, sinon la carte du programme `enfants` ; `ProgrammeFormulaire` : pour `origine == 'enfants'`, l'étape « Origine » est remplacée par l'étape « Enfants » qui ouvre `EnfantsEcran`.
  - `FiltresPlaylists.rubriques` : `'enfants': 'Enfants'` ajouté en tête.
  - `likes_session.dart` : `bool peutAimer(String origine) => origine != 'histoire' && origine != 'chanson'` ; les cinq écrans à cœur n'affichent le cœur que si `peutAimer` (origine du titre courant ; ajouter `origine` à l'info média si elle manque).

- [ ] **Step 1: Write the failing tests**

```dart
testWidgets('tuile Créer quand la playlist enfants n existe pas', ...);        // appui -> creerEnfants() appelé une fois
testWidgets('sûres cochées, proposées décochées, pastille nouveau', ...);
testWidgets('interrupteur explicite envoie filtre_explicite false', ...);
testWidgets('ajout d une playlist : lue par le téléphone puis envoyée avec ses pistes', ...);
testWidgets('playlist refusée par Spotify : message français, rien envoyé', ...);
testWidgets('Écouter envoie la voix et la hauteur', ...);
testWidgets('pas de cœur sur un titre histoire ou chanson', ...);
test('lienSpotify : mêmes cas que le service', ...);
test('rubrique Enfants dans les filtres', ...);
```

- [ ] **Step 2: Run** `FLUTTER "flutter test test/etat/enfants_test.dart test/ecrans/enfants_ecran_test.dart test/spotify/lien_spotify_test.dart"` — Expected: FAIL.
- [ ] **Step 3: Implement** les interfaces ci-dessus.
- [ ] **Step 4: Run** `FLUTTER "flutter analyze && flutter test"` — Expected: aucune erreur d'analyse, tous les tests PASS.
- [ ] **Step 5: Commit** (dépôt de l'application) ; message « Enfants, tâche 10 : playlist enfants dans l'application ».

### Task 11: Recette de bout en bout avec les vraies données — « non fait » tant qu'elle n'est pas faite

**Files:**
- Modify: `serveur/enfants_catalogue.json` (résultat réel de l'outil), `docs/memoire.md` (compte rendu), mémoire du projet (note « playlist enfants »)

- [ ] **Step 1: Suites complètes au serveur** : `TESTS discover -s tests` (via le lanceur) et `FLUTTER "flutter analyze && flutter test"`. Expected: tout PASS, `tests/instantane_*.json` inchangés.
- [ ] **Step 2: Déployer** le service (entre deux segments, règle de déploiement habituelle) et installer l'APK par la procédure habituelle du projet (`docs/memoire.md`).
- [ ] **Step 3: Catalogue réel** : dans le conteneur du service (l'outil est dans l'image), `python -I -m outils.catalogue_enfants verifier --sortie /data/enfants_catalogue.json` ; relire le tableau (déclassés, vérifiés, résultat partiel en cas de limite 429). `chercher` ne marque JAMAIS « sûr » : tout ce qu'il trouve est `propose` (décoché) ; seul un album vérifié par nom et artistes, puis validé par le Directeur, devient servable. Valider le diff, le committer, redéployer.
- [ ] **Step 4: Sur le téléphone du Directeur (compte `defaut`)** : Programmes > Playlists > « Créer la playlist enfants » ; vérifier les sources (sûres cochées, proposées décochées, Noël actif en décembre) ; ajouter une vraie playlist par son lien (par exemple « Babyboy ») et un album ; écouter trois échantillons (`qwen3:vivian` +3, `qwen3:serena` +3, `qwen3:vivian` 0) ; le Directeur choisit ; filtre explicite laissé actif.
- [ ] **Step 5: Générer le lot du jour** : laisser le planificateur le faire (lot manquant du jour) ou, dans le conteneur, `python -m outils.generer_lots --jours <aujourd'hui> --types enfants`. Vérifier par `GET /lots?jour=<aujourd'hui>` : lot `enfants` complet ; chaque série = une histoire ≤ 480 s puis deux chansons ; aucune piste explicite ; `intermede_valable` vrai sur chaque intermède enregistré (ou secours) ; `<donnees>/lots/enfants/historique.json` rempli ; registre de la semaine adulte inchangé ; `GET /station/suite` sans série enfants.
- [ ] **Step 6: Écoute par le Directeur** du lot entier (voix, intermèdes, rythme histoires/chansons, chansons de sa playlist). Ses remarques sont corrigées par la même famille de tâches ; deux cycles au plus, puis le dire.
- [ ] **Step 7: Lendemain** : le lot enfants de J+2 a été fait par le planificateur, en dernier (après les lots adultes) ; les trois lots adultes et les émissions de la nuit sont complets comme avant (même ordre, mêmes types attendus dans « Générations »).
- [ ] **Step 8: Compte rendu** dans `docs/memoire.md` et la mémoire du projet : ce qui a été vérifié, avec les vraies données. La fonctionnalité n'est dite **terminée** qu'après les étapes 4 à 7 ; sinon « non fait » et ce qui reste.
- [ ] **Step 9: Commit** ; fusion de `enfants` dans `comptes` une fois la recette faite (autorisation de fusion permanente pour les PR de ce dépôt aux tests verts).

---

## Self-review

- Couverture de la spec : modèle facultatif (T4), sources et catalogue « sûrs » (T2, T3), recherche de nouveaux albums
  (T2, T11), sources de l'utilisateur dont playlist lue par le téléphone (T1, T3, T9, T10), filtre explicite (T3, T10),
  histoires rapides et pas de livre audio (T3, T5), séquence histoire puis chansons (T5), intermèdes et charte (T6),
  aucune donnée Spotify vers l'IA (T6, T8), voix transposée et dépendance Voix_Essai (T7), génération, reprise, alertes
  (T8), routes (T9), application et cœur caché (T10), station, illustration et non-régression (T4, T8, T9), recette
  réelle (T11).
- Noms vérifiés d'une tâche à l'autre : `PisteAlbum`, `PisteSource`, `SourcesEnfants.pistes_actives`,
  `HistoriqueEnfants`, `composer_series`, `ecrire_intermedes`, `synthetiser_intermede`, `generer_lot_enfants`,
  `types_par_defaut`, `creer_optionnel`, `PROGRAMME_ENFANTS_DEFAUT`, `lien_spotify` / `lienSpotify`.
- Review Focus : chacune des cinq lignes a son test nommé dans la tâche propriétaire (T3, T8, T9).
