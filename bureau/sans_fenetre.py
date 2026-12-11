"""Aucune fenêtre noire au poste (règle permanente du Directeur, 2026-12-11) : sous Windows, tout processus que le moteur, le
bureau ou le lanceur démarre reçoit `CREATE_NO_WINDOW`, où que l'appel soit écrit.

Pourquoi à la racine : un moteur relancé SANS console (démarré par une tâche de fond, ou qui se relance lui-même après une mise à
jour de la skill) ouvre une console neuve pour CHAQUE processus fils qui n'a pas ce drapeau (`ssh`, `lancer.py charge`, `git`...) :
des fenêtres noires qui passent au premier plan toutes les minutes. Corriger appel par appel a déjà échoué (un oubli suffit).
Une console voulue (`CREATE_NEW_CONSOLE`, comme la connexion `claude auth login`) reste telle quelle."""
import subprocess
import sys

_POSE = False


def installer(plateforme=None, popen=None):
    """Remplace l'initialisation de `subprocess.Popen` pour y ajouter `CREATE_NO_WINDOW` ; sans effet hors Windows et si déjà
    posé. Rend vrai si le remplacement a eu lieu."""
    global _POSE
    plateforme = sys.platform if plateforme is None else plateforme
    classe = subprocess.Popen if popen is None else popen
    if not plateforme.startswith("win") or getattr(classe, "_sans_fenetre", False):
        return False
    sans = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    nouvelle = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
    originale = classe.__init__

    def init(self, *args, **kw):
        drapeaux = kw.get("creationflags", 0) or 0
        if not drapeaux & nouvelle:
            kw["creationflags"] = drapeaux | sans
        originale(self, *args, **kw)

    classe.__init__ = init
    classe._sans_fenetre = True
    _POSE = True
    return True
