"""Aucune fenêtre noire : `bureau.sans_fenetre` ajoute CREATE_NO_WINDOW à tout processus fils sous Windows."""
import subprocess
import unittest

from bureau import sans_fenetre


class _Popen:
    vu = None

    def __init__(self, *args, **kw):
        _Popen.vu = kw.get("creationflags")


class TestSansFenetre(unittest.TestCase):
    def test_ajoute_le_drapeau_sous_windows(self):
        class P(_Popen):
            pass
        self.assertTrue(sans_fenetre.installer("win32", P))
        P(["x"])
        self.assertEqual(_Popen.vu, 0x08000000)
        P(["x"], creationflags=0x00000200)           # un drapeau existant est gardé
        self.assertEqual(_Popen.vu, 0x08000000 | 0x00000200)

    def test_une_console_voulue_est_respectee(self):
        class P(_Popen):
            pass
        sans_fenetre.installer("win32", P)
        P(["claude", "auth", "login"], creationflags=0x00000010)
        self.assertEqual(_Popen.vu, 0x00000010)

    def test_pose_une_seule_fois_et_rien_hors_windows(self):
        class P(_Popen):
            pass
        self.assertFalse(sans_fenetre.installer("linux", P))
        self.assertTrue(sans_fenetre.installer("win32", P))
        self.assertFalse(sans_fenetre.installer("win32", P))


if __name__ == "__main__":
    unittest.main()
