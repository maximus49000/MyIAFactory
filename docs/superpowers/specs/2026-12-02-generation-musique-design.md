# Génération de chansons locale sur le serveur — conception

Date : 2026-12-02. Statut : décidé par le Directeur (« Projet génération musique », « Avance go »).

Projet : `C:\Users\maxim\Downloads\Generation_Musique` (dépôt GitHub privé maximus49000/Generation_Musique). Conception
détaillée : `docs/design.md` de ce projet.

## Décisions du Directeur

- Trois rôles pilotés par des textes : parolier, compositeur, chanteur ; sortie : un titre MP3.
- Langue des paroles et du chant : français ou anglais, paramétrable.
- Option B : un modèle de chanson complet (ACE-Step 1.5, licence MIT, par acestep.cpp sur processeur), avec le
  parolier en étape séparée.
- Critère d'acceptation : ne pas ralentir FM_Stats ; pas de plafond de durée par chanson.
- Limites du service : 16 Go de mémoire (à mesurer à la première chanson), 6 processeurs sur 12, 1024 processus.
- Voix : décrites par un texte, jamais le nom d'un artiste réel. Cloner la voix d'une personne réelle exige son accord
  écrit, conservé dans le dépôt, et un enregistrement fourni par elle (non retenu à ce jour : aucun accord reçu).

## Recette

Voir `docs/design.md` du projet : déploiement réel, trois chansons (français, anglais, paroles fournies), durée par
étape, mémoire de pointe, écoute, FM_Stats avant et pendant, compte rendu. « Non fait » tant qu'elle ne l'est pas.
