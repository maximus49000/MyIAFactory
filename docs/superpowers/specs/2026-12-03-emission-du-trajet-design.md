# L'émission du trajet : conception

Date : 2026-12-03. Statut : **conception, rien construit, rien mesuré**. Le Directeur n'a pas encore approuvé ce document.

## Intention

Le Directeur veut une émission de radio personnelle, fabriquée chaque nuit par l'IA, qui l'accompagne pendant un
trajet. Il choisit ses thèmes (histoire, société…) dans les réglages de l'APK. L'IA écrit des chroniques sur ces
thèmes, les entrecoupe de morceaux de musique qu'il ne connaît pas encore (« découvertes ») choisis d'après ses
goûts Spotify, annonce les titres, raconte des anecdotes sur les morceaux. L'émission dure exactement le trajet. Il
note les chroniques, et ses retours servent à adapter les suivantes.

Premier public : le Directeur seul. Si cela marche, élargissement possible plus tard (hors périmètre ici).

## Ce que l'émission fait (décidé par le Directeur)

- **Quand.** À minuit, le serveur prépare le contenu du lendemain d'après les réglages ; il est disponible à **6 h**.
- **Combien.** 1 ou 2 émissions par jour (réglable), chacune avec sa **période** (par exemple matin, soir) et son
  **ton** (par exemple blagueur le matin, plus culturel le soir).
- **Chroniqueurs.** 1 ou 2, réglable ; avec deux, les interactions entre eux sont écrites en conséquence.
- **Départ.** L'APK demande un **temps** ou une **destination** ; avec une destination, la durée vient du GPS. Une
  émission commence par un bonjour.
- **Arrivée.** Au revoir, « à demain », avec un avant-goût des sujets du lendemain.
- **Musique.** Spotify seul. Les titres sont **dits**, si possible dans une transition ; anecdotes sur les morceaux
  possibles.
- **Génération.** Claude Opus écrit tout (thèmes, sujets, chroniques, transitions, anecdotes) ; **le serveur de la
  plateforme fabrique les voix**.
- **Mémoire.** Une chronique est conservée et peut être **rejouée**. Elle reçoit une **note** ; les retours sont
  enregistrés et servent à adapter les prochaines émissions.

## Objectifs, non-objectifs, ce qui serait un échec

- Objectifs : une émission prête à 6 h qui tient la durée du trajet sans coupure brutale ; un retour de l'utilisateur
  qui change visiblement les émissions suivantes.
