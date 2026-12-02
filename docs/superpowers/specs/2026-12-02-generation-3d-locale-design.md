# Génération 3D locale sur le serveur — conception

Date : 2026-12-02. Statut : à approuver par le Directeur.

## Pourquoi

Le Directeur veut cesser de dépendre de Tripo (crédits, génération faite à la main sur le compte Tripo) pour les modèles 3D
du bureau, et disposer d'une génération **locale**, sur le serveur OVH, qui rende **un modèle 3D directement utilisable**
(fichier GLB), pas seulement des images. Premier essai : mesurer ce que le serveur sait faire.

## Contrainte décisive

Le serveur OVH n'a **pas de GPU** (12 threads, 62 Go de RAM, disques durs en RAID). Les modèles qui approchent Tripo
(Hunyuan3D 2.1, TRELLIS) demandent 16 à 24 Go de mémoire GPU. Sur processeur, la chaîne réaliste est
texte → image → maillage, avec une qualité **nettement inférieure à Tripo** (couleurs par sommets, pas de textures PBR).
Les affirmations de vitesse et de qualité viennent de blogs de vendeurs : l'essai réel sert à les mesurer.

## Buts

- Un service permanent qui reçoit un texte (anglais) et rend, après un délai, un fichier **GLB**.
- Mesurer, sur de vrais objets du bureau (mobilier, accessoires, machine à café, Kanban), la durée et la qualité.
- **Un moteur interchangeable** : l'interface (« un texte entre, un GLB sort ») ne change pas si l'on remplace plus tard le
  moteur processeur par un GPU loué (Hunyuan3D 2.1).

## Non-buts

