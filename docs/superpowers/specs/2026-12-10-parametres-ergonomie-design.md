# Émission du trajet — ergonomie des paramètres (tâche 13, conception)

Date : 2026-12-10. Projet : application Flutter `Emission_Trajet_APK`, branche `comptes-2` (tâches 8 à 12 comprises),
service `Emission_Trajet`, branche `comptes-2`. Plan : `docs/superpowers/plans/2026-12-09-comptes-utilisateurs-etape-2.md`,
tâche 13. Maquette : `2026-12-10-parametres-ergonomie-maquette.html` (même dossier).

**Statut : conception à valider par le Directeur sur la maquette. Aucun code avant son accord.**

Demande du Directeur : « On reverra l'UX des paramètres : la liste à la Prévert n'est pas claire et risque de mauvais
paramétrage. »

---

## 1. Objectifs et non-objectifs

### Objectifs

1. Remplacer la page « Paramètres » actuelle (quatre entrées sans ordre : Programmes, Réglages, Mes voix, Comptes) et la
   page « Réglages » (six cartes empilées) par **peu de rubriques claires**, chacune avec une phrase qui dit ce qu'on y
   règle.
2. Montrer d'abord les **réglages courants** ; ranger les réglages rares ou techniques sous un repli **« Avancé »**.
3. Pour chaque réglage : une phrase qui dit **ce que ça change**, la **valeur recommandée** (pastille « Recommandé » ou
   mention « Recommandé : … »), et une pastille « Modifié » quand la valeur s'en écarte.
4. **Valeurs dangereuses protégées** : boîte de confirmation qui écrit la conséquence ; jamais d'enregistrement
   automatique d'une valeur à risque (aujourd'hui l'interrupteur « actif » d'un programme et « Écritures en parallèle »
   s'enregistrent au premier appui, sans rien demander).
5. **Validation à l'enregistrement** avec un message en français, phrase complète (jamais de code brut).
6. Bouton **« Rétablir les valeurs recommandées »** par rubrique, qui montre la liste de ce qu'il va changer avant
   d'agir, et qui ne touche **jamais** ni aux comptes, ni aux liaisons Spotify, ni aux contenus (programmes, voix créées,
   sources enfants, genres).
7. **Aucun réglage perdu** : chaque réglage de l'inventaire ci-dessous se retrouve à sa nouvelle place ; un test
   d'inventaire échoue si l'un manque.

### Non-objectifs

- Ne change aucune donnée enregistrée, aucune clé de stockage, aucune route du service (la refonte est un réordonnancement
  de l'interface ; voir § 8).
- Ne touche pas l'assistant de premier paramétrage (`assistant_ecran.dart`) ni l'écran de connexion.
- Ne crée pas de nouveau réglage du service. Les réglages du service qui ne sont pas atteignables aujourd'hui dans
  l'application (annexe A) restent hors de l'application tant que le Directeur ne l'a pas demandé (question n° 1).
- Ne refait pas le formulaire d'un programme (déjà en étapes courtes, tâche « administration des programmes ») : il
  garde ses étapes ; seule son entrée change de place.
- Hors étape 2 (inchangé) : playlist partagée, playlist pour enfants partagée, accent anglais.

---

## 2. Ce qui existe aujourd'hui (relevé du code)

Navigation actuelle (`lib/ecrans/parametres_ecran.dart`, roue crantée de la barre du haut, `coque.dart`) :

```
Paramètres
├─ Mon compte (nom · identifiant), Changer le mot de passe, Se déconnecter / Se connecter avec mon identifiant
├─ Programmes  ── cartes Émissions / Playlists (interrupteur actif), « Créer la playlist enfants », section Voix
│                 (Mes voix, Créer une voix, Voix du catalogue, Voix des autres émissions) ; chaque carte ouvre le
│                 formulaire en étapes (Identité et horaire, Musique, Genres ou Enfants, Contenus et ton, Voix)
├─ Réglages    ── cartes : Rendu des voix (9 curseurs/choix + phrase d'essai + Enregistrer), Préparation (heure),
│                 Lecture (5 réglages du téléphone), Spotify (lien « Régler Spotify »), Mes genres, Connexion
├─ Mes voix
└─ Comptes (administrateur seul)
```

Défauts constatés :

- Les voix sont à **trois endroits** (Réglages > Rendu des voix, Paramètres > Mes voix, Programmes > section Voix).
- « Réglages » mélange le rendu technique des voix (millisecondes de silence), l'heure de la préparation (risque :
  émission pas prête), les réglages du téléphone et la connexion au service (risque : téléphone déconnecté).
- Deux réglages dangereux s'enregistrent sans confirmation : interrupteur **actif** d'un programme (arrête la
  préparation) et **Écritures en parallèle** (mémoire du serveur, FM_Stats prioritaire).
- « Lecture en arrière-plan » est enregistré (`lecture_arriere_plan`) mais **lu nulle part** dans `lib/` : l'interrupteur
  ne fait rien (question n° 2).
- Les réglages « Lecture » sont communs au téléphone (clés non préfixées par compte) : sur un téléphone partagé par deux
  comptes, ils sont partagés. Ce n'est pas changé ici (relevé pour mémoire).

---

## 3. Inventaire exhaustif

**75 lignes** (72 réglages ou commandes, 2 affichages, 1 contrôle du lecteur) atteignables aujourd'hui dans
l'application (hors écran de connexion et assistant, voir annexe B), plus **21 réglages du service non atteignables**
dans l'application (annexe A). Chaque ligne vient du code ;
les incertitudes sont signalées par « (?) ».

