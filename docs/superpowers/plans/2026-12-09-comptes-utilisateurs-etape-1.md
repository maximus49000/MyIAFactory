# Comptes utilisateurs, étape 1 (comptes, connexion, migration sans changement du contenu généré) — plan d'implémentation

> **Pour les agents qui exécutent :** SOUS-SKILL REQUIS : superpowers:subagent-driven-development (recommandé) ou
> superpowers:executing-plans, tâche par tâche. Les étapes utilisent des cases à cocher (`- [ ]`).

**Objectif :** remplacer le jeton unique par des comptes identifiant + mot de passe (sessions opaques révocables), avec le
seul compte du Directeur branché sur la racine de données actuelle, sans qu'un seul octet du contenu généré ni des
fichiers de données existants ne change.

**Architecture :** trois petits modules sans dépendance (`serveur/comptes.py` registre + hachage, `serveur/sessions.py`,
`serveur/tentatives.py`) et un module d'autorisation (`serveur/autorisation.py`) qui transforme l'en-tête
`Authorization` en une `Identite` (compte, rôle, racine). `serveur/http.py` résout cette identité **en un seul endroit**
(`_traiter`) avant toute route ; à l'étape 1 seule la racine du Directeur existe (la racine actuelle, `defaut`) : toute
route de données demandée par un autre compte est refusée avant d'être servie (les racines par compte sont l'étape 2).
`SERVICE_JETON` reste valable et vaut le compte du Directeur. Côté application, l'écran de connexion demande identifiant
et mot de passe, garde le jeton de session dans le stockage sécurisé, et la roue crantée offre changement de mot de
passe, déconnexion et (Directeur seulement) administration des comptes.

**Pile :** Python 3.12, bibliothèque standard seule (`hashlib.scrypt`, `secrets`, `hmac`), `unittest` ; Flutter/Dart
(`flutter_secure_storage`, `shared_preferences`, `http`, `MockClient`).

**Spec :** `C:/Users/maxim/Downloads/MyIAFactory/docs/superpowers/specs/2026-12-09-comptes-utilisateurs-design.md`
(lire en entier, y compris « Décisions du Directeur »).

**Dépôts et branches :** service `C:/Users/maxim/Downloads/Emission_Trajet` et application
`C:/Users/maxim/Downloads/Emission_Trajet_APK`, chacun sur une branche `comptes` créée depuis `programmes`
(têtes au moment du plan : service `afe004b`, application `85ab2d0`). Rien n'est poussé ni déployé avant la tâche 13.

## Global Constraints

- Tests **uniquement au serveur**, jamais au poste (règle permanente du Directeur). Service, depuis MyIAFactory :
  `cd C:/Users/maxim/Downloads/MyIAFactory && py -3.12 lancer.py serveur-tests --dossier "C:\Users\maxim\Downloads\Emission_Trajet" --serveur -- python -m unittest <modules>`
  (suite complète `python -m unittest discover` une seule fois, en fin de tâche 9 ; l'erreur préexistante connue
  `test_illustrations…trace_envoyee` n'est pas un échec de ce plan). Application :
  `bash C:/Users/maxim/AppData/Local/Temp/claude/s/890583551166/scratchpad/flutter_serveur.sh "flutter pub get >/dev/null && flutter test <fichiers>"`
  (le script envoie le projet au serveur par `tar | ssh` et lance `flutter test` dans un conteneur jetable
  `myiafactory/agent:latest`, `--memory 12g --cpus 4` ; s'il a été effacé, le recréer sur ce modèle avec l'hôte et la clé
  lus dans la configuration locale du poste, jamais écrits dans un dépôt). Repli au poste seulement si le serveur est
  injoignable, et le dire.
- Aucun mot de passe, jeton, empreinte, sel, IP ni clé dans un dépôt, un exemple, un test (valeurs de test fabriquées
  à l'exécution par `secrets` ou littéraux manifestement factices du type `"essai-Factice-0001"`), un journal, un message
  d'erreur ou une URL.
- La migration **ne renomme, ne déplace ni ne réécrit aucun fichier existant** ; seuls naissent
  `<données>/comptes/registre.json` et `<données>/comptes/sessions.json`. Le démarrage du service sans compte ne crée rien.
- `SERVICE_JETON` reste obligatoire au démarrage, reste accepté sur toutes les routes privées et vaut le compte du
  Directeur (identifiant interne `defaut`, rôle `admin`, racine = `<données>`), même si le registre est absent.
- Identifiant du Directeur : `maximus95380` ; identifiant interne du Directeur : `defaut`
  (`serveur.utilisateur.UTILISATEUR_DEFAUT`).
- Mots de passe : 12 caractères au moins, 128 au plus, refus des mots de passe courants et de ceux qui contiennent
  l'identifiant ; mot de passe provisoire à la création, `doit_changer` vrai jusqu'au premier changement.
- Hachage scrypt (`hashlib.scrypt`, n=2**15, r=8, p=1, longueur 32, `maxmem` 64 Mio, sel 16 octets) ; repli
  pbkdf2-HMAC-SHA256 600 000 itérations si scrypt est indisponible ; paramètres stockés avec l'empreinte.
- Jetons de session : 256 bits (`secrets.token_urlsafe(32)`), seule l'empreinte SHA-256 est stockée ; expiration
  glissante 90 jours sans usage ; révocation à la déconnexion, au changement de mot de passe (toutes sauf la courante), à
  la réinitialisation et à la désactivation du compte (toutes).
- Tentatives : par identifiant et par adresse, délai croissant après 5 échecs, blocage 15 minutes après 20 ; même message
  pour identifiant inconnu, compte désactivé et mauvais mot de passe : « Identifiant ou mot de passe incorrect. » ;
  comparaisons à temps constant (`hmac.compare_digest`), hachage factice pour un identifiant inconnu.
- Un identifiant de ressource d'un autre compte répond 404, jamais 403 ; une route d'administration demandée par un
  non-administrateur répond 404.
- Messages visibles en français, phrases complètes, sans code brut ; heures du journal en heure de Paris
  (`serveur.cout.heure_paris`).
- Journal des comptes (stderr) : connexion réussie ou refusée, création, changement et réinitialisation de mot de passe,
  révocation, désactivation, suppression — identifiant, appareil, heure de Paris ; jamais de mot de passe, de jeton ni
  d'empreinte.
- Non-régression : `tests/instantane_genres.json` (vérifié par `tests.test_lots_genres`) et le nouvel instantané
  `tests/instantane_comptes.json` (tâche 1) restent identiques à l'octet près.
- Rien de la fabrication (écriture, voix, habillage, illustrations, planificateur, lots) n'est modifié à l'étape 1.
- Commits : messages en français, terminés par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Hors étape 1 (ne pas faire) : racines par compte, fichiers communs, réglages globaux, planificateur central, clés Spotify
  par compte, Client ID fourni par le service, assistant de premier paramétrage, consommation par compte, playlist
  partagée.

## Review Focus

1. **Service derrière un mandataire** : si le service est servi par un mandataire (Caddy), toutes les requêtes ont la
   même adresse source ; vingt échecs d'un inconnu bloqueraient alors tout le monde. Attendu : l'adresse vient de
   `X-Forwarded-For` (dernière entrée) seulement si la source est un mandataire déclaré (`SERVICE_MANDATAIRES`), sinon de
   la socket ; un `X-Forwarded-For` envoyé par un client direct est ignoré. Test dans la tâche 9
   (`test_x_forwarded_for_ignore_sans_mandataire_declare`, `test_adresse_du_mandataire_declare`).
2. **Application déjà installée avec `SERVICE_JETON`** : après mise à jour, le téléphone du Directeur porte encore
   l'ancien jeton dans la clé `jeton`. Attendu : l'application continue de fonctionner sans reconnexion, sait qu'elle est
   en « jeton d'exploitation » (`GET /compte` → `via: "jeton_service"`), affiche l'administration (Directeur) et propose
   « Se connecter avec mon identifiant ». Test dans la tâche 10 (`ancien jeton : reste connecté, admin, via jeton_service`).
3. **Session expirée ou révoquée pendant l'usage** : n'importe quel appel en 401 doit ramener à l'écran de connexion
   avec « Session expirée : reconnectez-vous. », identifiant prérempli, adresse gardée — pas une erreur dans un écran.
   Test dans la tâche 10 (`401 sur une route quelconque : retour à la connexion`).
4. **Écritures concurrentes du registre et des sessions** (deux connexions simultanées, connexion pendant une révocation
   admin) : aucun fichier tronqué, aucune session perdue. Attendu : un verrou par fichier et une écriture atomique ; un
   fichier illisible n'est jamais écrasé (service : 503 « Comptes illisibles pour l'instant… » et `SERVICE_JETON` reste
   accepté). Tests dans les tâches 2 et 3 (`test_connexions_paralleles_aucune_perdue`,
   `test_registre_illisible_jamais_ecrase`).
5. **Libellé d'appareil et identifiant hostiles** (retour à la ligne, caractères de contrôle, 10 000 caractères) : rien
   ne doit forger une ligne de journal ni grossir le fichier. Attendu : appareil réduit à 60 caractères imprimables,
   identifiant validé par motif avant tout usage. Test dans la tâche 5 (`test_appareil_nettoye_dans_le_journal`).

---

## Fichiers

Service (`C:/Users/maxim/Downloads/Emission_Trajet`) :

| Fichier | Rôle |
|---|---|
| `serveur/comptes.py` (créer) | hachage, règles de mot de passe, `RegistreComptes` (`<données>/comptes/registre.json`), journal des comptes, écriture atomique |
| `serveur/mots_de_passe_courants.txt` (créer) | liste des mots de passe courants de 12 caractères et plus, en minuscules |
| `serveur/sessions.py` (créer) | `Sessions` (`<données>/comptes/sessions.json`) |
| `serveur/autorisation.py` (créer) | `Identite`, `Authentificateur`, `racine_du_compte`, classes de routes |
| `serveur/tentatives.py` (créer) | `Limiteur` en mémoire, `adresse_client` |
| `serveur/comptes_cli.py` (créer) | commande de secours `python -I -B -m serveur.comptes_cli …` + `amorcer_directeur` |
| `serveur/inventaire.py` (créer) | relevé et comparaison des empreintes des fichiers de données |
| `serveur/http.py` (modifier) | identité résolue dans `_traiter`, routes `/connexion`, `/deconnexion`, `/compte…`, `/admin/comptes…` |
| `serveur/app.py` (modifier) | amorçage du compte du Directeur au démarrage, `SERVICE_MANDATAIRES` |
| `docs/api.md` (modifier) | contrat des nouvelles routes et de l'authentification |
| `tests/instantane_comptes.py`, `tests/instantane_comptes.json` (créer) | instantané des routes de lecture et de l'inventaire |
| `tests/test_instantane_comptes.py`, `tests/test_comptes.py`, `tests/test_sessions.py`, `tests/test_http_comptes.py`, `tests/test_comptes_cli.py`, `tests/test_inventaire.py`, `tests/test_tentatives.py` (créer) | tests |

Application (`C:/Users/maxim/Downloads/Emission_Trajet_APK`) :

| Fichier | Rôle |
|---|---|
| `lib/api/client_api.dart` (modifier) | routes de compte et d'administration, rappel `surNonAutorise` |
| `lib/api/erreurs.dart` (modifier) | message du 401 |
| `lib/etat/connexion.dart` (modifier) | session, compte, identifiant, `sessionRefusee()` |
| `lib/etat/fin_de_session.dart` (créer) | arrêt de la lecture et vidage des caches à la déconnexion |
| `lib/app.dart` (modifier) | aiguillage connexion / mot de passe imposé / coque ; branchement du 401 |
| `lib/ecrans/connexion_ecran.dart` (modifier) | identifiant + mot de passe |
| `lib/ecrans/mot_de_passe_ecran.dart` (créer) | changement (imposé ou volontaire) |
| `lib/ecrans/comptes_admin_ecran.dart` (créer) | administration des comptes |
| `lib/ecrans/parametres_ecran.dart` (modifier) | section « Mon compte » et « Comptes » (admin) |
| `lib/services/garde_lecture.dart`, `lib/etat/likes_session.dart` (modifier) | `arreterTout()`, `vider()` |
| `test/api/comptes_api_test.dart`, `test/etat/connexion_comptes_test.dart`, `test/ecrans/mot_de_passe_test.dart`, `test/ecrans/comptes_admin_test.dart` (créer), `test/widget_test.dart` (modifier) | tests |

---

### Task 1: instantané de non-régression (avant tout changement de code)

**Fichiers :**
- Créer : `tests/instantane_comptes.py`, `tests/instantane_comptes.json`, `tests/test_instantane_comptes.py`

**Interfaces :**
- Produit : `preparer_donnees(dossier: Path) -> None` (jeu de données fixe : réglages de `profils/maxime.json` écrits par
  `serveur.utilisateur.ecrire_json(dossier, "reglages.json", …)` comme `tests/test_http_programmes.py`, charte de
  `docs/charte-directeur.json` par `serveur.charte.enregistrer_charte`, goûts fixes par `serveur.gouts.enregistrer_gouts`,
  un manifeste d'émission et un lot du jour construits comme dans `tests/test_api_emissions.py` et
  `tests/test_http_lots.py`) ;
  `ROUTES_LECTURE: tuple[str, ...]` = `/reglages`, `/programmes`, `/programmes/classiques`, `/charte`, `/gouts`,
  `/gouts/genres`, `/profil`, `/emissions/2026-12-10`, `/lots?jour=2026-12-10`, `/series`, `/generations`,
  `/genres/catalogue`, `/voix/equipes`, `/alertes`, `/consommation` ;
  `capturer(entete_auth: Callable[[int, Path], str] | None = None, donnees: Path | None = None) -> dict` : démarre
  `creer_serveur(JETON, 0, donnees=…, maintenant=lambda: MAINTENANT)` avec `MAINTENANT = datetime(2026, 12, 10, 8, 0,
  tzinfo=timezone.utc)`, appelle `ROUTES_LECTURE` **deux fois** (la première atteint le point fixe de la reprise des
  programmes), rend `{"routes": {chemin: [statut, corps]}, "inventaire": {chemin_relatif: sha256}}` du second passage ;
  `entete_auth(port, dossier)` rend l'en-tête `Authorization` à utiliser (défaut : `Bearer JETON`) ;
  `python -m tests.instantane_comptes [--donnees D] [--sortie F]` écrit la capture (défaut : `instantane_comptes.json`).
- Les champs dépendant d'un chemin temporaire (s'il y en a) sont remplacés par `<donnees>` avant écriture.