- Égaler Tripo : personnages rigués, animation, retopologie, textures PBR.
- Louer un GPU maintenant (option B écartée pour l'essai ; la porte reste ouverte).
- Intégration au bureau (boutons, file de demandes) : seulement après l'essai, si la qualité convient.
- Vendre ou ouvrir le service à des tiers.

## Anti-buts (échec même si ça « marche »)

- Un service qui sature le serveur et ralentit les autres (tests, agents, service FM_Stats).
- Un modèle téléchargé sans vérifier sa licence, ou un jeton/secret écrit dans le dépôt.
- Déclarer l'essai réussi sans l'avoir fait avec de **vrais objets du bureau** (règle permanente du Directeur).

## Approches considérées

- **A. Chaîne 100 % processeur** : FLUX schnell quantifié (Apache 2.0) puis TripoSR (MIT) → GLB. Gratuit, local ; minutes par
  objet ; qualité correcte pour des objets simples, médiocre pour des personnages.
- **B. GPU loué à l'heure** avec Hunyuan3D 2.1 : qualité proche de Tripo, mais plus « local », coût horaire, machine de plus.
- **C (choisie par le Directeur)** : A d'abord, derrière une interface qui permet de passer à B sans changer le bureau.

## Conception

**Un projet de service permanent** au sens de `docs/serveur-services.md` : un dossier de projet propre (hors de MyIAFactory,
enregistré au bureau), avec `.factory/service.json` et un Dockerfile ; déployé par le moteur, jamais par un agent.

Interface HTTP (jeton `Bearer` partout sauf `/sante`) :
- `POST /generations` `{ "texte": "…" }` → 202 `{ "id": … }` (le travail dure des minutes : asynchrone) ;
- `GET /generations/<id>` → état (`en_attente`, `en_cours`, `termine`, `echec`), durée par étape ;
- `GET /generations/<id>/modele.glb` (et `/image.png`, l'image intermédiaire, utile pour juger) ;
- une seule génération à la fois (file d'attente) pour borner la charge.

Moteur processeur : étape 1 texte → image (FLUX schnell, via une bibliothèque d'inférence sur processeur) ; étape 2 image
→ maillage (TripoSR, fond retiré) ; export GLB. Chaque étape est un module derrière une petite interface « moteur », le seul
endroit à remplacer pour passer à un GPU.

Contraintes du cadre existant, à respecter : conteneur `--read-only`, écriture sous `/data` et `/tmp` (256 Mo, `noexec`)
seulement ; santé 200 dans les 120 s (le chargement des modèles doit donc être **paresseux**, jamais avant `/sante`) ;
utilisateur non root ; poids des modèles dans `/data` (volume), téléchargés au premier besoin ou par une étape de
préparation, **jamais** dans le dépôt.

Ressources : la table `LIMITES_PAR_SERVICE` de `serveur_ovh/services/service.py` est la seule source des limites et est
décidée par le Directeur ; il faut y ajouter une entrée pour ce service (ordre de grandeur à valider à l'essai : 24 à 32 Go
de mémoire, 6 processeurs sur 12, laissant de la place au reste). Le port est dans la plage 18000-18999, attribué par la
plateforme. Le mandataire HTTPS n'est pas nécessaire (accès par le bureau/les agents avec jeton).

## Recette (« terminé » ne se dit qu'après)

1. Déploiement réel (accord explicite du Directeur : premier déploiement de ce service).
2. Au moins trois objets réels du bureau générés de bout en bout ; durée de chaque étape et mémoire maximale relevées ;
   GLB ouvert et regardé (image intermédiaire jointe).
3. Compte rendu au Directeur : qualité jugée, durée, comparaison à Tripo, recommandation (rester sur A, passer à B).
4. Les autres services du serveur restent sains pendant une génération (santé de FM_Stats mesurée).

Si la recette n'est pas faite, le dire « non fait ».

## Réponses issues de la relecture (vérifiées dans le code ou mes choix)

- **Limites** : le mécanisme `LIMITES_PAR_SERVICE` est déjà fusionné (commit b44c3a4) et couvre mémoire, processeurs,
  processus et descripteurs ; il suffit d'y ajouter une entrée. Aucune modification de la plateforme n'est prévue.
- **`/tmp` en `noexec` (256 Mo)** : risque réel pour les bibliothèques d'inférence. Tous les caches (Torch, Hugging Face,
  noyaux compilés) vont sous `/data` (qui n'est pas `noexec`). Si un composant exige l'exécution depuis `/tmp`, on s'arrête et
  on le signale au Directeur plutôt que d'assouplir le cadre.
- **Poids des modèles** *(mon choix)* : on préfère des dépôts **sans accès restreint**. Si un poids exige un jeton Hugging Face,
  il est déclaré comme `secret` du service (jamais dans le dépôt) et le Directeur le saisit ; sinon on prend une variante
  quantifiée ouverte. Le réseau sortant du conteneur est autorisé (comme pour les autres images) ; le téléchargement se fait
  à la première génération, jamais avant `/sante`.
- **Charge** *(mon choix)* : `--cpus` plus `OMP_NUM_THREADS` réglé à la même valeur ; une génération à la fois. Recette 4 :
  FM_Stats n'est pas ralenti de façon mesurable pendant une génération (voir « Décisions du Directeur »).
- **Reprise après redémarrage** *(mon choix)* : la file est en mémoire ; un travail interrompu par un redémarrage ou un
  redéploiement passe à `echec` (état écrit sous `/data`). Acceptable pour un essai.
- **Maillage** *(mon choix)* : sortie décimée à environ 50 000 faces par défaut (paramètre optionnel), couleurs par sommets.
- **Objets de la recette** *(mon choix)* : trois objets simples tirés des éléments du bureau (par ex. une machine à café, un
  bureau, un tableau Kanban), avec les textes écrits par le constructeur ; la comparaison à Tripo est qualitative, faute de
  sorties de référence.
- **Dépôt du projet** : le déploiement exige un dépôt git (`git archive`). Voir la décision du Directeur ci-dessous.

## Décisions du Directeur

- **Dépôt du projet : privé** (décision du 2026-12-02). Sa création et son premier push restent soumis à l'accord du Directeur
  au moment de les faire.
- **Charge acceptable = ne pas ralentir FM_Stats** (décision du 2026-12-02). Il n'y a pas de plafond de durée par objet : la
  durée est relevée et rapportée, mais c'est l'absence d'effet sur FM_Stats qui décide si l'essai est acceptable. Conséquences :
  la recette 4 devient : pendant une génération, la latence et la santé de FM_Stats ne se dégradent pas de façon mesurable
  (comparées à leur valeur au repos, relevées avant et pendant), sans compter la charge disque (chargement des poids depuis
  les disques durs). Si un effet apparaît, on baisse `--cpus` / `OMP_NUM_THREADS` (au besoin à la valeur qui l'annule), au prix
  d'une génération plus lente, plutôt que d'accepter le ralentissement. Le service ne démarre jamais un travail en dehors de sa file.

## Reste au constructeur

Choix de la bibliothèque d'inférence processeur de FLUX, taille de quantification, résolution, nombre d'étapes ; réglage de
TripoSR (résolution du maillage, nombre de faces) ; nom et emplacement du dossier du projet ; vérification des licences des
poids au moment du téléchargement ; format exact des erreurs ; nettoyage des anciennes générations dans `/data`.