Légende. **Qui** : *Tous* = tout compte connecté (chacun ses données) ; *Admin* = Directeur (`estAdmin`) ; *Téléphone*
= stocké sur le téléphone, commun à tous les comptes de ce téléphone. **Risque** : *Faible* (goût), *Moyen* (peut gêner
l'écoute ou faire perdre un réglage fait à la main), *Élevé* (coût, arrêt de génération, suppression, filtre enfants,
perte d'accès). **Av.** : sous « Avancé » dans la proposition.

### 3.1 Mon compte (`parametres_ecran.dart`, `reglages_ecran.dart` > Connexion)

| N° | Libellé affiché | Où aujourd'hui | Clé / route | Type | Défaut | Recommandé | Risque | Qui | Rubrique proposée | Av. |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Mon compte (nom · identifiant) | Paramètres | `GET /compte` | affichage | — | — | — | Tous | Mon compte | non |
| 2 | Changer le mot de passe | Paramètres | `PUT /compte/mot-de-passe` | écran | — | — | Moyen | Tous (sauf jeton d'exploitation) | Mon compte | non |
| 3 | Se connecter avec mon identifiant | Paramètres (compte inconnu ou jeton d'exploitation) | `POST /connexion` | écran | — | — | Faible | Tous | Mon compte | non |
| 4 | Se déconnecter | Paramètres | `POST /deconnexion` ; confirmation existante « Se déconnecter de ce téléphone ? » | action | — | — | Moyen | Tous | Mon compte | non |
| 5 | Adresse du service + Jeton (« Changer ») | Réglages > Connexion | prefs `adresse`, stockage sécurisé `jeton` | texte + secret | adresse saisie à la connexion | inchangée | Élevé (perte d'accès) | Tous (?) — voir question n° 4 | Mon compte | **oui** |
| 6 | Oublier ce téléphone | Réglages > Connexion | efface `adresse`, `identifiant`, `compte`, `jeton` ; confirmation existante | action | — | — | Élevé | Tous | Mon compte | **oui** |

### 3.2 Spotify (`comptes_spotify_ecran.dart`, `spotify_section.dart`) — stockage sécurisé, préfixé par compte (`compte.<id>.…`, Directeur sans préfixe)

| N° | Libellé affiché | Où aujourd'hui | Clé / route | Type | Défaut | Recommandé | Risque | Qui | Rubrique proposée | Av. |
|---|---|---|---|---|---|---|---|---|---|---|
| 7 | Ajouter un compte | Réglages > Régler Spotify | PKCE ; `spotify_comptes` | action | — | — | Faible | Tous | Spotify | non |
| 8 | Utiliser celui-ci (compte de lecture) | idem, carte du compte | `spotify_compte_actif` | choix | le premier lié | — | Moyen | Tous | Spotify | non |
| 9 | Ce compte alimente mes goûts | idem, carte du compte | champ du compte dans `spotify_comptes` | case | coché pour le principal (?) | principal coché | Moyen | Tous | Spotify | non |
| 10 | Relier de nouveau | idem (compte « à relier ») | `spotify_rafraichissement`, `spotify_portees` | action | — | — | Faible | Tous | Spotify | non |
| 11 | Retirer | idem ; confirmation existante « Retirer le compte … ? » | `spotify_comptes` | action | — | — | Élevé | Tous | Spotify | non |
| 12 | Mettre à jour (envoi du profil de goûts) | idem > Goûts et liaison | `PUT /gouts` ; `spotify_envoi` (date) | action | — | — | Faible | Tous | Spotify | non |
| 13 | Relier Spotify / Délier | idem > Goûts et liaison (seulement sans compte listé) | `spotify_rafraichissement` | action | — | — | Moyen | Tous | Spotify | non |
| 14 | Client ID Spotify | idem > Goûts et liaison > « Avancé » | `spotify_client_id` (vide = celui de la radio) | texte | vide | **vide** | Élevé (liaison impossible) | Tous | Spotify | **oui** |
| 15 | Lancer les morceaux automatiquement | Réglages > Lecture | prefs `morceaux_automatiques` | interrupteur | activé | activé | Faible | Téléphone | Spotify | non |

Informations sans réglage gardées telles quelles dans l'encart Spotify : « Lecteur utilisé », « Bon à savoir »
(Premium), « Compte non autorisé : que faire ? », journal de synchronisation.

### 3.3 Écoute sur ce téléphone (`reglages_ecran.dart` > Lecture, `reglages_locaux.dart`) — `SharedPreferences`, non préfixé

| N° | Libellé affiché | Où aujourd'hui | Clé / route | Type | Défaut | Recommandé | Risque | Qui | Rubrique proposée | Av. |
|---|---|---|---|---|---|---|---|---|---|---|
| 16 | Vitesse de lecture | Réglages > Lecture | `vitesse_lecture` (0,80 à 2,00, pas 0,05) | curseur | 1,00 | 1,00 | Faible | Téléphone | Écoute | non |
| 17 | Saut avant / arrière | Réglages > Lecture | `saut_secondes` (5 à 60 s, pas 5) | curseur | 15 s | 15 s | Faible | Téléphone | Écoute | non |
| 18 | Reprendre automatiquement le segment | Réglages > Lecture | `reprendre_segment` | interrupteur | activé | activé | Faible | Téléphone | Écoute | non |
| 19 | Lecture en arrière-plan | Réglages > Lecture | `lecture_arriere_plan` — **lu nulle part** | interrupteur | activé | activé | — | Téléphone | Écoute (ou retiré, question n° 2) | **oui** |
| 20 | Vitesse (écran Émissions, pendant l'écoute) | Émissions > lecteur | valeur de l'écoute en cours, part de `vitesse_lecture`, non enregistrée | curseur | `vitesse_lecture` | — | Faible | Téléphone | reste dans le lecteur (pas un paramètre) | — |

### 3.4 Voix (`reglages_ecran.dart` > Rendu des voix, `reglages_voix.dart`, `mes_voix_ecran.dart`, `creer_voix_ecran.dart`, `equipes_voix_ecran.dart`, `programmes_ecran.dart` > Voix)

Rendu des voix : `GET/PUT /charte` du compte (relue juste avant l'écriture ; seules ces clés changent). Prend effet à la
préparation suivante.

| N° | Libellé affiché | Où aujourd'hui | Clé / route | Type | Défaut | Recommandé | Risque | Qui | Rubrique proposée | Av. |
|---|---|---|---|---|---|---|---|---|---|---|
| 21 | Vitesse des voix Qwen3 | Réglages > Rendu des voix | `voix.qwen3.vitesse` (0,80 à 1,50) | curseur | 1,00 | 1,00 | Faible | Tous | Voix | non |
| 22 | Interruptions entre voix | idem | `voix.dialogue.interruptions` (Aucune, Rares, Fréquentes) | choix | Rares | Rares | Faible | Tous | Voix | non |
| 23 | Silence entre deux répliques du même locuteur | idem | `voix.dialogue.silence_ms` (0 à 2000) | curseur | 150 ms | 150 ms | Faible | Tous | Voix | **oui** |
| 24 | Silence au changement de locuteur | idem | `voix.dialogue.silence_changement_ms` (0 à 2000) | curseur | 120 ms | 120 ms | Faible | Tous | Voix | **oui** |
| 25 | Chevauchement après une réplique coupée | idem | `voix.dialogue.chevauchement_coupure_ms` (0 à 1000) | curseur | 250 ms | 250 ms | Faible | Tous | Voix | **oui** |
| 26 | Fondu de la réplique coupée | idem | `voix.dialogue.fondu_coupure_ms` (0 à 500) | curseur | 120 ms | 120 ms | Faible | Tous | Voix | **oui** |
| 27 | Réactions courtes mixées sur la réplique | idem | `voix.dialogue.reaction_courte` | interrupteur | activé | activé | Faible | Tous | Voix | **oui** |
| 28 | Décalage de la réaction | idem | `voix.dialogue.reaction_decalage_ms` (0 à 2000) | curseur | 400 ms | 400 ms | Faible | Tous | Voix | **oui** |
| 29 | Niveau de la réaction | idem | `voix.dialogue.reaction_niveau` (0 à 1) | curseur | 0,70 | 0,70 | Faible | Tous | Voix | **oui** |
| 30 | Phrase d'essai des profils | idem | `voix.profils.phrase_essai` (300 car. ; vide = phrase par défaut) | texte | vide | vide | Faible | Tous | Voix | **oui** |
| 31 | Mes voix (liste, propriétaire, émissions qui l'utilisent) | Paramètres > Mes voix ; Programmes > Voix | `GET /voix/profils` | écran | — | — | — | Tous | Voix | non |
| 32 | Créer une voix (Nom, Préréglage / Importer / Enregistrer 8 à 30 s, « J'ai l'accord de la personne… ») | Mes voix (+) ; Programmes > Voix ; étape Voix d'une émission | `POST /voix/profils` | écran | — | — | Moyen | Tous | Voix | non |
| 33 | Propriétaire (mémorisé pour la création suivante) | Créer une voix | prefs `proprietaire_voix` | texte | `moi` si vide | — | Faible | Téléphone | Voix | non |
| 34 | Brouillon : Écouter l'essai, Sauvegarder cette voix, Refuser (confirmation existante) | Mes voix > brouillon | `POST /voix/profils/<id>/essai`, `/valider`, `/refuser` | actions | — | — | Moyen | Tous | Voix | non |
| 35 | Supprimer une voix (confirmation existante, cite les émissions touchées) | Mes voix > menu | `DELETE /voix/profils/<id>` | action | — | — | Élevé | Tous | Voix | non |
| 36 | Voix du catalogue (écoute) | Programmes > Voix | `GET /voix/catalogue`, `POST /voix/echantillon` | écran | — | — | — | Tous | Voix | non |
| 37 | Voix des autres émissions (par profil sans programme, ex. Week-end nuit) | Programmes > Voix | `GET/PUT /voix/equipes/<profil>` | choix par intervenant | voix par défaut du rang | — | Moyen | Tous | Voix | non |

### 3.5 Émissions et playlists (`programmes_ecran.dart`, `programme_formulaire.dart`, `genres_pastilles.dart`, `reglages_ecran.dart` > Préparation et Mes genres, `genres_section.dart`)

Programme : `GET /programmes`, `PUT /programmes/<id>` (date d'effet rendue par le service ; « ne touche jamais ce qui est
déjà préparé »). Les défauts d'un programme viennent du service (« selon le programme »).

| N° | Libellé affiché | Où aujourd'hui | Clé / route | Type | Défaut | Recommandé | Risque | Qui | Rubrique proposée | Av. |
|---|---|---|---|---|---|---|---|---|---|---|
| 38 | Interrupteur actif d'un programme | Programmes > carte | `PUT /programmes/<id>/actif` — **sans confirmation** | interrupteur | selon le programme | — | **Élevé** (arrêt de génération) | Tous | Émissions et playlists | non |
| 39 | Nom | formulaire > Identité et horaire | `nom` (peut être verrouillé « Arrive à l'étape 2 ») | texte | — | — | Faible | Tous | Émissions et playlists | non |
| 40 | Jours (+ En semaine / Le week-end / Tous les jours) | idem | `jours` | choix multiple | selon le programme | — | Élevé si vide (« ne sera jamais diffusé ») | Tous | Émissions et playlists | non |
| 41 | Horaire : Début et Fin (émission) / Prête à (playlist) | idem | `debut`, `fin` / `disponible` | heures | selon le programme | — | Moyen | Tous | Émissions et playlists | non |
| 42 | Durée visée | idem | `duree_cible_s` (5 min à 6 h, pas 5 min) | curseur | selon le programme | ≤ plage horaire | Moyen (avertissement si > plage) | Tous | Émissions et playlists | non |
| 43 | D'où vient la musique ? (Mes likes / Selon mes goûts / Une thématique) | formulaire > Musique (playlist) | `origine` | choix | selon le programme | — | Faible | Tous | Émissions et playlists | non |
| 44 | Thématique : La même chaque jour / Une nouvelle chaque jour | idem | `thematique.mode` | choix | selon le programme | — | Faible | Tous | Émissions et playlists | non |
| 45 | Thème (par exemple : voyages en train) | idem (mode fixe) | `thematique.texte` | texte | — | — | Faible | Tous | Émissions et playlists | non |
| 46 | Des titres liés entre eux | idem | `lien` | interrupteur | selon le programme | — | Faible | Tous | Émissions et playlists | non |
| 47 | Nombre de thèmes par génération (Au moins / Au plus, 1 à 5) | idem | `themes_min`, `themes_max` | compteurs | fixe 1–1 ; par jour 1–3 | défaut du mode | Moyen (coût d'écriture) | Tous | Émissions et playlists | **oui** |
| 48 | Part de musique | formulaire > Musique | `part_musique` (émission 0–75 %, playlist 75–100 %) | curseur | selon le programme | — | Faible | Tous | Émissions et playlists | non |
| 49 | S'adresser à l'auditeur (Vouvoiement / Tutoiement) | formulaire > Musique (playlist) ou Contenus et ton (émission) | `adresse` | choix | Vouvoiement | — | Faible | Tous | Émissions et playlists | non |
| 50 | Genres voulus / refusés et leur part | formulaire > Genres | `genres_voulus`, `genres_refuses` ; `GET /genres/catalogue` | pastilles + curseurs | aucun | — | Faible | Tous | Émissions et playlists | non |
| 51 | Contenus (bientôt pris en compte) | formulaire > Contenus et ton | `contenus` (pas encore utilisés par la fabrication) | choix multiple | — | — | — | Tous | Émissions et playlists | non |
| 52 | Ton | idem | `ton` | texte | selon le programme | — | Faible | Tous | Émissions et playlists | non |
| 53 | Nombre d'intervenants | formulaire > Voix | `nb_voix` (1 à `limites.nb_voix_max`) | choix | selon le programme | — | Faible | Tous | Émissions et playlists | non |
| 54 | Voix de chaque intervenant (+ écoute, Créer une voix) | formulaire > Voix | `voix[]` | choix | voix par défaut du rang | — | Faible | Tous | Émissions et playlists | non |
| 55 | Heure de début de la préparation | Réglages > Préparation | `PUT /reglages` `preparation.heure_debut` — **sans confirmation** | heure | 00:00 | **00:00** | **Élevé** (avant midi : le jour même ; midi ou après : la veille au soir ; trop tard = émission pas prête) | Tous | Émissions et playlists | **oui** |
| 56 | Mes genres : poids de chaque genre | Réglages > Mes genres | `PUT /gouts/genres` | curseurs | déduits des goûts | — | Faible | Tous | Émissions et playlists | non |
| 57 | Mes genres : Retirer ce genre | idem | idem | action | — | — | Faible | Tous | Émissions et playlists | non |
| 58 | Mes genres : Ajouter un genre | idem | idem | texte | — | — | Faible | Tous | Émissions et playlists | non |
| 59 | Enregistrer mes genres | idem | `PUT /gouts/genres` | action | — | — | Faible | Tous | Émissions et playlists | non |
| 60 | Relancer l'analyse | idem | `POST /gouts/genres/analyser` (limité par le service) — **sans confirmation** alors que le texte dit « remplace les poids que vous avez réglés » | action | — | — | Moyen | Tous | Émissions et playlists | **oui** |
| 61 | Créer la playlist enfants | Programmes | `POST /enfants` | action | — | — | Faible | Tous | Enfants | non |

### 3.6 Enfants (`enfants_ecran.dart`, étape « Enfants » du formulaire) — `GET/PUT /enfants`, `POST/DELETE /enfants/sources`

| N° | Libellé affiché | Où aujourd'hui | Clé / route | Type | Défaut | Recommandé | Risque | Qui | Rubrique proposée | Av. |
|---|---|---|---|---|---|---|---|---|---|---|
| 62 | Exclure les titres explicites | Playlist enfants > Filtre ; confirmation existante à la désactivation | `filtre_explicite` | interrupteur | activé | **activé** | **Élevé** | Tous | Enfants | non |
| 63 | Prénom de l'enfant | Playlist enfants | `prenom` | texte | vide | — | Faible | Tous | Enfants | non |
| 64 | Voix qui raconte | Playlist enfants > Voix | `voix` | choix | (?) défaut du service | — | Faible | Tous | Enfants | non |
| 65 | Hauteur (demi-tons) | idem | `hauteur` (−4 à +6) | curseur | (?) défaut du service | — | Faible | Tous | Enfants | non |
| 66 | Ajouter une playlist ou un album (Lien Spotify ; Histoires / Chansons) | Playlist enfants > Sources | `POST /enfants/sources` | écran | — | — | Moyen | Tous | Enfants | non |
| 67 | Cocher / décocher une source (confirmation existante pour un album non vérifié) | idem | `PUT /enfants` | case | vérifiés cochés d'office | vérifiés seulement | Élevé (album non vérifié) | Tous | Enfants | non |
| 68 | Retirer une source ajoutée (confirmation existante) | idem | `DELETE /enfants/sources/<id>` | action | — | — | Moyen | Tous | Enfants | non |

### 3.7 Administration (`comptes_admin_ecran.dart`) — fermé à tout autre compte

| N° | Libellé affiché | Où aujourd'hui | Clé / route | Type | Défaut | Recommandé | Risque | Qui | Rubrique proposée | Av. |
|---|---|---|---|---|---|---|---|---|---|---|
| 69 | Nouveau compte (Identifiant, Nom, Mot de passe provisoire) + « Dernière étape pour … » (Spotify) | Comptes | `POST /admin/comptes` | écran | — | — | Moyen | Admin | Administration | non |
| 70 | Désactiver / Réactiver (confirmation existante pour désactiver) | Comptes > menu | `PUT /admin/comptes/<id>` | action | actif | — | Élevé | Admin | Administration | non |
| 71 | Réinitialiser le mot de passe | Comptes > menu | `POST /admin/comptes/<id>/mot-de-passe` | écran | — | — | Moyen | Admin | Administration | non |
| 72 | Sessions ouvertes (révoquer, tout révoquer) | Comptes > menu | `GET/DELETE /admin/comptes/<id>/sessions…` | écran | — | — | Moyen | Admin | Administration | non |
| 73 | Supprimer (confirmation existante) | Comptes > menu | `DELETE /admin/comptes/<id>` | action | — | — | Élevé | Admin | Administration | non |
| 74 | Écritures en parallèle (1 / 2) | Comptes > Réglages communs | `PUT /admin/reglages-globaux` `textes_paralleles` — **sans confirmation** | choix | 1 | **1** (2 seulement après la mesure de la tâche 11) | **Élevé** (mémoire du serveur, FM_Stats) | Admin | Administration | **oui** |
| 75 | Consommation du mois par compte (« 3,20 $ ce mois, 41 appels ») | Comptes, sous chaque compte | `GET /admin/consommation` | affichage | — | — | — | Admin | Coûts | non |

Décompte : **75 lignes**, dont 2 affichages (n° 1 et n° 75) et 1 contrôle du lecteur qui n'est pas un paramètre
(n° 20), soit **72 réglages ou commandes** dans les paramètres. Le test d'inventaire porte sur les 75 lignes (la n° 20
est cherchée dans le lecteur, où elle reste).

---

## 4. Structure proposée

### 4.1 Accueil « Paramètres »

Un champ « Rechercher un réglage » (facultatif, question n° 5), puis une carte par rubrique avec une phrase et un
résumé de l'état :

| Rubrique | Phrase sous le titre | Résumé affiché (exemple) | Visible par |
|---|---|---|---|
| **Mon compte** | Nom, mot de passe, déconnexion. | « Maxime · maxime » | Tous |
| **Spotify** | Comptes Spotify, compte de lecture et goûts. | « Compte de lecture : Maxime » / « Aucun compte Spotify lié. » | Tous |
| **Écoute** | Vitesse, sauts et reprise sur ce téléphone. | « Vitesse 1,00 · saut 15 s » | Tous |
| **Voix** | Mes voix, voix du catalogue et rendu des dialogues. | « 3 voix · rendu recommandé » | Tous |
| **Émissions et playlists** | Horaires, musique, genres et voix de chaque programme. | « 4 programmes, 3 actifs » | Tous |
| **Enfants** | Playlist enfants : filtre, prénom, voix, sources. | « Filtre explicite activé » / « Pas encore créée » | Tous |
| **Coûts** | Consommation du mois. | « 12,40 $ ce mois » | Admin (question n° 1) |
| **Administration** | Comptes, sessions et réglages communs à toutes les radios. | « 2 comptes » | Admin |

Écart à la liste du Directeur : une rubrique **Écoute** est ajoutée (les réglages du téléphone n'ont leur place ni dans
Spotify ni dans les programmes) ; le lien « Lancer les morceaux automatiquement » reste dans Spotify car il dépend du
compte Premium. « Coûts » n'a aujourd'hui **rien de modifiable** dans l'application (les réglages de coût du service sont
communs, changés par l'administrateur seul, et ne sont pas exposés : annexe A).

### 4.2 Page d'une rubrique

```
┌ Titre de la rubrique ───────────────────────── ┐
│ Phrase : ce qu'on règle ici, quand ça prend effet│
│                                                  │
│ Réglage courant                       [Modifié]  │
│ Phrase : ce que ça change.                       │
│ ── contrôle ──             Recommandé : 1,00     │
│ …                                                │
│ ▸ Avancé  (n réglages, dont 1 modifié)           │  repli fermé par défaut ; ouvert d'office
│                                                  │  si un réglage avancé est modifié
│ [Rétablir les valeurs recommandées]              │  seulement si la rubrique en a
└──────────────────────────────────────────────────┘
```

Contenu par rubrique (numéros de l'inventaire) :

- **Mon compte** : 1, 2, 3/4. *Avancé* : « Connexion au service » 5, 6.
- **Spotify** : l'écran « Spotify » actuel (tâche 12) devient la page de la rubrique sans changement de fond : 7 à 13,
  15 ; *Avancé* : 14 (déjà replié). Ajout : « Rétablir » absent (rien de recommandable sans toucher aux liaisons).
- **Écoute** : 16, 17, 18, 15 en lien vers Spotify ; *Avancé* : 19 (si gardé). Enregistrement immédiat (rien de
  dangereux). « Rétablir » : 16, 17, 18, 19.
- **Voix** : 31 (liste), 32, 33, 34, 35, 36, 37 ; « Rendu des dialogues » : 21, 22 visibles ; *Avancé* : 23 à 30.
  Bouton « Enregistrer » du rendu inchangé (un seul envoi `PUT /charte`). « Rétablir » : 21 à 30.
- **Émissions et playlists** : la liste des programmes actuelle (38, puis formulaire 39 à 54 inchangé) ; « Mes genres »
  56 à 59 ; *Avancé* : 55 (heure de début de la préparation), 60 (relancer l'analyse) ; le compteur de thèmes 47 reste
  dans l'étape Musique du formulaire mais sous un repli « Avancé » de cette étape. « Rétablir » : 55 seulement.
- **Enfants** : si la playlist enfants existe, l'écran « Playlist enfants » actuel (62 à 68) ; sinon la tuile 61. Pas de
  « Rétablir » (le filtre explicite est déjà au recommandé par défaut, et le reste est du contenu).
- **Coûts** (admin) : 75, déplacé depuis la liste des comptes (qui garde aussi la ligne, pour ne rien perdre).
- **Administration** (admin) : 69 à 73 ; *Avancé* : « Réglages communs à toutes les radios » 74.

Le formulaire d'un programme et l'écran Enfants s'ouvrent aussi depuis leur rubrique ; aucun lien existant n'est
retiré : « Régler Spotify » (bouton des erreurs Spotify) ouvre toujours la rubrique Spotify ; « Genres voulus ou refusés
par programme » mène à Émissions et playlists.

### 4.3 Recherche (si retenue)

Filtre local sur le catalogue des réglages (§ 7) : libellé, phrase et quelques mots voisins (« silence », « pause »,
« vitesse », « explicite », « Client ID »). Un résultat ouvre la rubrique, déplie « Avancé » si besoin et fait défiler
jusqu'au réglage. Les réglages réservés à l'administrateur n'apparaissent jamais pour un autre compte. Aucun appel au
service.

---

## 5. Valeurs dangereuses : règles de confirmation

Règle générale : **une valeur à risque n'est jamais enregistrée par le simple déplacement d'un contrôle**. Le contrôle
change d'abord l'affichage ; l'enregistrement passe par une boîte qui écrit la conséquence, avec « Annuler » (par défaut)
et un bouton nommé par l'action (jamais « OK »). Annuler remet la valeur précédente à l'écran.

| N° | Quand demander | Titre | Texte (conséquence écrite) | Bouton |
|---|---|---|---|---|
| 38 | passage à « inactif » | Arrêter « <nom> » ? | « <nom> ne sera plus préparée à partir du <jour>. Ce qui est déjà prêt reste disponible. Vous pourrez la réactiver ici. » | Arrêter |
| 40 | enregistrement avec aucun jour | — (refus) | « Choisissez au moins un jour : sans jour, ce programme ne sera jamais diffusé. » (validation, pas de confirmation) | — |
| 42 | enregistrement avec durée > plage | Durée plus longue que la plage ? | reprend l'avertissement actuel « La durée visée (…) dépasse la plage … » + « La fin de l'émission sera coupée. » | Enregistrer quand même |
| 55 | toute nouvelle heure ≠ 00:00 | Changer l'heure de préparation ? | « La préparation commencera à <hh:mm> <le jour même / la veille au soir>. Si elle commence après le début de votre première émission (<hh:mm>), celle-ci ne sera pas prête à l'heure. » | Changer l'heure |
| 60 | toujours | Relancer l'analyse des genres ? | « Les poids que vous avez réglés à la main seront remplacés par ceux déduits de vos goûts. » | Relancer |
| 62 | désactivation (existant) | Garder les titres explicites ? | texte actuel inchangé | Désactiver le filtre |
| 67 | cocher un album non vérifié (existant) | Cocher un album non vérifié ? | texte actuel inchangé | Cocher |
| 14 | enregistrement d'un Client ID non vide | Utiliser un autre Client ID ? | « Avec un Client ID faux ou non déclaré chez Spotify, aucun compte ne pourra se relier. Laissez vide pour utiliser celui de la radio. » | Utiliser ce Client ID |
| 5 | « Changer » la connexion | Changer la connexion au service ? | « Si l'adresse ou le jeton est faux, ce téléphone ne pourra plus joindre la radio jusqu'à ce que vous les corrigiez. » | Changer |
| 74 | passage de 1 à 2 | Deux écritures en parallèle ? | « Deux radios pourront écrire en même temps : le serveur utilisera plus de mémoire et FM_Stats pourrait ralentir. À ne choisir qu'après la mesure de la mémoire (tâche 11). » | Passer à 2 |
| 4, 6, 11, 35, 34 (Refuser), 68, 70, 73 | existants | inchangés | inchangés | inchangés |

Valeurs inhabituelles (pas dangereuses) : un message d'information sous le contrôle, sans boîte — rendu des voix hors
de ces bornes : vitesse < 0,90 ou > 1,30, silence > 800 ms, chevauchement > 600 ms (« Valeur inhabituelle : les
dialogues risquent de sembler lents / hachés. ») Seuils proposés, ajustables par le Directeur sur écoute.

Validation à l'enregistrement : les bornes actuelles restent (elles sont dans les contrôles et dans `ReglagesVoix`) ; tout
refus du service (400) s'affiche avec son message en français, la saisie reste à l'écran (comportement actuel du
formulaire de programme, étendu aux autres rubriques).

---

## 6. Valeurs recommandées et « Rétablir les valeurs recommandées »

### 6.1 Table des valeurs recommandées

Recommandé = défaut actuel du code, sauf mention.

| N° | Réglage | Recommandé | Source |
|---|---|---|---|
| 14 | Client ID Spotify | vide (celui de la radio) | `spotify_section.dart` |
| 15 | Lancer les morceaux automatiquement | activé | `reglages_locaux.dart` |
| 16 | Vitesse de lecture | 1,00 | idem |
| 17 | Saut avant / arrière | 15 s | idem |
| 18 | Reprendre automatiquement le segment | activé | idem |
| 19 | Lecture en arrière-plan | activé (sans effet aujourd'hui) | idem |
| 21 | Vitesse des voix Qwen3 | 1,00 | `ReglagesVoix.defautVitesseQwen3` |
| 22 | Interruptions entre voix | Rares | `defautInterruptions` |
| 23 | Silence entre deux répliques du même locuteur | 150 ms | `defautSilenceMs` |
| 24 | Silence au changement de locuteur | 120 ms | `defautSilenceChangementMs` |
| 25 | Chevauchement après une réplique coupée | 250 ms | `defautChevauchementCoupureMs` |
| 26 | Fondu de la réplique coupée | 120 ms | `defautFonduCoupureMs` |
| 27 | Réactions courtes mixées sur la réplique | activé | `ReglagesVoix` |
| 28 | Décalage de la réaction | 400 ms | `defautReactionDecalageMs` |
| 29 | Niveau de la réaction | 0,70 | `defautReactionNiveau` |
| 30 | Phrase d'essai des profils | vide (phrase par défaut) | `ReglagesVoix` |
| 47 | Nombre de thèmes | fixe : 1 à 1 ; par jour : 1 à 3 | `Programme.themesParDefaut` |
| 55 | Heure de début de la préparation | 00:00 | `HEURE_DEBUT_PREPARATION_DEFAUT` (service) |
| 62 | Exclure les titres explicites | activé | texte de l'écran (« Recommandé pour les enfants ») |
| 74 | Écritures en parallèle | 1 | `REGLAGES_GLOBAUX_DEFAUT` + contrainte du plan |

### 6.2 Fonctionnement de « Rétablir »

- Un bouton par rubrique qui a des réglages rétablissables : **Écoute** (16 à 19), **Voix** (21 à 30), **Émissions et
  playlists** (55 seulement). Pas de bouton global « tout rétablir ».
- Appui : boîte « Rétablir les valeurs recommandées ? » qui **liste chaque réglage qui va changer** (« Silence au
  changement de locuteur : 300 ms → 120 ms »). Rien à changer : « Tout est déjà aux valeurs recommandées. » et aucune
  écriture. Si la liste contient un réglage dangereux (55), sa conséquence est écrite dans la même boîte (une seule
  confirmation).
- Écriture **ciblée**, comme aujourd'hui : relecture de la charte (ou des réglages) juste avant, remplacement des seules
  clés listées, un seul `PUT`. Les réglages du téléphone passent par `ReglagesLocaux`.
- **N'utilise jamais `POST /profil/reinitialiser`** : cette route supprime toute la surcharge du compte (réglages et
  charte entiers, donc aussi les équipes de voix, l'habillage, l'heure de préparation) et laisse le compte sans réglages
  enregistrés (`GET /reglages` → 404 : plus rien n'est préparé).
- **Ne touche jamais** : comptes, mots de passe, sessions, connexion au service (adresse, jeton), comptes Spotify,
  compte de lecture, case « alimente mes goûts », Client ID, profil de goûts, genres (poids et liste), programmes (contenu
  et interrupteur actif), voix créées et équipes de voix, playlist enfants (filtre, prénom, voix, sources), réglages
  communs de l'administration (74), réglages de coût du service, point de reprise de lecture.

---

## 7. Approches envisagées

### A. Catalogue des réglages + rubriques (recommandée)

Un fichier `lib/parametres/catalogue_reglages.dart` décrit chaque ligne de l'inventaire : identifiant stable
(`ecoute.vitesse_lecture`…), libellé, phrase, rubrique, avancé ou non, recommandé, risque, visibilité (tous / admin),
clé de stockage ou route, clé de widget (`Key`) qui le porte. Les écrans restent écrits à la main (on réutilise les
widgets existants : `GenresSection`, `SpotifySection`, écran Spotify, formulaire, écran Enfants, administration) ; le
catalogue ne sert qu'à la **navigation, aux pastilles « Recommandé / Modifié », à « Rétablir », à la recherche et au
test d'inventaire**.

- Pour : une seule source de vérité pour le test « aucun réglage perdu » ; « Rétablir » et la recherche tombent du
  catalogue ; les écrans récents (Spotify, Enfants, programmes) ne sont pas réécrits.
- Contre : il faut tenir le catalogue à jour (le test d'inventaire l'impose) ; travail moyen (estimation : 6 à 8 tâches).

### B. Réordonner l'écran « Réglages » actuel sans catalogue

Sections repliables et un repli « Avancé » dans l'écran existant, rubriques en simples titres.

- Pour : le moins de code.
- Contre : la liste reste longue (c'est la critique du Directeur) ; pas de base pour « Rétablir », la recherche ni le
  test d'inventaire (il faudrait une liste à part, qui dériverait).

### C. Écrans de réglages générés depuis un schéma servi par le service

Le service décrit ses réglages (bornes, défauts, libellés) ; l'application les dessine.

- Pour : réglages du service exposables sans nouvelle version de l'APK.
- Contre : gros chantier côté service et application ; les écrans riches (Spotify, Enfants, formulaire) ne s'y prêtent
  pas ; risque de régression sur l'isolation des comptes ; hors du temps de l'étape 2.

**Recommandation : A.**

---

## 8. Migration : aucun réglage perdu

- **Aucune clé renommée** : `SharedPreferences` (`vitesse_lecture`, `saut_secondes`, `reprendre_segment`,
  `lecture_arriere_plan`, `morceaux_automatiques`, `reprise_lot`, `reprise_serie`, `proprietaire_voix`, `adresse`,
  `identifiant`, `compte`, `spotify_envoi` préfixée par compte, cache des pochettes), stockage sécurisé (`jeton`,
  `spotify_client_id`, `spotify_rafraichissement`, `spotify_portees`, `spotify_comptes`, `spotify_compte_actif`, préfixés
  `compte.<id>.` hors Directeur), routes du service. Aucune migration de données n'est donc nécessaire ; une valeur
  enregistrée avant la mise à jour est relue telle quelle.
- **Clés de widgets gardées** (`vitesse-qwen3`, `interruptions`, `silence`, `heure-debut`, `vitesse-lecture`, `saut`,
  `reprise`, `arriere-plan`, `morceaux-auto`, `lien-spotify`, `champ-client-id-spotify`, `textes-paralleles`,
  `enfants-explicite`…) : les tests actuels (`reglages_test.dart`, `comptes_spotify_ecran_test.dart`,
  `comptes_admin_test.dart`, `coque_test.dart`, `session_securite_test.dart`) continuent de les trouver, après navigation
  dans la nouvelle rubrique.
- **Test d'inventaire** `test/ecrans/inventaire_reglages_test.dart` :
  1. une liste figée des 75 identifiants de l'inventaire (copiée de ce document, jamais générée depuis le catalogue)
     doit être incluse dans le catalogue — un réglage retiré du catalogue fait échouer le test ;
  2. pour chaque entrée, le test ouvre « Paramètres », va dans sa rubrique (déplie « Avancé » si besoin), avec un client
     factice et le bon rôle, et trouve son widget par sa `Key` — un réglage retiré d'un écran fait échouer le test ;
  3. un compte non administrateur ne voit aucune entrée « Admin » (ni dans les rubriques ni dans la recherche) ;
  4. chaque clé lue par `ReglagesLocaux.charger` figure dans le catalogue (un nouveau réglage du téléphone sans entrée
     fait échouer le test) ;
  5. « Rétablir » : avec un stockage et un client espions, aucune écriture hors des clés rétablissables (§ 6.2), aucun
     appel à `/profil/reinitialiser`.
- Tests widget par rubrique (confirmations du § 5 : annuler remet la valeur, aucune requête envoyée ; confirmer envoie
  une seule requête).
- Tests au serveur seulement (`flutter_serveur.sh`), APK compilée avec `--dart-define=HOTE_RETOUR=…` ; recette sur le
  téléphone du Directeur avec ses vraies données (tâche 11) avant de dire « terminé ».

---

## 9. Laissé au constructeur (après accord)

- Plan d'implémentation détaillé (étape 3 de la tâche 13), découpé par rubrique.
- Phrases exactes sous chaque réglage (celles de la maquette servent de base), mots voisins de la recherche.
- Lecture du résumé de chaque carte d'accueil sans appel lent (valeurs déjà connues, sinon « … »).
- Ordre exact des éléments dans « Voix » (liste des voix avant ou après le rendu).
- Le sort de la ligne 19 et de la rubrique « Coûts » selon les réponses du Directeur.
- Confirmer par lecture du service les défauts marqués « (?) » (n° 9, 64, 65).

---

## 10. Questions au Directeur

1. **Coûts** : faut-il rendre réglables dans l'application (administrateur seul, avec confirmation) les réglages de coût
   du service aujourd'hui inaccessibles (plafond mensuel 90 $, alertes à 80 et 95 % de l'abonnement, arrêt de l'écriture
   à 95 %, arrêt des lots à 80 %, budget d'abonnement) ? Et un compte invité doit-il voir sa propre consommation ?
   Sinon, la rubrique « Coûts » ne montre que la consommation par compte, au Directeur seul.
2. **« Lecture en arrière-plan »** ne fait rien aujourd'hui (enregistré, lu nulle part) : le retirer, ou le faire
   fonctionner ?
3. **Rubrique « Écoute »** ajoutée à votre liste (vitesse, saut, reprise, sur ce téléphone) : d'accord ?
4. **Connexion au service** (adresse, jeton d'exploitation, « Oublier ce téléphone ») : la réserver au Directeur, ou la
   laisser à tous sous « Mon compte > Avancé » ?
5. **Recherche dans les paramètres** : maintenant, ou plus tard ?

---

## Annexe A — réglages du service non atteignables dans l'application

Lus et validés par le service (`serveur/reglages.py`, `serveur/defauts.py`, `serveur/racines.py`), aucun écran de
l'application ne les modifie aujourd'hui. Les quatre premiers sont « communs » (`COUTS_GLOBAUX`) : pour un autre compte,
le service impose ceux du Directeur et refuse leur changement (« Ce réglage est commun à toutes les radios : seul
l'administrateur le change. »).

| Clé | Défaut | Nature |
|---|---|---|
| `plafond_mensuel_usd` | 90 | coût, commun |
| `budget_abonnement_usd` | aucun | coût, commun |
| `seuils_abonnement_pct` | 80, 95 | alertes, commun |
| `arret_abonnement_pct` | 95 | arrêt de l'écriture, commun |
| `lots.seuil_abonnement_pct` | 80 | arrêt des lots |
| `lots.activee` | oui | génération des lots |
| `lots.duree_cible_s` | 10 800 (3 h) | durée d'un lot |
| `lots.plafond_artiste` | 3 par semaine | variété |
| `lots.recherches_par_lot` | 12 | recherches web (coût) |
| `recherche.activee` | oui | faits sourcés |
| `recherche.max_par_emission` | 6 | recherches web (coût) |
| `recherche.tours_max` | 6 | coût |
| `themes` | 5 thèmes | contenu |
| `artistes_preferes` | aucun | musique |
| `part_decouvertes` | 0,6 | musique |
| `part_musique` (global) | 0,2 | remplacée par celle de chaque programme (?) |
| `emissions[]` (ancienne forme) | 1 émission | remplacée par les programmes |
| charte `par_profil.<profil>.habillage` (ambiance, jingles, lit, niveau du lit) | douce, oui, oui, −28 dB | habillage sonore |
| charte `par_profil.<profil>.chevauchement_s` | 0 | voix / morceau |
| charte `par_profil.<profil>.montee_volume` | douce | voix / morceau |
| charte `style_general`, `ton`, `energie`, `relation`, `chroniqueurs[].caractere` | voir `defauts.py` | écriture |
| `textes_paralleles` | 1 | **atteignable** (n° 74), listé pour mémoire |

Routes du service sans écran dans l'application : `GET/PUT /profil`, `POST /profil/reinitialiser` (à ne pas utiliser,
§ 6.2), `GET /consommation`, `GET /alertes`, `POST /genres/poids/recalculer`, `POST /habillage/echantillon`.

## Annexe B — hors paramètres (non comptés, inchangés)

- Écran de connexion : Adresse du service, Identifiant, Mot de passe, Nom de cet appareil ; avertissement « Connexion non
  chiffrée ».
- Assistant de premier paramétrage (tâche 9) : émissions proposées, thème, durée, Spotify « plus tard, dans les
  réglages ».
- Choix d'une voix : « Texte d'essai », filtre, « Rechercher une voix » (non enregistrés).
- Point de reprise de lecture (`reprise_lot`, `reprise_serie`) : état, pas un réglage ; effacé au changement de compte.