- Non-objectifs (pour l'instant) : plusieurs utilisateurs ; vente ; entraînement d'un modèle (les retours ajustent des
  consignes, ils n'entraînent rien) ; émission en direct.
- Échec même si « ça marche » : ralentir FM_Stats (critère déjà tenu pour les autres services : latence de `/sante`) ;
  une chronique avec des faits inventés présentés comme vrais ; une voix qui imite une personne réelle sans son
  accord écrit.

## Contraintes

- Serveur OVH : processeur seul (6 cœurs, 62 Go), pas de GPU. La voix doit tourner sur processeur.
- Opus est appelé par API : clé en secret du service, jamais dans le dépôt ; **coût par nuit à estimer avant de
  construire**, affiché dans la vue des coûts.
- Spotify : depuis fin 2024 les recommandations, artistes liés et analyses audio sont fermés aux nouvelles
  applications ; l'accès en mode développement est limité (5 utilisateurs rapportés, à confirmer). Un utilisateur
  seul entre dans cette limite. Voir les sources dans la conversation du 2026-12-03.
- Voix : propres au service ou synthétiques ; jamais celle d'un tiers identifiable sans accord écrit conservé dans le
  dépôt (règle posée le 2026-12-02).
- Aucun identifiant réel (clés, jetons, IP) dans le dépôt ; tests sur le serveur ; « terminé » seulement après une
  recette avec de vraies données.

## Approches

- **A. Réserve préparée la nuit, assemblée par l'APK au départ** (retenue). Opus et la voix travaillent la nuit,
  l'APK remplit la durée du trajet avec des morceaux courts et indépendants.
- **B. Tout générer au départ.** Durée exacte mais attente de plusieurs minutes à dizaines de minutes (voix sur
  processeur) : écartée.
- **C. A + un bonjour et un au revoir fabriqués à la demande**, car courts (retenue comme amélioration de A).

## Conception retenue (A + C)

1. **Réglages** (APK, envoyés au serveur) : thèmes ; nombre d'émissions (1 ou 2) ; pour chacune période et ton ;
   nombre de chroniqueurs (1 ou 2) ; compte Spotify lié.
2. **Préparation de minuit** : pour chaque émission du lendemain, Opus produit un plan puis les textes : chroniques
   de 3 à 5 minutes, transitions, anecdotes sur les morceaux, bonjour et au revoir, morceaux de réserve courts pour
   ajuster la durée. Les **titres des émissions sont choisis deux jours à l'avance** pour que l'au revoir puisse
   annoncer ceux du lendemain ; les textes ne sont écrits que la veille.
3. **Musique** : Opus propose des artistes et morceaux proches des goûts lus sur Spotify (les plus écoutés) ; chacun
   est retrouvé par recherche Spotify, un morceau introuvable est remplacé. Les titres sont dits dans les
   transitions ; la lecture est faite par l'APK via Spotify.
4. **Voix** : le serveur transforme chaque texte en audio, une voix par chroniqueur ; les échanges à deux sont
   assemblés. Les audios sont prêts avant 6 h.
5. **Assemblage au départ** : l'APK reçoit une durée (temps saisi, ou GPS pour la destination) et compose la suite :
   bonjour, chroniques et morceaux, réserve pour ajuster ; l'au revoir et l'avant-goût de demain se déclenchent à
   l'**arrivée réelle**.
6. **Mémoire et retours** : chaque chronique est enregistrée (thème, ton, texte, audio, durée, date) ; rejouable ;
   note de l'utilisateur et remarque libre. Un résumé des goûts (thèmes aimés, ton, longueur, sujets à éviter) est
   recalculé et injecté dans les consignes d'Opus à la préparation suivante.

## Projets à créer (décidé le 2026-12-03 : l'APK est un nouveau projet)

- **L'APK** : nouveau projet Android (réglages, départ avec temps ou destination, assemblage, lecture, notes). Mon
  choix, à relire : Flutter, comme les autres APK du Directeur, sous réserve de vérifier qu'une brique fiable existe
  pour le SDK App Remote de Spotify (sinon code Android natif pour cette partie seulement).
- **Le service** : nouveau service permanent sur le serveur OVH, dans le même cadre que `generation-musique` (conteneur
  lecture seule, jeton `Bearer`, limites dans `LIMITES_PAR_SERVICE`, déploiement par la plateforme). Il porte la
  préparation de minuit, la voix, le stockage des chroniques et des retours. Les secrets (clé de l'API d'Anthropic,
  accès Spotify) restent au poste et sur le serveur, jamais dans le dépôt.

## Ce qui est laissé au constructeur

Choix du modèle de voix (français, processeur, licence compatible, deux voix distinctes), format des échanges entre
APK et serveur, stockage, algorithme d'assemblage, forme du résumé des goûts, service de calcul d'itinéraire.

## Décisions du concepteur (à relire, non décidées par le Directeur)

- **Hors ligne.** Les audios de voix sont téléchargés sur le téléphone en Wi-Fi à partir de 6 h ; seule la musique
  Spotify demande du réseau pendant le trajet. Si le réseau coupe, l'émission continue avec les chroniques ; les
  morceaux manquants sont remplacés par une transition parlée.
- **Durée (décidée par le Directeur le 2026-12-03).** L'émission s'adapte à un **trajet inconnu**, jusqu'à **4 heures
  au plus par émission**. La réserve préparée la nuit doit donc couvrir 4 h par émission (8 h pour deux émissions),
  musique Spotify comprise ; la part parlée (voix du serveur) est une fraction de ce temps, à fixer : c'est elle qui
  dimensionne la fabrication des voix et le coût Opus. Tolérance visée : quelques minutes ; le dernier élément avant
  l'arrivée est choisi parmi les morceaux courts de réserve. Si le trajet dépasse la réserve, l'APK rejoue des
  chroniques non encore écoutées des jours précédents. Si le trajet est plus court, l'émission s'arrête sur l'au revoir.
- **Échec de la nuit.** Reprise automatique deux fois ; sinon l'APK rejoue des chroniques bien notées des jours
  précédents et le bureau de direction reçoit une alerte. La voix tourne en priorité basse pour ne pas gêner FM_Stats.
- **Exactitude.** Chroniques écrites avec des formulations prudentes, sans chiffre ni date précise qu'Opus ne peut
  pas étayer ; sources par recherche web seulement si le Directeur le demande (coût et composant en plus).
- **Voix.** Voix prédéfinies du modèle choisi (pas de clonage, donc pas de question d'accord écrit).

## Coût estimé de la nuit (calcul, rien mesuré)

Tarif Opus 5.5 : 4 $ le million de jetons en entrée, 20 $ en sortie, 0,20 $ pour la lecture en cache ; l'API par lots
(Batch) coûte la moitié, ce qui convient à un travail de nuit. Hypothèses : 150 mots parlés par minute, 1,6 jeton par
mot, texte final multiplié par 3 (réflexion, plan, brouillons, variantes) ; environ 100 appels par nuit, de 15 000
jetons d'entrée en moyenne, presque tout en cache (consignes, profil, retours).

| Part parlée du temps d'émission (2 émissions de 4 h) | Sortie | Coût par nuit | Par mois |
|---|---|---|---|
| 25 % (le reste en musique) | 86 000 jetons | environ 2,1 $ | 63 $ |
| 40 % (cas de base) | 140 000 jetons | environ 3,3 $ | 100 $ |
| 50 % (beaucoup de parole) | 230 000 jetons | environ 5,5 $ | 165 $ |

Avec l'API par lots : environ la moitié (1 à 3 $ par nuit). Une seule émission de 4 h : la moitié. Sans cache : le
coût d'entrée est multiplié par 10 environ (cas de base : 6 $ de plus). Non compris : recherche web, nouvelle
tentative après échec, voix (serveur à nous, sans frais par appel). **À remplacer par une mesure** : une nuit réelle,
avec `usage` relevé à chaque appel.

**Budget décidé le 2026-12-03.** Le Directeur veut rester **sous 100 € par mois** (le montant de son abonnement
actuel). Décision du concepteur pour le tenir : appels par lots (API Batch) avec cache, plafond **mensuel de 90 $**
dans le service (arrêt de la préparation et alerte au bureau de direction si le cumul du mois le dépasse), soit environ
3 $ par nuit au plus ; le cas de base par lots (environ 1,7 $ par nuit, 50 $ par mois) laisse de la marge. **À
vérifier avant de construire** : les appels d'un serveur à l'API sont facturés à part de l'abonnement ; savoir si le
budget de 100 € s'entend en plus de l'abonnement, ou si la préparation doit passer par l'abonnement lui-même (Claude
Code en ligne de commande sur le serveur), dont les conditions d'usage et les limites partagées avec le travail de
développement ne sont pas vérifiées.

## Non vérifié

- Qu'un modèle de voix français de qualité acceptable tourne assez vite sur ce processeur (temps de fabrication de
  l'audio d'une émission avant 6 h, effet sur FM_Stats).
- Ce que l'application Android de Spotify permet pour lancer des morceaux depuis une APK tierce. Le Directeur a un
  compte **Premium** (confirmé le 2026-12-03). Reste à vérifier dans la documentation Spotify, avant tout code : la
  voie de lecture (SDK App Remote, qui exige l'application Spotify installée, ou autre), et comment l'APK baisse la
  musique, fait parler le chroniqueur puis relance le morceau.
- Le coût réel par nuit en appels à Opus.
- La justesse factuelle des chroniques : à traiter (sources ou formulations prudentes) à la conception détaillée.

## Recette (« terminé » ne se dit qu'après)

Une nuit réelle de préparation avec les vrais réglages du Directeur ; un trajet réel dont la fin tombe à l'heure ; une
note donnée, puis une émission suivante visiblement adaptée ; latence de FM_Stats mesurée pendant la préparation ;
coût de la nuit relevé.

## Décision du 2026-12-04 : lecture de la musique (Directeur)

La politique développeurs de Spotify (en vigueur le 15 mai 2025, III.7 et III.5) interdit d'enchaîner ou de mélanger du contenu Spotify avec un autre audio. Variante retenue : **deux lectures séparées**. L'APK joue la chronique (audio du serveur), puis ouvre le morceau par **lien profond** dans l'application Spotify. Pas de SDK App Remote, pas de mélange. Moins fluide (reprise de l'APK après le morceau à éprouver ; durée connue par les métadonnées). Usage personnel non commercial seulement (III.10) : l'élargissement à d'autres utilisateurs n'est pas possible tel quel. Voix retenue : Pocket TTS (voir ledger).

## Décision du 2026-12-04 (suite) : goûts lus par l'API Spotify, risque accepté par le Directeur

La politique développeurs de Spotify (III.14) interdit d'utiliser du contenu ou des données Spotify pour alimenter un modèle d'IA. Le Directeur, informé, a répondu « Je prends le risque » (message du 2026-12-04) : le service lit **les titres likés** (portée `user-library-read`, jeton de l'utilisateur avec jeton de rafraîchissement déposé comme secret) pour établir ses goûts, qui alimentent Opus. Risque connu : révocation de la clé de l'application par Spotify. Atténuations : seuls titre et artiste sont conservés et transmis (agrégés en artistes les plus présents, pas la liste brute), rien n'est stocké au-delà des métadonnées, usage personnel seulement ; les « artistes préférés » saisis à la main restent possibles et prioritaires en cas de retrait de l'accès. Pour l'APK : la lecture de la musique reste par lien profond (III.7).

## Décision du 2026-12-04 (connexion Spotify) : sur le modèle de Wikimasters

Demande du Directeur : « prends exemple sur Wikimasters pour la connexion Spotify ». Wikimasters (`Wikimasters-spotify-essai`, `src/core/spotify/`) lie le compte **dans l'application** par **PKCE** (`pkce.ts`, `spotify-session.ts`), avec un **Client ID saisi par l'utilisateur** dans les réglages (public, aucun secret côté client), une adresse de retour propre à l'APK (`wikimasterstools://spotify`) et un retour transmis par l'activité Android. Pour l'émission :
- **Likes** : l'APK lie le compte par PKCE (adresse de retour `emissiontrajet://spotify`, portée `user-library-read`), lit les titres likés et envoie au service un **profil agrégé** et une liste limitée de **classiques candidats** (titre, artiste, uri, durée) par `PUT /gouts`. Le service ne détient plus de jeton utilisateur ni de jeton de rafraîchissement : `serveur/spotify_utilisateur.py` et `outils/obtenir_jeton_spotify.py` (tâche 6b) sont remplacés (tâche 6c).
- **Recherche des morceaux** : reste côté service avec le jeton d'application (client credentials) : secrets `SPOTIFY_CLIENT_ID` et `SPOTIFY_CLIENT_SECRET` seulement.
- **APK (tâche 12)** : écran de réglages « clé Spotify » comme `PlayerSettings`/`SpotifyKeySettings`, avec les adresses de retour à déclarer à copier.

## Extension du 2026-12-04 : entretien de cadrage et réalisation radio (demande du Directeur)

Demande : (1) l'utilisateur doit être **guidé** pour définir thèmes, style et ton : un échange préparé produit la définition de l'émission ; (2) en évolution, **dynamisme d'une vraie émission de radio** : musique de fond sous la voix, jingles, même type de réalisation.

**Contrainte Spotify** : la musique Spotify ne peut être ni mélangée ni superposée (III.7). Le lit musical sous la voix et les jingles viennent donc **d'une autre source**, jamais de Spotify ; les morceaux Spotify restent joués seuls (lien profond).

### A. Entretien de cadrage → « charte de l'émission »
- Sortie : une `charte` structurée (thèmes et poids, ton par émission, rythme, nombre et personnalité des chroniqueurs (noms, caractères, tics, relation entre eux), sujets à éviter, longueur des chroniques, goût musical, ambiance sonore souhaitée), stockée par le service (`PUT/GET /charte`) et injectée dans la consigne d'écriture d'Opus ; révisable ; les notes (tâche 10) la font évoluer.
- Déroulé (proposition) : étapes guidées courtes (choix, curseurs) puis questions de relance posées par Opus selon les réponses (une à la fois, cinq à huit au plus), puis **essai d'écoute** : deux ou trois extraits de 30 s voix + texte de ton différent entre lesquels l'utilisateur choisit, puis validation de la charte. Le premier entretien peut se faire en conversation avec l'assistant avant l'APK ; l'APK le reprend ensuite.
### B. Réalisation radio (« habillage » et mixage)
- **Conducteur** : Opus écrit un conducteur (ouverture à froid, rubriques récurrentes, virgules, teasers, annonces de l'heure, clin d'œil au titre qui suit).
- **Habillage sonore** : jingle d'ouverture et de fermeture, jingles de rubrique, virgules de transition, lits musicaux (instrumentaux) par ton ; bibliothèque **créée une fois par charte** puis réutilisée. Source à éprouver : **Generation_Musique** (ACE-Step, déjà déployé ; qualité et durée sur processeur non mesurées pour des instrumentaux courts), sinon bibliothèque libre de droits (licence conservée dans le dépôt), sinon sons synthétisés.
- **Mixage** par le service (ffmpeg : lit sous la voix avec baisse automatique, fondus, jingles) : l'APK ne joue que des MP3 finis. Non vérifié : coût CPU, qualité d'écoute.
### Ordre
V1 (en cours) : voix seules. V2 : charte et entretien (tâche 14). V3 : habillage et mixage (tâches 15 et 16 : conducteur, bibliothèque sonore, mixage).

## Profils de trajet du Directeur (2026-12-04, entretien de cadrage)

Trois types de trajets réels : **matin** maison→travail, départ vers 7 h, environ 1 h 20 ; **soir** travail→maison, départ 17 h ou 17 h 30, arrivée vers 19 h et quelques (de 1 h 30 à 2 h) ; **week-end** : sorties à heures aléatoires, durée variable.
Conséquences retenues (décisions du concepteur, à relire) :
- Une émission est rattachée à un **profil de trajet** (`matin`, `soir`, `weekend`) en plus de sa période, avec des **jours** (semaine : lundi-vendredi ; week-end : samedi-dimanche) et une **durée de réserve cible** propre (par défaut matin 2 h, soir 2 h 30, week-end 3 h 30) au lieu de 4 h pour toutes : moins d'écriture, donc moins de coût. Le maximum de 4 h par émission reste le plafond.
- La durée du trajet de semaine est **apprise** (durée réelle observée) : l'APK propose « 1 h 20 ? » au départ ; GPS ou temps saisi restent possibles.
- Le week-end : une émission « sortie » préparée la veille pour la durée la plus longue, utilisable à toute heure.
- Le ton se règle par profil (réveil/énergique le matin, détente/culture le soir : à confirmer par le Directeur).

### Ton par profil (réponses du Directeur, 2026-12-04)
- **Matin** : à la façon d'un « 6/9 » de radio jeune (NRJ) : très dynamique, sujets **simples** mais qui font **rire**, musique **dynamique**.
- **Soir** (retour à la maison) : **chill mais qui reste dynamique**, dans l'esprit des émissions de fin de journée de radio jeune d'autrefois (complicité, humour, défis, canulars légers).
- **Week-end** : selon le moment de la journée : **généraliste le jour**, plutôt **soirée / nuit** le soir et la nuit (deux profils : `weekend_jour`, `weekend_nuit`).
- **Règle** : ces références ne servent qu'à décrire un rythme et un ton ; les chroniqueurs sont des **personnages fictifs** ; aucune imitation de la voix, du nom ou des propos d'une personne réelle (voir « Échec » du spec).

### Rubrique « aujourd'hui » : un fait RÉEL du même jour de la semaine (exigence du Directeur, 2026-12-04)
Exigence : annoncer un fait **réel** survenu **le même jour et le même jour de la semaine** (ex. : un **vendredi 4 décembre** pour le vendredi 4 décembre). Aucune invention tolérée.
Conception retenue : les faits viennent d'une **source** (API « on this day » de Wikimedia pour Wikipédia en français, `GET https://api.wikimedia.org/feed/v1/wikipedia/fr/onthisday/events/<mois>/<jour>`, essayée le 2026-12-04 : 50 événements pour le 4 décembre) ; **le code**, pas Opus, calcule le jour de la semaine de chaque événement (calendrier grégorien, années ≥ 1700 pour éviter les ambiguïtés de calendrier) et ne garde que ceux du bon jour (essai : 7 vendredis 4 décembre, dont *Beatles for Sale* en 1964) ; Opus reçoit le fait choisi (texte, année, page source) et le raconte ; les chiffres et années **fournis par la source** sont autorisés dans le texte de ce segment, rien d'autre. Repli annoncé honnêtement : si aucun événement du même jour de la semaine ne convient, un fait du même quantième (« un 4 décembre »). Source citée et attribution CC BY-SA affichées dans l'APK et le manifeste. Client HTTP sans donnée personnelle (nom de client générique). Non vérifié : disponibilité depuis le conteneur, exactitude des événements de Wikipédia (la source peut contenir des erreurs : le fait est présenté « selon Wikipédia »).

### Rubriques et fréquences (exigence du Directeur, 2026-12-04)
La charte définit, **par profil**, des rubriques avec une fréquence et un caractère **obligatoire** (exemple du Directeur : émission du matin = « que s'est-il passé aujourd'hui » **obligatoire**, au moins une fois par émission). Garantie par le **code** (vérification après écriture, reprise des seuls segments manquants, alerte `rubrique-obligatoire-manquante`), pas par la bonne volonté d'Opus. Le manifeste marque les segments `rubrique` / `obligatoire` ; l'assemblage de l'APK (tâche 12) les inclut **toujours**, quelle que soit la durée du trajet, dans leur fenêtre de position.
Précision du 2026-12-04 : chaque rubrique a une **portée** (`semaine` = lundi-vendredi seulement, `weekend` = samedi-dimanche seulement, `tous`) et une **fréquence sur le temps** : à chaque émission, N fois par semaine, au moins `min` fois toutes les K émissions du profil, par heure, ou avec une probabilité. Le code décide quelles rubriques sont dues d'après un historique persistant (rattrapage d'une rubrique non produite), et traite une rubrique due comme obligatoire.

### Paramétrage par l'application et valeurs de Maxime (exigence du Directeur, 2026-12-04)
Tout ce qui est défini ici doit être **paramétrable depuis l'application**. Les valeurs propres à Maxime (trajets, ton, chroniqueurs, thèmes, rubriques, fréquences, goûts) forment un **profil de surcharge** séparé des **défauts génériques** ; si l'application sort un jour sur un secteur plus large, on **supprime le profil de Maxime** pour remettre l'application par défaut (`POST /profil/reinitialiser`). Aucune valeur personnelle dans le code ni dans les défauts. Conséquence pour l'APK (tâches 11-12) : un écran de réglages par paramètre, y compris charte, rubriques, profils de trajet, plafond et goûts.

## Équipes et voix par émission (ajouté le 2026-12-04, demande du Directeur)

- Une **équipe** par émission (matin, soir, week-end jour, week-end nuit) : 1 à 3 intervenants, chacun avec un **prénom**, un
  rôle (présentateur, chroniqueur), un **caractère** et une **voix** choisie dans le catalogue (27 voix françaises de Pocket TTS,
  plus, si les essais le permettent, une voix clonée de l'utilisateur avec son accord, ex. `julien`).
- Tout est **paramétrable dans l'APK** : choix de la voix (avec écoute d'un échantillon), prénom, caractère, par émission.
  Les équipes de Maxime sont une surcharge supprimable (comme le reste de son profil) ; les défauts restent neutres.
- Le catalogue de voix et l'écoute d'échantillons sont servis par le service (`GET /voix`, `GET /voix/<id>/echantillon.mp3`) ;
  l'équipe fait partie de la charte (`chroniqueurs` par émission, champ `voix`).
- Les voix clonées : uniquement celle de la personne qui l'a enregistrée, accord conservé ; licence des poids de la variante
  avec clonage à vérifier avant tout déploiement. Seed-VC écarté (trop lent : 24 min pour 60 s).
- Retours du 2026-12-04 : voix 2 non naturelle (aigus « robot »), complicité à améliorer (répliques courtes, relances),
  rubrique « canular léger » retirée, habillage sonore à ajouter (jingles, virgules, lit discret ; synthèse par code).

### Choix des voix dans l'APK (précisé le 2026-12-04)

- Toutes les voix du catalogue sont proposées, avec leur « teinte » (réglage de rendu : brut, aigus adoucis, aigus très adoucis)
  et une **préécoute** avant de valider ; le choix se fait par intervenant et par émission.
- La préécoute doit être immédiate : le service garde en cache un échantillon par (voix, teinte) et par texte d'essai ; le texte
  d'essai peut être celui de l'utilisateur (≤ 400 caractères). Premier échantillon d'une voix : téléchargement des poids (≈ 1 min) :
  l'APK affiche l'attente et gère le 429.
- Les voix validées par le Directeur le 2026-12-04 : charles, daan, estelle, giovanni, javert, juergen, michael (jean écarté :
  accent québécois). Teinte retenue par intervenant : champ `teinte` (à ajouter à l'équipe avec `voix`).

### Habillage par le logiciel de musique (2026-12-04, demande du Directeur)

- L'habillage (jingles, virgules, lits) est composé par Generation_Musique (ACE-Step, mode instrumental) ; l'habillage synthétisé
  par code reste le repli. Pistes générées et conservées sous `/data/habillage/<émission>/` du service d'émission.
- Couleur sonore demandée : « radio Nova » (éclectique, groove chaleureux, beats downtempo/funk/hip-hop/soul, ambiance de club
  tard le soir) et « NRJ » (pop/dance punchy, énergique, jingles courts et nets). Ce sont des références de RYTHME et de TIMBRE
  seulement : aucun nom de station ni d'artiste dans les prompts, aucune imitation d'un jingle existant.
- Proposition d'association (à valider) : matin et week-end jour = « pop/dance énergique » ; soir et week-end nuit = « groove
  éclectique chaleureux ».

## Extraits musicaux dans les capsules (demande du Directeur, 2026-12-04)

Demande : « Quand il y a des quiz de musique, ou qu'une capsule fait référence à un artiste sans lancer une musique, l'émission fait
écouter un court extrait de la musique (exemple : un documentaire sur la carrière de Renaud qui cite Laisse béton : la lancer au niveau
du refrain, et la laisser un peu ensuite en dessous de la voix du présentateur). »

Conception (décidée) :
- **Proposition** : après l'écriture des textes, une demande structurée (JSON, un lot) à Opus pour chaque segment `chronique`, `reserve`
  ou `rubrique` sans morceau après lui : liste `extraits` (au plus 2 par segment) de `{artiste, titre, ancre, moment, depart_s?}`. L'écriture
  des textes ne change pas : **aucun marqueur dans le texte dit** (la voix lit tout), champ absent ou illisible = aucun extrait.
- **Résolution** : `spotify.rechercher` (jeton d'application). Introuvable, Spotify injoignable, ancre absente, morceau trop court :
  extrait abandonné sans bruit, noté dans `extraits_ignores` du manifeste ; jamais un segment perdu.
- **Placement** : l'ancre (phrase exacte du texte) est repérée ; la voix se tait à la fin de sa phrase (`au_s`). L'audio d'un segment est un
  seul MP3 : `au_s` est une **approximation** (prorata des caractères prononcés, silences et jingles déduits). Départ dans le morceau :
  estimation d'Opus si plausible, sinon refrain ≈ 35 % de la durée (**position du refrain inconnue** : l'analyse audio de Spotify n'est pas
  ouverte aux nouvelles applications), début 0, milieu 50 % ; à corriger à l'écoute.
- **Lecture** (contrat dans `docs/api.md` du service) : la voix se met en pause à `au_s`, le morceau joue `plein_s` à plein volume, la voix
  reprend, le morceau reste dessous à `niveau_sous_voix` pendant `sous_voix_s` puis s'éteint ; bornes à la fin du morceau.
- **Durées** : `plein_s` compte dans `couverture_s` (la voix se tait), `sous_voix_s` n'ajoute rien (il recouvre la voix).
- **Réglages** (charte, `extraits`, défauts génériques, profil du Directeur peut surcharger) : `actif` (vrai), `max_par_emission` (6),
  `plein_s` (10), `sous_voix_s` (15), `niveau_sous_voix` (0,25), bornes validées.
- **Non vérifié** : jamais écouté (aucune recette avec la vraie voix et le vrai lecteur) ; justesse de `au_s` et de `depart_s` ; coût réel
  des demandes d'extraits ; le lecteur (`/ecoute`, APK) n'applique pas encore le contrat. Même réserve de politique Spotify que le chevauchement
  (usage personnel, jamais public).