- [ ] **Étape 1 : écrire `tests/instantane_comptes.py`** sur le modèle de `tests/instantane_genres.py` (docstring : écrit
  par ce module AVANT l'ajout des comptes, au serveur).
- [ ] **Étape 2 : générer l'instantané au serveur sur la tête `afe004b` non modifiée**
  Run : `… --serveur -- python -m tests.instantane_comptes` puis rapatrier `tests/instantane_comptes.json` (la sortie de la
  commande l'affiche en entier si le lanceur ne rapatrie pas les fichiers : `--sortie -` écrit sur la sortie standard).
  Attendu : fichier non vide, aucun statut 500, `/programmes` en 200 avec six programmes.
- [ ] **Étape 3 : écrire le test**

```python
class InstantaneComptesTest(unittest.TestCase):
    def test_jeton_de_service_identique_a_l_instantane(self):
        attendu = json.loads(instantane_comptes.CHEMIN.read_text(encoding="utf-8"))
        self.assertEqual(instantane_comptes.capturer(), attendu)
```

- [ ] **Étape 4 : lancer** `tests.test_instantane_comptes tests.test_lots_genres` au serveur. Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 1 : instantané des routes de lecture avant les comptes`.

---

### Task 2: registre des comptes et hachage

**Fichiers :**
- Créer : `serveur/comptes.py`, `serveur/mots_de_passe_courants.txt`, `tests/test_comptes.py`

**Interfaces :**
- Produit (dans `serveur/comptes.py`) :
  - `DIRECTEUR_ID = "defaut"`, `DIRECTEUR_IDENTIFIANT = "maximus95380"`, `MOTIF_IDENTIFIANT = re.compile(r"[a-z0-9][a-z0-9._-]{2,39}")`
  - `class MotDePasseRefuse(ValueError)`, `class CompteInvalide(ValueError)`, `class CompteInconnu(KeyError)`,
    `class ComptesIllisibles(OSError)`
  - `hacher_mot_de_passe(mdp: str) -> dict` → `{"algo": "scrypt", "n", "r", "p", "sel": b64, "empreinte": b64}` ou
    `{"algo": "pbkdf2_sha256", "iterations": 600000, "sel", "empreinte"}`
  - `verifier_mot_de_passe(mdp: str, stocke: dict | None) -> bool` (temps constant ; `stocke=None` → hachage factice
    aux paramètres courants puis `False`)
  - `valider_mot_de_passe(mdp: str, identifiant: str) -> None` (lève `MotDePasseRefuse` avec la phrase exacte)
  - `normaliser_identifiant(brut: str) -> str` (minuscules, espaces retirés ; lève `CompteInvalide` hors motif)
  - `ecrire_atomique(chemin: Path, objet) -> None` (temporaire `.tmp-*` du même dossier, fsync, `os.replace` ; même
    procédé que `serveur.utilisateur.ecrire_json`, mais pour un chemin quelconque)
  - `@dataclass(frozen=True) class Compte: id, identifiant, nom, role, etat, racine, mot_de_passe: dict, change_le: str,
    doit_changer: bool` ; `Compte.public() -> dict` (tout sauf `mot_de_passe`)
  - `class RegistreComptes(donnees: Path, maintenant: Callable[[], datetime] | None = None)` :
    `existe() -> bool`, `lister() -> list[Compte]`, `lire(id_) -> Compte`, `par_identifiant(identifiant) -> Compte | None`,
    `creer(identifiant, nom, mot_de_passe, role="utilisateur", id_=None, doit_changer=True) -> Compte`,
    `modifier(id_, *, nom=None, etat=None) -> Compte`, `changer_mot_de_passe(id_, nouveau, doit_changer=False) -> Compte`,
    `supprimer(id_) -> None`
  - `journaliser_evenement(evenement: str, identifiant: str, appareil: str = "", maintenant=None) -> None`
- Fichier `registre.json` : `{"version": 1, "prochain_numero": int, "ids_retires": [..], "comptes": [{…}]}` ; ids des
  comptes non Directeur `c<numero>` (jamais réutilisés : `ids_retires` + compteur) ; `racine` = `"."` pour `defaut`,
  `"comptes/<id>"` pour les autres (relatif à `<données>`, le dossier n'est **pas** créé à l'étape 1).
- Règles : le registre n'est créé qu'à la première écriture (constructeur sans effet) ; un fichier illisible lève
  `ComptesIllisibles` et n'est jamais réécrit ; verrou `threading.Lock` autour de lecture-modification-écriture ;
  identifiants uniques ; un seul `admin` (le Directeur) ; `supprimer`/désactiver `defaut` lèvent `CompteInvalide`.
- Phrases exactes : « Mot de passe trop court : 12 caractères au moins. », « Mot de passe trop long : 128 caractères au
  plus. », « Mot de passe trop courant : choisissez-en un autre. », « Le mot de passe ne doit pas contenir
  l'identifiant. », « Identifiant invalide : 3 à 40 lettres minuscules, chiffres, points, tirets ou soulignés. »,
  « Cet identifiant est déjà pris. ».
- `mots_de_passe_courants.txt` : mots de passe de 12 caractères et plus tirés d'une liste publique sous licence libre
  (SecLists, MIT, « 10-million-password-list-top-100000 »), minuscules, sans doublon, avec en tête une ligne de
  provenance `# source : …` ; **le téléchargement demande l'accord du Directeur** ; sans accord, liste écrite à la main
  (au moins 50 entrées, dont celles du test). Lecture une fois, en `frozenset`, comparaison en minuscules.

- [ ] **Étape 1 : écrire les tests** (`tests/test_comptes.py`, mots de passe de test fabriqués par
  `"Essai-" + secrets.token_hex(8)`) :

```python
def test_hachage_scrypt_verifie_et_parametres_stockes(self):
    h = comptes.hacher_mot_de_passe(MDP)
    self.assertEqual((h["algo"], h["n"], h["r"], h["p"]), ("scrypt", 2**15, 8, 1))
    self.assertTrue(comptes.verifier_mot_de_passe(MDP, h))
    self.assertFalse(comptes.verifier_mot_de_passe(MDP + "x", h))
    self.assertNotIn(MDP, json.dumps(h))

def test_repli_pbkdf2_si_scrypt_absent(self):   # hashlib.scrypt remplacé par une fonction qui lève ValueError
    ...  # algo == "pbkdf2_sha256", iterations == 600000, vérification vraie

def test_identifiant_inconnu_hachage_factice(self):
    self.assertFalse(comptes.verifier_mot_de_passe(MDP, None))   # et hashlib.scrypt a bien été appelé une fois

def test_regles_du_mot_de_passe(self):
    for mdp, phrase in (("court", "Mot de passe trop court : 12 caractères au moins."),
                        ("a" * 129, "Mot de passe trop long : 128 caractères au plus."),
                        ("MotDePasse123", "Mot de passe trop courant : choisissez-en un autre."),
                        ("azertyuiop12", ...), ("123456789012", ...), ("password1234", ...),
                        ("xx-Maximus95380-yy", "Le mot de passe ne doit pas contenir l'identifiant.")):
        with self.assertRaises(comptes.MotDePasseRefuse) as e:
            comptes.valider_mot_de_passe(mdp, "maximus95380")
        self.assertEqual(str(e.exception), phrase)

def test_constructeur_sans_effet(self):          # aucun fichier ni dossier créé dans <données>
def test_creer_lire_par_identifiant_et_public_sans_empreinte(self):
def test_ids_jamais_reutilises(self):             # c1 créé, supprimé ; le suivant est c2
def test_identifiant_unique_et_normalise(self):  # " Jelly " -> "jelly" ; doublon -> "Cet identifiant est déjà pris."
def test_directeur_ni_supprimable_ni_desactivable(self):
def test_registre_illisible_jamais_ecrase(self):  # octets invalides : ComptesIllisibles, fichier intact octet pour octet
def test_ecriture_atomique_sans_temporaire_restant(self):
def test_journal_sans_mot_de_passe_ni_empreinte(self):   # stderr capturé : identifiant, heure de Paris, pas de MDP ni de sel
```

- [ ] **Étape 2 : lancer au serveur** `tests.test_comptes`. Attendu : FAIL (`ModuleNotFoundError: serveur.comptes`).
- [ ] **Étape 3 : implémenter `serveur/comptes.py`** et la liste des mots de passe courants selon les interfaces ci-dessus.
- [ ] **Étape 4 : lancer au serveur** `tests.test_comptes`. Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 2 : registre des comptes, hachage scrypt, règles des mots de passe`.

---

### Task 3: sessions

**Fichiers :**
- Créer : `serveur/sessions.py`, `tests/test_sessions.py`

**Interfaces :**
- Consomme : `comptes.ecrire_atomique`, `comptes.ComptesIllisibles`.
- Produit (dans `serveur/sessions.py`) :
  - `DUREE_JOURS = 90`, `ECRITURE_USAGE_S = 600` (le dernier usage n'est réécrit qu'après 10 minutes),
    `MAX_PAR_COMPTE = 20` (la plus ancienne tombe), `MAX_APPAREIL = 60`
  - `@dataclass(frozen=True) class Session: id: str, compte: str, appareil: str, creee: str, dernier_usage: str,
    expire: str` (id = `secrets.token_hex(8)`, sert à lister et révoquer ; jamais l'empreinte)
  - `nettoyer_appareil(brut: str) -> str` (caractères imprimables seulement, espaces réduits, 60 au plus, défaut
    « Appareil »)
  - `class Sessions(donnees: Path, maintenant=None)` : `ouvrir(compte: str, appareil: str) -> tuple[str, Session]` (jeton
    en clair rendu une seule fois), `resoudre(jeton: str) -> Session | None` (expiration glissante),
    `revoquer(id_session: str) -> bool`, `revoquer_compte(compte: str, sauf: str | None = None) -> int`,
    `lister(compte: str | None = None) -> list[Session]`
- Fichier `sessions.json` : `{"version": 1, "sessions": [{"empreinte": sha256 hex, "id", "compte", "appareil", "creee",
  "dernier_usage", "expire"}]}` ; sessions expirées purgées à chaque écriture ; constructeur sans effet ; verrou ;
  fichier illisible : `ComptesIllisibles`, jamais réécrit.

- [ ] **Étape 1 : écrire les tests**

```python
def test_jeton_256_bits_et_seule_l_empreinte_stockee(self):
    jeton, s = self.sessions.ouvrir("defaut", "Téléphone")
    self.assertGreaterEqual(len(base64.urlsafe_b64decode(jeton + "==")), 32)
    brut = (self.d / "comptes" / "sessions.json").read_text(encoding="utf-8")
    self.assertNotIn(jeton, brut)
    self.assertIn(hashlib.sha256(jeton.encode()).hexdigest(), brut)
    self.assertEqual(self.sessions.resoudre(jeton).compte, "defaut")

def test_expiration_glissante_90_jours(self):     # usage à J+80 prolonge ; 90 jours sans usage -> None
def test_dernier_usage_ecrit_au_plus_toutes_les_10_minutes(self):   # mtime inchangé à +5 min, changé à +11 min
def test_revoquer_compte_sauf_la_courante(self):
def test_vingt_sessions_au_plus_par_compte(self):
def test_jeton_inconnu_ou_vide(self):            # "", "x", jeton d'une session révoquée -> None
def test_connexions_paralleles_aucune_perdue(self):   # 20 fils ouvrent une session chacun : 20 résolubles
def test_fichier_illisible_jamais_ecrase(self):
def test_appareil_nettoye(self):                 # "a\nb\x00c" + "x"*500 -> "a b c…" (60 caractères au plus)
```

- [ ] **Étape 2 : lancer au serveur** `tests.test_sessions`. Attendu : FAIL (module absent).
- [ ] **Étape 3 : implémenter `serveur/sessions.py`.**
- [ ] **Étape 4 : lancer au serveur** `tests.test_sessions`. Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 3 : sessions opaques révocables`.

---

### Task 4: autorisation et résolution de la racine (intergiciel unique)

**Fichiers :**
- Créer : `serveur/autorisation.py`, `tests/test_http_comptes.py`
- Modifier : `serveur/http.py` (`creer_serveur`, `_autorise` remplacé, `_traiter`, `_routes` appelable sans instance)

**Interfaces :**
- Consomme : `RegistreComptes`, `Sessions`, `comptes.DIRECTEUR_ID`.
- Produit (dans `serveur/autorisation.py`) :
  - `@dataclass(frozen=True) class Identite: compte: str, identifiant: str | None, role: str, racine: Path | None,
    session: str | None, doit_changer: bool, via: str` (`via` ∈ `"session"`, `"jeton_service"`)
  - `racine_du_compte(compte: str, donnees: Path) -> Path | None` : `donnees` pour `defaut`, `None` pour tout autre
    compte à l'étape 1 (seul endroit à changer à l'étape 2)
  - `class Authentificateur(jeton_service: str, registre: RegistreComptes, sessions: Sessions, donnees: Path)` :
    `identifier(entete: str | None) -> Identite | None`. `Bearer <SERVICE_JETON>` (comparaison `hmac.compare_digest`)
    → `Identite("defaut", identifiant du registre ou DIRECTEUR_IDENTIFIANT, "admin", donnees, None, False,
    "jeton_service")` même si le registre est absent ou illisible ; sinon session résolue → compte lu ; compte inconnu,
    désactivé ou session absente → `None` ; registre ou sessions illisibles → lève `ComptesIllisibles`.
  - `ROUTES_COMPTE = (("GET", "/compte"), ("PUT", "/compte/mot-de-passe"), ("POST", "/deconnexion"))` : seules routes
    permises quand `doit_changer` est vrai ; préfixe d'administration `"/admin/"`.
- Produit (dans `serveur/http.py`) :
  - `creer_serveur(jeton, port, …, comptes=None, sessions=None, limiteur=None, mandataires=())` : signature actuelle
    inchangée pour les appels existants ; `comptes`/`sessions` par défaut construits sur `donnees` (sans effet).
  - `Gestionnaire._routes(None)` doit pouvoir être appelé sans instance (les lambdas ne touchent `self` qu'à l'appel) ;
    `serveur.table_routes: list[tuple[str, str]]` = `[(méthode, motif)]` de toutes les routes privées, exposé pour les
    tests.
  - Dans `_traiter`, après les routes publiques, **un seul** point : `self.identite = authentificateur.identifier(...)` ;
    `None` → `401 {"erreur": "jeton requis"}` (message inchangé, compatibilité) ; `ComptesIllisibles` → `503 {"erreur":
    "Comptes illisibles pour l'instant : réessayez dans un instant."}` ; `doit_changer` et route hors `ROUTES_COMPTE` →
    `403 {"erreur": "Changez d'abord votre mot de passe provisoire.", "code": "mot_de_passe_a_changer"}` ; route
    `/admin/…` et rôle non `admin` → `404 {"erreur": "introuvable"}` ; route de données et `identite.racine is None` →
    `409 {"erreur": "Votre radio n'est pas encore ouverte : elle le sera à la prochaine étape."}` ; sinon la route
    existante est servie **sans aucun changement de son code** (elle lit toujours `donnees`, égal à la racine du
    Directeur).

- [ ] **Étape 1 : écrire les tests** (`tests/test_http_comptes.py`, base sur le modèle de `tests/test_http_programmes.py`,
  jeton de service et mot de passe fabriqués par `secrets` ; registre préparé par `RegistreComptes.creer` :
  `maximus95380` id `defaut` rôle `admin`, `jelly` id `c1`)

```python
EXEMPLES = {   # motif de route -> chemin concret ; doit couvrir TOUTE la table
    r"/reglages": "/reglages", r"/programmes/([^/]+)": "/programmes/classiques",
    rf"/segments/({modemissions.MOTIF_ID})\.mp3": "/segments/essai-1.mp3", ...}

def test_toute_route_a_un_exemple(self):
    self.assertEqual({m for _, m in self.serveur.table_routes}, set(EXEMPLES))

def test_isolation_route_par_route_compte_sans_racine(self):
    avant = inventaire.inventorier(self.d)            # tâche 8 ; jusque-là, sha256 local du test
    for methode, motif in self.serveur.table_routes:
        code, corps = appeler(self.port, EXEMPLES[motif], methode, corps={} if methode in ("PUT", "POST") else None,
                              jeton=self.jeton_jelly)
        self.assertEqual(code, 409, (methode, motif, corps))
        self.assertNotIn("Maxime", json.dumps(corps))
    self.assertEqual(inventaire.inventorier(self.d), avant)

def test_jeton_de_service_vaut_le_directeur_meme_sans_registre(self):
def test_session_du_directeur_sert_comme_le_jeton(self):   # capturer(entete_auth=session) == instantane_comptes.json
def test_sans_jeton_ou_mauvais_jeton_401_jeton_requis(self):
def test_compte_desactive_401(self):
def test_doit_changer_bloque_tout_sauf_le_compte(self):   # GET /reglages 403 code mot_de_passe_a_changer ; GET /compte passe
def test_admin_404_pour_un_utilisateur(self):
def test_registre_illisible_503_mais_jeton_de_service_accepte(self):
def test_demarrage_sans_compte_ne_cree_rien(self):   # creer_serveur + GET /sante + GET /reglages (jeton) : pas de dossier comptes/
```

  `test_session_du_directeur_sert_comme_le_jeton` utilise `instantane_comptes.capturer(entete_auth=…)` avec une session
  ouverte directement par `Sessions.ouvrir("defaut", "essai")` sur le dossier de la capture (la route `/connexion` vient
  en tâche 5) ; l'inventaire comparé exclut `comptes/` (seul ajout permis).

- [ ] **Étape 2 : lancer au serveur** `tests.test_http_comptes tests.test_http`. Attendu : FAIL (module absent).
- [ ] **Étape 3 : implémenter `serveur/autorisation.py` et brancher `_traiter`** selon les interfaces.
- [ ] **Étape 4 : lancer au serveur** `tests.test_http_comptes tests.test_http tests.test_http_programmes
  tests.test_http_lots tests.test_instantane_comptes`. Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 4 : identité résolue en un seul endroit, jeton de service = Directeur`.

---

### Task 5: connexion, déconnexion, compte, changement de mot de passe

**Fichiers :**
- Modifier : `serveur/http.py`, `docs/api.md` (section « Comptes et connexion » + paragraphe d'en-tête sur
  l'authentification)
- Test : `tests/test_http_comptes.py`

**Interfaces :**
- Consomme : `Authentificateur`, `RegistreComptes`, `Sessions`, `comptes.verifier_mot_de_passe`,
  `comptes.valider_mot_de_passe`, `comptes.journaliser_evenement`, `sessions.nettoyer_appareil`.
- Produit (routes) :
  - `POST /connexion` (publique, corps ≤ 16 Ko) `{"identifiant", "mot_de_passe", "appareil"?}` →
    `200 {"jeton", "compte": Compte.public() sans racine, "expire_apres_jours": 90}` avec `Cache-Control: no-store` ;
    échec quel qu'il soit → `401 {"erreur": "Identifiant ou mot de passe incorrect."}` (identifiant inconnu : hachage
    factice) ; corps mal formé → 400.
  - `GET /compte` → `200 {"id", "identifiant", "nom", "role", "doit_changer", "via"}`.
  - `POST /deconnexion` → `200 {"deconnecte": true}` (session courante révoquée) ; par le jeton de service →
    `400 {"erreur": "Le jeton d'exploitation ne se déconnecte pas."}`.
  - `PUT /compte/mot-de-passe` `{"actuel", "nouveau"}` → `200 Compte.public()` ; `actuel` faux → `401 {"erreur":
    "Mot de passe actuel incorrect."}` (compte dans les tentatives de la tâche 9) ; règles → 400 avec la phrase de
    `MotDePasseRefuse` ; nouveau = actuel → `400 {"erreur": "Le nouveau mot de passe doit être différent de
    l'actuel."}` ; par le jeton de service → `400 {"erreur": "Connectez-vous avec votre identifiant pour changer le mot
    de passe."}` ; succès : `doit_changer` faux, toutes les autres sessions du compte révoquées.
  - Journal : `connexion réussie`, `connexion refusée` (identifiant tel que saisi, réduit à 40 caractères imprimables),
    `déconnexion`, `mot de passe changé`.

- [ ] **Étape 1 : écrire les tests**

```python
def test_connexion_rend_un_jeton_utilisable(self):
    code, r = appeler(self.port, "/connexion", "POST", {"identifiant": "maximus95380", "mot_de_passe": self.mdp,
                                                         "appareil": "Pixel"}, jeton=None)
    self.assertEqual(code, 200)
    self.assertEqual(r["compte"]["role"], "admin")
    self.assertNotIn("mot_de_passe", r["compte"])
    self.assertEqual(appeler(self.port, "/compte", jeton=r["jeton"])[1]["via"], "session")

def test_meme_message_inconnu_desactive_mauvais_mot_de_passe(self):   # trois fois 401, même corps
def test_deconnexion_revoque_la_session(self):        # puis GET /compte -> 401
def test_jeton_de_service_ne_se_deconnecte_pas(self):
def test_changement_impose_puis_libere(self):          # jelly doit_changer : 403 sur /reglages, PUT mdp, 409 ensuite (racine)
def test_changement_revoque_les_autres_sessions(self):
def test_regles_et_actuel_faux(self):
def test_appareil_nettoye_dans_le_journal(self):        # appareil "a\nconnexion réussie : x" : une seule ligne, 60 car.
def test_journal_sans_secret(self):                     # stderr de toute la classe : ni mot de passe, ni jeton, ni sha256 du jeton
```

- [ ] **Étape 2 : lancer au serveur** `tests.test_http_comptes`. Attendu : FAIL sur les nouveaux tests (404 introuvable).
- [ ] **Étape 3 : implémenter les quatre routes** (`/connexion` traitée avant l'identification dans `_traiter`, comme
  `/sante`) et documenter dans `docs/api.md`.
- [ ] **Étape 4 : lancer au serveur** `tests.test_http_comptes tests.test_http`. Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 5 : connexion, déconnexion, changement de mot de passe`.

---

### Task 6: administration des comptes (réservée au Directeur)

**Fichiers :**
- Modifier : `serveur/http.py`, `docs/api.md`
- Test : `tests/test_http_comptes.py`

**Interfaces :**
- Produit (routes, rôle `admin` exigé, sinon 404) :
  - `GET /admin/comptes` → `200 {"comptes": [Compte.public() + {"sessions": int}]}`
  - `POST /admin/comptes` `{"identifiant", "nom", "mot_de_passe_provisoire"}` → `201 Compte.public()` (rôle
    `utilisateur`, `doit_changer` vrai) ; 400 règles ; `409 {"erreur": "Cet identifiant est déjà pris."}`
  - `PUT /admin/comptes/<id>` `{"nom"?, "etat"?}` (`etat` ∈ `actif`, `desactive`) → `200 Compte.public()` ; désactiver
    révoque toutes ses sessions ; viser `defaut` pour désactiver → `400 {"erreur": "Le compte de l'administrateur ne se
    désactive pas."}`
  - `POST /admin/comptes/<id>/mot-de-passe` `{"mot_de_passe_provisoire"}` → `200 Compte.public()` (`doit_changer` vrai,
    toutes ses sessions révoquées)
  - `GET /admin/comptes/<id>/sessions` → `200 {"sessions": [{"id", "appareil", "creee", "dernier_usage", "expire"}]}`
  - `DELETE /admin/comptes/<id>/sessions` → `200 {"revoquees": int}` ; `DELETE /admin/comptes/<id>/sessions/<sid>` →
    `200 {"revoquees": 1}` ou 404
  - `DELETE /admin/comptes/<id>` → `200 {"supprime": "<id>"}` (entrée du registre et sessions ; aucun dossier de données
    touché à l'étape 1) ; `defaut` → `400 {"erreur": "Le compte de l'administrateur ne se supprime pas."}`
  - `<id>` hors motif `[a-z0-9][a-z0-9_-]{0,39}` ou inconnu → `404 {"erreur": "compte inconnu"}`
  - Journal : `compte créé`, `compte désactivé`, `compte réactivé`, `mot de passe réinitialisé`, `sessions révoquées`,
    `compte supprimé` (identifiant du compte visé et de l'administrateur).
- Les routes `/admin/…` entrent dans `table_routes` et dans `EXEMPLES` (le test d'isolation les couvre : 404 pour
  `jelly`).

- [ ] **Étape 1 : écrire les tests**

```python
def test_creation_puis_connexion_impose_le_changement(self):
def test_liste_sans_empreinte_ni_sel(self):          # json.dumps(réponse) ne contient ni "empreinte" ni "sel"
def test_desactivation_coupe_les_sessions_ouvertes(self):
def test_reinitialisation_coupe_les_sessions_et_impose_le_changement(self):
def test_directeur_ni_desactivable_ni_supprimable(self):
def test_utilisateur_recoit_404_sur_toute_route_admin(self):
def test_id_mal_forme_ou_inconnu_404(self):          # "../x", "C1", "zz9"
def test_jeton_de_service_administre(self):          # le jeton d'exploitation vaut le Directeur, donc admin
```

- [ ] **Étape 2 : lancer au serveur** `tests.test_http_comptes`. Attendu : FAIL sur les nouveaux tests.
- [ ] **Étape 3 : implémenter les routes** et documenter dans `docs/api.md`.
- [ ] **Étape 4 : lancer au serveur** `tests.test_http_comptes`. Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 6 : administration des comptes réservée au Directeur`.

---

### Task 7: création du compte du Directeur sur le serveur (amorçage et commande de secours)

**Fichiers :**
- Créer : `serveur/comptes_cli.py`, `tests/test_comptes_cli.py`
- Modifier : `serveur/app.py` (`main` : appel d'`amorcer_directeur` avant `creer_serveur` ; lecture de
  `SERVICE_MANDATAIRES` passée à `creer_serveur(mandataires=…)` pour la tâche 9) ; docstring des variables lues.

**Interfaces :**
- Produit (dans `serveur/comptes_cli.py`) :
  - `VARIABLE_MDP_DIRECTEUR = "COMPTE_DIRECTEUR_MOT_DE_PASSE"`
  - `amorcer_directeur(env: Mapping[str, str], donnees: Path) -> str` : si le registre n'a pas de compte `defaut` et
    que `env[VARIABLE_MDP_DIRECTEUR]` est non vide, crée `defaut` (identifiant `maximus95380`, nom « Maxime », rôle
    `admin`, `doit_changer` vrai) et rend `"créé"` ; compte déjà là : `"déjà présent"` (rien n'est écrit, la variable
    est ignorée) ; variable absente : `"absent"` ; mot de passe refusé par les règles : `"refusé : <phrase>"` (rien
    écrit) ; jamais d'exception vers `main` (registre illisible : `"registre illisible"`). `main` journalise
    `compte du Directeur : <résultat>` — jamais la valeur.
  - Commande `python -I -B -m serveur.comptes_cli creer --identifiant ID --nom NOM [--admin-directeur]
    [--depuis-env NOM_VARIABLE]` : mot de passe lu sur l'entrée standard (une ligne, sans écho, `getpass` si terminal)
    ou dans la variable d'environnement nommée ; **jamais en argument** ; codes de sortie 0 créé, 1 refusé, 2 arguments.
    `reinitialiser --identifiant ID [--depuis-env NOM]` (secours si le Directeur est enfermé dehors : nouveau mot de passe,
    `doit_changer` vrai, sessions révoquées). `lister` (identifiants, rôles, états ; aucune empreinte).
- Mode opératoire (dans la docstring et `docs/api.md`) : le Directeur pose le secret par
  `py -3.12 lancer.py service secrets COMPTE_DIRECTEUR_MOT_DE_PASSE --dossier "C:\Users\maxim\Downloads\Emission_Trajet"`
  (saisie au terminal, jamais dans un fichier versionné), redéploie ou redémarre ; après la première connexion (qui
  impose le changement), il retire le secret par la même commande (valeur vide). Secours :
  `sudo -n docker exec -i <conteneur du service> python -I -B -m serveur.comptes_cli reinitialiser --identifiant
  maximus95380` avec le mot de passe tapé sur l'entrée standard.

- [ ] **Étape 1 : écrire les tests**

```python
def test_amorcage_cree_le_directeur_une_seule_fois(self):
    env = {comptes_cli.VARIABLE_MDP_DIRECTEUR: self.mdp}
    self.assertEqual(comptes_cli.amorcer_directeur(env, self.d), "créé")
    c = RegistreComptes(self.d).lire("defaut")
    self.assertEqual((c.identifiant, c.role, c.doit_changer), ("maximus95380", "admin", True))
    octets = (self.d / "comptes" / "registre.json").read_bytes()
    self.assertEqual(comptes_cli.amorcer_directeur({comptes_cli.VARIABLE_MDP_DIRECTEUR: "Autre-" + self.mdp}, self.d),
                     "déjà présent")
    self.assertEqual((self.d / "comptes" / "registre.json").read_bytes(), octets)

def test_sans_variable_rien_n_est_cree(self):         # "absent", aucun dossier comptes/
def test_mot_de_passe_refuse_rien_n_est_cree(self):
def test_commande_lit_l_entree_standard(self):        # subprocess python -I -B -m serveur.comptes_cli creer … input=mdp
def test_commande_refuse_le_mot_de_passe_en_argument(self):   # aucune option --mot-de-passe : code 2
def test_commande_depuis_env(self):
def test_sortie_de_la_commande_sans_secret(self):     # stdout + stderr ne contiennent pas le mot de passe
def test_reinitialiser_revoque_et_impose(self):
```

- [ ] **Étape 2 : lancer au serveur** `tests.test_comptes_cli`. Attendu : FAIL (module absent).
- [ ] **Étape 3 : implémenter `serveur/comptes_cli.py`** et l'appel dans `serveur/app.py`.
- [ ] **Étape 4 : lancer au serveur** `tests.test_comptes_cli tests.test_http_comptes`. Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 7 : amorçage du compte du Directeur et commande de secours`.

---

### Task 8: inventaire d'empreintes et preuve de migration

**Fichiers :**
- Créer : `serveur/inventaire.py`, `tests/test_inventaire.py`
- Modifier : `tests/test_http_comptes.py` (remplacer le relevé local de la tâche 4 par `inventaire.inventorier`)

**Interfaces :**
- Produit (dans `serveur/inventaire.py`) :
  - `PERMIS_ETAPE_1 = ("comptes/registre.json", "comptes/sessions.json")`
  - `inventorier(racine: Path, exclure: tuple[str, ...] = ()) -> dict[str, dict]` → `{chemin relatif posix:
    {"sha256": hex, "taille": int}}` ; liens symboliques non suivis (notés `{"lien": cible}`) ; lecture par blocs de 1 Mo ;
    préfixes `exclure` ignorés.
  - `comparer(avant: dict, apres: dict, permis=PERMIS_ETAPE_1) -> dict` → `{"modifies": [...], "supprimes": [...],
    "ajoutes_permis": [...], "ajoutes_non_permis": [...], "conforme": bool}` (`conforme` = aucun modifié, aucun
    supprimé, aucun ajout non permis).
  - Commande `python -I -B -m serveur.inventaire releve <racine> <sortie.json>` (abaisse sa priorité par `os.nice(10)`
    au départ : FM_Stats reste prioritaire) et `comparer <avant.json> <apres.json> [--ignorer-recents-depuis ISO]` :
    résumé en français, code 0 si conforme, 1 sinon. `--ignorer-recents-depuis` sert au contrôle sur les données vivantes
    (tâche 13) : les fichiers modifiés **et** dont la date de modification du relevé « après » est postérieure à
    l'instant donné sont listés à part, « activité normale du service », sans rendre la comparaison non conforme ; le
    relevé enregistre donc aussi `mtime` (ISO, UTC).

- [ ] **Étape 1 : écrire les tests**

```python
def test_migration_complete_ne_touche_aucun_fichier_existant(self):
    instantane_comptes.preparer_donnees(self.d)
    passer_les_routes_de_lecture(self.d)                 # point fixe de la reprise (jeton de service)
    avant = inventaire.inventorier(self.d)
    comptes_cli.amorcer_directeur({comptes_cli.VARIABLE_MDP_DIRECTEUR: self.mdp}, self.d)
    # serveur neuf : connexion, changement imposé, GET de toutes les ROUTES_LECTURE par la session, déconnexion,
    # mêmes GET par le jeton de service
    ...
    res = inventaire.comparer(avant, inventaire.inventorier(self.d))
    self.assertTrue(res["conforme"], res)
    self.assertEqual(sorted(res["ajoutes_permis"]), list(inventaire.PERMIS_ETAPE_1))

def test_modification_suppression_ajout_detectes(self):
def test_liens_non_suivis(self):
def test_commande_releve_et_comparer_codes_de_sortie(self):
def test_recents_mis_a_part(self):
```

- [ ] **Étape 2 : lancer au serveur** `tests.test_inventaire`. Attendu : FAIL (module absent).
- [ ] **Étape 3 : implémenter `serveur/inventaire.py`.**
- [ ] **Étape 4 : lancer au serveur** `tests.test_inventaire tests.test_http_comptes tests.test_instantane_comptes`.
  Attendu : OK.
- [ ] **Étape 5 : commit** `Comptes, tâche 8 : inventaire d'empreintes et preuve de migration`.

---

### Task 9: limitation des tentatives

**Fichiers :**
- Créer : `serveur/tentatives.py`, `tests/test_tentatives.py`
- Modifier : `serveur/http.py` (`/connexion`, `PUT /compte/mot-de-passe`), `serveur/app.py` (déjà : `SERVICE_MANDATAIRES`),
  `docs/api.md`

**Interfaces :**
- Produit (dans `serveur/tentatives.py`) :
  - `SEUIL_DELAI = 5`, `SEUIL_BLOCAGE = 20`, `BLOCAGE_S = 900`, `DELAI_MAX_S = 60`, `OUBLI_S = 900` (compteur remis à zéro
    après 15 minutes sans échec), `MAX_CLES = 10000`
  - `class Limiteur(maintenant: Callable[[], float] = time.monotonic)` : `attente(identifiant: str, adresse: str) -> int`
    (secondes à attendre avant un nouvel essai, 0 si permis ; la plus grande des deux clés), `echec(identifiant, adresse)`,
    `reussite(identifiant, adresse)` (remet la clé de l'identifiant à zéro, pas celle de l'adresse). Délai après le
    n-ième échec (n > 5) : `min(2 ** (n - 5), 60)` s ; à 20 échecs : 900 s. Mémoire bornée (purge des clés oubliées, puis
    des plus anciennes).
  - `adresse_client(adresse_socket: str, x_forwarded_for: str | None, mandataires: tuple[str, ...]) -> str` : dernière
    entrée de `X-Forwarded-For` seulement si `adresse_socket` est dans `mandataires`.
- Comportement HTTP : avant toute vérification de mot de passe, `attente > 0` → `429 {"erreur": "Trop de tentatives :
  réessayez dans N minute(s).", "retry_apres_s": N}` + `Retry-After` (aucun hachage calculé) ; échec → `echec` ; réussite
  → `reussite`. Le limiteur est en mémoire : un redémarrage le remet à zéro (accepté, écrit dans `docs/api.md`).
  `SERVICE_MANDATAIRES` : adresses séparées par des virgules, vide par défaut.

- [ ] **Étape 1 : écrire les tests**

```python
def test_cinq_echecs_libres_puis_delai_croissant(self):
    for _ in range(5):
        self.assertEqual(self.l.attente("maximus95380", "1.2.3.4"), 0); self.l.echec("maximus95380", "1.2.3.4")
    self.l.echec("maximus95380", "1.2.3.4")
    self.assertEqual(self.l.attente("maximus95380", "1.2.3.4"), 2)

def test_blocage_quinze_minutes_apres_vingt(self):
def test_par_adresse_meme_avec_identifiants_varies(self):
def test_reussite_remet_l_identifiant_a_zero(self):
def test_oubli_apres_quinze_minutes_sans_echec(self):
def test_memoire_bornee(self):
def test_x_forwarded_for_ignore_sans_mandataire_declare(self):
def test_adresse_du_mandataire_declare(self):
def test_http_429_sans_hachage(self):          # hashlib.scrypt espionné : aucun appel une fois bloqué ; Retry-After présent
def test_http_mauvais_actuel_compte_comme_echec(self):   # PUT /compte/mot-de-passe
```

- [ ] **Étape 2 : lancer au serveur** `tests.test_tentatives`. Attendu : FAIL (module absent).
- [ ] **Étape 3 : implémenter `serveur/tentatives.py`** et le branchement HTTP.
- [ ] **Étape 4 : lancer au serveur** `tests.test_tentatives tests.test_http_comptes`, puis la **suite complète**
  (`python -m unittest discover`). Attendu : OK, hors l'erreur préexistante connue.
- [ ] **Étape 5 : commit** `Comptes, tâche 9 : limitation des tentatives de connexion`.

---

### Task 10: application — client, état de connexion, session refusée

**Fichiers :**
- Modifier : `lib/api/client_api.dart`, `lib/api/erreurs.dart`, `lib/etat/connexion.dart`, `lib/app.dart`
- Créer : `test/api/comptes_api_test.dart`, `test/etat/connexion_comptes_test.dart`

**Interfaces :**
- `ClientApi` (ajouts) :
  - champ `void Function()? surNonAutorise;` appelé par `_envoyer` sur un 401 d'une requête authentifiée, avant de lever
  - `Future<Map<String, dynamic>> connecter(String identifiant, String motDePasse, String appareil)` (non authentifiée)
  - `Future<Map<String, dynamic>> compte()`, `Future<void> deconnecter()`,
    `Future<Map<String, dynamic>> changerMotDePasse(String actuel, String nouveau)`
  - administration : `Future<List<Map<String, dynamic>>> comptes()`, `Future<Map<String, dynamic>> creerCompte(String
    identifiant, String nom, String provisoire)`, `Future<Map<String, dynamic>> modifierCompte(String id, {String? nom,
    String? etat})`, `Future<Map<String, dynamic>> reinitialiserMotDePasse(String id, String provisoire)`,
    `Future<List<Map<String, dynamic>>> sessionsCompte(String id)`, `Future<int> revoquerSessions(String id)`,
    `Future<void> supprimerCompte(String id)`
- `ErreurService.depuisStatut(401)` : le texte du service s'il y en a un, sinon « Session expirée : reconnectez-vous. »
  (remplace « Jeton refusé » ; mettre à jour les tests qui l'attendent). 403 avec texte : le texte.
- `ConnexionEtat` (ajouts ; clé de stockage sécurisé `jeton` **inchangée**, préférences `identifiant` et `compte` (JSON)) :
  - `String identifiant`, `Map<String, dynamic>? compte`, `String? messageConnexion`
  - `bool get estAdmin` (`compte?['role'] == 'admin'`), `bool get doitChanger`, `bool get viaJetonService`
  - `Future<void> ouvrirSession(String adresse, String identifiant, String jeton, Map<String, dynamic> compte)`
  - `Future<void> majCompte(Map<String, dynamic> compte)`
  - `Future<void> fermerSession({String? message})` : efface `jeton` et `compte`, garde `adresse` et `identifiant`
  - `void sessionRefusee()` → `fermerSession(message: 'Session expirée : reconnectez-vous.')`
  - `charger()` : relit aussi `identifiant` et `compte` ; `oublier()` inchangé (efface tout)
- `AppEmission` : `fabriqueClient` pose `surNonAutorise = connexion.sessionRefusee` sur chaque client créé ; au premier
  affichage de la coque avec un jeton mais sans `compte` (ancien jeton), un `GET /compte` remplit `compte`.

- [ ] **Étape 1 : écrire les tests** (`MockClient`, sur le modèle de `test/widget_test.dart`)

```dart
test('connecter : POST /connexion sans en-tête Authorization', () async { ... });
test('401 authentifié : surNonAutorise appelé, ErreurService levée', () async { ... });
test('401 de /connexion : texte du service, surNonAutorise non appelé', () async { ... });
test('routes admin : méthodes et chemins exacts', () async { ... });   // GET/POST/PUT/DELETE /admin/comptes…
test('ouvrirSession puis fermerSession : identifiant et adresse gardés', () async { ... });
test('ancien jeton : reste connecté, admin, via jeton_service', () async { ... });   // GET /compte -> via jeton_service
test('401 sur une route quelconque : retour à la connexion', (t) async { ... });     // widget : Coque -> ConnexionEcran, message visible
```

- [ ] **Étape 2 : lancer au serveur**
  `flutter_serveur.sh "flutter pub get >/dev/null && flutter test test/api/comptes_api_test.dart test/etat/connexion_comptes_test.dart"`.
  Attendu : FAIL (méthodes absentes).
- [ ] **Étape 3 : implémenter** selon les interfaces.
- [ ] **Étape 4 : relancer au serveur** les deux fichiers plus `test/widget_test.dart test/etat/etat_test.dart`.
  Attendu : `All tests passed!`
- [ ] **Étape 5 : commit** `Comptes, tâche 10 : client et état de session`.

---

### Task 11: application — écran de connexion, changement de mot de passe, déconnexion

**Fichiers :**
- Modifier : `lib/ecrans/connexion_ecran.dart`, `lib/app.dart`, `lib/ecrans/parametres_ecran.dart`,
  `lib/services/garde_lecture.dart`, `lib/etat/likes_session.dart`, `test/widget_test.dart`
- Créer : `lib/ecrans/mot_de_passe_ecran.dart`, `lib/etat/fin_de_session.dart`, `test/ecrans/mot_de_passe_test.dart`

**Interfaces :**
- `ConnexionEcran` : champs « Adresse du service », « Identifiant » (préremplis depuis `ConnexionEtat`), « Mot de passe »
  (masqué, œil « Afficher le mot de passe »), « Nom de cet appareil » (défaut « Téléphone ») ; bouton « Se connecter » ;
  ordre des appels : `GET /sante` puis `POST /connexion` ; succès → `ouvrirSession` ; `messageConnexion` affiché en tête
  s'il existe. Champs vides : « Renseignez l'adresse, l'identifiant et le mot de passe. »
- `MotDePasseEcran({required bool impose})` : champs « Mot de passe actuel », « Nouveau mot de passe », « Confirmer » ;
  rappel des règles (« 12 caractères au moins, sans votre identifiant ») ; confirmation différente : « Les deux mots de
  passe ne correspondent pas. » ; succès → `majCompte`, message « Mot de passe changé. » ; `impose` : pas de retour
  possible, bouton « Se déconnecter » à la place.
- `AppEmission.home` : non configurée → `ConnexionEcran` ; configurée et `doitChanger` → `MotDePasseEcran(impose: true)` ;
  sinon `Coque`.
- `ParametresEcran` : section « Mon compte » (sous-titre : nom et identifiant, ou « Jeton d'exploitation » si
  `viaJetonService`) avec « Changer le mot de passe » (masqué si `viaJetonService`), « Se connecter avec mon
  identifiant » (si `viaJetonService` : `fermerSession()`), « Se déconnecter » (confirmation « Se déconnecter de ce
  téléphone ? » ; `POST /deconnexion` tenté, puis `terminerSession(etat)` même si le service est injoignable).
- `lib/etat/fin_de_session.dart` : `Future<void> terminerSession(EtatApp etat, {String? message})` = `GardeLecture.instance
  .arreterTout()`, `LikesSession.instance.vider()`, `Pochettes.instance.vider()`, puis `etat.connexion.fermerSession`.
  `GardeLecture.arreterTout()` : appelle l'arrêt du propriétaire courant s'il y en a un et remet `infoCourante` et
  `positionCourante` à null. `LikesSession.vider()` : vide `_aimes` et `_retires`, notifie.

- [ ] **Étape 1 : écrire les tests** (`test/widget_test.dart` réécrit pour la connexion par identifiant ;
  `test/ecrans/mot_de_passe_test.dart`)

```dart
testWidgets('connexion réussie : /sante puis /connexion, la coque apparaît', ...);
testWidgets('mauvais mot de passe : message du service, pas de coque', ...);   // « Identifiant ou mot de passe incorrect. »
testWidgets('429 : message « Trop de tentatives… » affiché', ...);
testWidgets('doit_changer : écran imposé, pas de coque, puis coque après changement', ...);
testWidgets('confirmation différente : message, aucun appel', ...);
testWidgets('se déconnecter : POST /deconnexion, lecture arrêtée, retour connexion avec identifiant prérempli', ...);
testWidgets('déconnexion hors ligne : session fermée quand même', ...);
testWidgets('jeton d’exploitation : pas de « Changer le mot de passe », « Se connecter avec mon identifiant » présent', ...);
```

- [ ] **Étape 2 : lancer au serveur** `flutter test test/widget_test.dart test/ecrans/mot_de_passe_test.dart`.
  Attendu : FAIL.
- [ ] **Étape 3 : implémenter** les écrans et la fin de session.
- [ ] **Étape 4 : relancer au serveur** ces fichiers plus `test/ecrans/coque_test.dart test/ecrans/reglages_test.dart`.
  Attendu : `All tests passed!`
- [ ] **Étape 5 : commit** `Comptes, tâche 11 : connexion par identifiant, changement de mot de passe, déconnexion`.

---

### Task 12: application — administration des comptes dans la roue crantée

**Fichiers :**
- Créer : `lib/ecrans/comptes_admin_ecran.dart`, `test/ecrans/comptes_admin_test.dart`
- Modifier : `lib/ecrans/parametres_ecran.dart`

**Interfaces :**
- `ParametresEcran` : entrée « Comptes » (icône `Icons.group_outlined`, sous-titre « Créer, désactiver, réinitialiser »)
  visible **seulement** si `connexion.estAdmin`.
- `ComptesAdminEcran` : liste (nom, identifiant, rôle, état, nombre de sessions) ; bouton « Nouveau compte » (identifiant,
  nom, mot de passe provisoire — champ masqué, bouton « Proposer » qui remplit 16 caractères tirés par
  `Random.secure()`, jamais conservé après fermeture) ; par compte non administrateur : « Désactiver » / « Réactiver »,
  « Réinitialiser le mot de passe », « Sessions ouvertes » (liste, « Tout révoquer »), « Supprimer » (confirmation :
  « Supprimer le compte <nom> ? Ses sessions seront fermées. ») ; le compte administrateur n'offre que « Sessions
  ouvertes ». Erreurs du service affichées telles quelles (phrases françaises du service). Rappel affiché sous la liste :
  « L'administrateur peut techniquement lire toutes les données du serveur : dites-le aux personnes invitées. »

- [ ] **Étape 1 : écrire les tests**

```dart
testWidgets('entrée Comptes absente pour un utilisateur, présente pour le Directeur', ...);
testWidgets('création : POST /admin/comptes avec le provisoire, liste rafraîchie', ...);
testWidgets('identifiant déjà pris : message du service', ...);
testWidgets('désactiver puis réactiver : PUT /admin/comptes/c1 etat', ...);
testWidgets('réinitialiser : POST …/mot-de-passe', ...);
testWidgets('sessions : liste puis Tout révoquer', ...);
testWidgets('supprimer avec confirmation ; compte administrateur sans Supprimer ni Désactiver', ...);
```

- [ ] **Étape 2 : lancer au serveur** `flutter test test/ecrans/comptes_admin_test.dart`. Attendu : FAIL.
- [ ] **Étape 3 : implémenter** l'écran et l'entrée.
- [ ] **Étape 4 : relancer au serveur** la suite Flutter complète (`flutter analyze && flutter test`). Attendu : aucune
  erreur d'analyse, `All tests passed!`
- [ ] **Étape 5 : commit** `Comptes, tâche 12 : administration des comptes dans l'application`.

---

### Task 13: recette de bout en bout avec les vraies données (réécrite après la revue finale de Fable)

Autorisations permanentes du Directeur : déployer le service, relancer, fusionner une PR de ce dépôt aux tests verts.
Tout ce qui n'est pas fait ci-dessous est écrit « non fait » dans le compte rendu ; l'étape n'est pas « terminée » sans
cette recette. Ce que fait le Directeur lui-même est marqué **[Directeur]**.

- [ ] **Étape 0 : garde-fous avant tout.** Sauvegarde du volume de données (archive datée ; taille et espace disque libre
  vérifiés pour les deux copies de l'étape 1) ; image actuelle du service gardée (retour arrière : redéployer l'ancienne
  image ; l'ancien APK et le jeton `lancer.py service jeton` restent à portée) ; vérifier qu'aucune préparation
  d'émission ne tourne (Générations) ; déployer entre deux segments (jamais autour de 17:00 heure de Paris ni pendant la
  nuit de génération).
- [ ] **Étape 1 : preuve sur une copie des vraies données.** Copie du volume dans deux dossiers jetables A et B.
  Avec le code `afe004b` (worktree) : `python -m tests.instantane_comptes --donnees <A> --sortie avant.json`. Avec la
  branche `comptes` sur B : relevé `python -m serveur.inventaire releve <B> inv_avant.json`, amorçage avec un mot de
  passe provisoire tiré au hasard (jamais affiché), connexion, changement imposé, puis
  `python -m tests.instantane_comptes --donnees <B> --sortie apres.json` (jeton de service **et** session) et relevé
  `inv_apres.json`. Attendu : `avant.json` = `apres.json` à l'octet ; `comparer inv_avant.json inv_apres.json` → code 0,
  seuls `comptes/registre.json` et `comptes/sessions.json` ajoutés. Copies effacées. `tests.test_lots_genres` vert.
  (Le relevé « avant » du volume vivant n'est PAS faisable avec l'ancienne image : elle n'a pas `inventaire.py` et son
  système de fichiers est en lecture seule ; la preuve se fait sur la copie, et sur le vivant par comparaison des
  réponses des routes de lecture avant/après le déploiement.)
- [ ] **Étape 2 : déploiement.** **[Directeur]** pose `COMPTE_DIRECTEUR_MOT_DE_PASSE`
  (`py -3.12 lancer.py service secrets …`, saisie au terminal, jamais dans un fichier ; le secret étant déclaré, la
  plateforme refuse tout déploiement tant qu'il n'est pas posé, une valeur vide étant acceptée). Enregistrer les réponses
  des routes de lecture avec le jeton de service (avant). Déploiement
  (`py -3.12 lancer.py service deployer --dossier "C:\Users\maxim\Downloads\Emission_Trajet"`) ; journal
  (`lancer.py service journal`, `--lignes` au plus 200) : « compte du Directeur : créé » ; mêmes routes (après) : à
  l'octet près pour tout ce qui ne dépend pas de l'heure. **Avant** que le téléphone quitte l'ancien jeton : valider
  `POST /connexion` en production avec un compte d'essai créé par le jeton de service (changement imposé, 409 sur les
  routes de données), puis le supprimer. Vérifier l'adresse réelle que voit le service derrière le mandataire
  (poser `MANDATAIRES_DE_CONFIANCE` si toutes les connexions ont la même adresse) et que `/ecoute` marche toujours.
- [ ] **Étape 3 : téléphone du Directeur.** APK de la branche `comptes` construit au serveur, adresse en https ;
  **[Directeur]** autorise l'installation ; l'application reste connectée avec l'ancien jeton ; « Se connecter avec mon
  identifiant » (annuler : la session par jeton reste intacte) ; connexion `maximus95380` ; **[Directeur]** choisit son
  mot de passe définitif au changement imposé (et change tout mot de passe déjà communiqué en conversation) ; retrouve
  Programmes, Émissions, Playlists, Générations, voix, charte à l'identique ; la lecture d'un titre continue ; après un
  redéploiement, la session survit.
- [ ] **Étape 4 : sécurité réelle.** Mot de passe courant refusé au changement ; six mauvais mots de passe → délai
  affiché ; déconnexion puis ancien jeton de session refusé (401), y compris depuis un écran ouvert pendant une lecture ;
  compte d'essai créé par l'administration de l'application, connexion sur le même téléphone → changement imposé, puis
  « Votre radio n'est pas encore ouverte… » ; suppression du compte d'essai ; retour arrière du téléphone vers l'ancien
  jeton testé ; secours `comptes_cli reinitialiser` dans le conteneur éprouvé ; le journal du service (pas seulement
  celui de la plateforme, qui masque les secrets) ne contient ni mot de passe, ni jeton, ni empreinte (recherche des
  valeurs connues de l'essai). **[Directeur]** retire le secret (valeur vide) puis redéploie.
- [ ] **Étape 5 : une nuit de génération réelle** se déroule comme avant (Générations, alertes, heure de fin comparées à
  la nuit précédente ; FM_Stats non ralenti) ; vérifier aussi la Carte Blanche du 2026-12-11 et la préparation de 17:00.
- [ ] **Étape 6 : compte rendu** au Directeur (heure de Paris) : ce qui est fait, ce qui est « non fait », points pour
  l'étape 2 ; PR des deux dépôts (signaler le fichier sans rapport `docs/superpowers/plans/2026-12-08-recherche-web-emissions.md`
  entré dans le commit bf4c864), fusion aux tests verts selon l'autorisation permanente.

---

## Auto-relecture (faite)

- **Couverture de la spec, étape 1** : registre et hachage (T2), sessions et révocations (T3, T5, T6), publiques/privées
  et 404 sans révéler (T4, T6), `SERVICE_JETON` = Directeur (T4), règles des mots de passe et changement imposé (T2, T5),
  création par route admin et par commande sans argument en clair (T6, T7), tentatives (T9), journal sans secret (T2,
  T5, T6, T13), migration sans réécriture et inventaire (T4, T8, T13), instantanés routes + consignes (T1, `test_lots_genres`),
  écran de connexion, changement de mot de passe, administration (T10–T12), recette (T13). Volontairement hors étape 1 :
  consommation par compte et réglages globaux dans l'administration (dépendent de `cout.jsonl` par compte, étape 2) ;
  « Changer de compte » se fait par « Se déconnecter » puis connexion (vidage des caches de lecture inclus, clés Spotify
  par compte à l'étape 2).
- **Écart assumé avec la spec** : la spec prévoit la création par une commande qui lit l'entrée standard ; la demande du
  Directeur pour ce plan est une variable d'environnement : les deux existent (amorçage par secret du service, commande
  de secours par entrée standard ou variable nommée), jamais en argument.
- **Cohérence des noms** : `Identite`, `racine_du_compte`, `Authentificateur.identifier`, `Sessions.ouvrir/resoudre/
  revoquer/revoquer_compte/lister`, `RegistreComptes.creer/lire/par_identifiant/modifier/changer_mot_de_passe/supprimer`,
  `amorcer_directeur`, `inventorier/comparer`, `Limiteur.attente/echec/reussite`, `ConnexionEtat.ouvrirSession/
  fermerSession/sessionRefusee/majCompte`, `terminerSession` : mêmes noms dans toutes les tâches.
