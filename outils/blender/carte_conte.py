"""Carte d'un conte d'enfants rendue par Blender, à partir du plan net et du graphe de chemins (tâche 3 du plan
Emission_Trajet docs/superpowers/plans/2026-12-19-carte-contes.md ; format : docs/carte-format.md).

Deux usages du même fichier :

1. Au poste (lanceur, sans bpy) : envoie le plan au serveur et lance Blender dans le conteneur myiafactory/blender,
   comme outils/blender/construire.py (sans réseau, racine en lecture seule, 4 Go, 4 fils), relève la durée et la
   mémoire maximale, rapatrie les fichiers. Jamais de Blender au poste.

       py -3.12 outils/blender/carte_conte.py carte outils/blender/carte_conte/2026-12-18-enfants.json --sortie <dossier>
       py -3.12 outils/blender/carte_conte.py heros outils/blender/carte_conte/2026-12-18-enfants.json --sortie <dossier>
       options : --taille 2048 --echantillons 24 --deux-fois (rendu répété : contrôle du déterminisme)
                 --sonde <url> (réactivité d'un service à vérifier avant le lancement, lue sur le serveur)

   Le fichier d'entrée : {"lot", "titre", "plan": <plan net>, "graphe": <graphe complet>} (points et tronçons).

2. Dans Blender (conteneur) : `blender -b -P carte_conte.py -- carte|heros /work/plan.json [options]`.
   carte : fond.png + fond.webp (2048 x 2048), carte.json (lieux, points, tronçons en pixels de l'image, par
           projection exacte de la caméra), controle.json (controle_carte.py), apercus.
   heros : heros.webp + heros.png (planche : lignes bas, haut, droite ; colonnes marche 1 à 6, repos, parle ; la
           gauche est la droite retournée), heros.json ; gabarit non écrit = heros.json « fait : false », pas de planche.

Tout dépend du plan : milieux, lieux, éléments, saison, héros. Rien n'est posé que le plan ne contient pas (pas de rails
hors d'un réseau de rails, pas de gare hors du plan). La graine vient du graphe (donc du lot) : même plan = même image.
"""
import hashlib
import json
import math
import os
import random
import sys
import time

try:
    import bpy
    import bmesh
    from mathutils import Matrix, Vector
    from bpy_extras.object_utils import world_to_camera_view
    DANS_BLENDER = True
except ImportError:
    DANS_BLENDER = False

# ================================================================== constantes communes
S = 2.0                                   # largeur d'une case (unités Blender), axe X
INCL = math.radians(55.0)                 # caméra : 55° au-dessus de l'horizon
CY = S / math.sin(INCL)                   # profondeur d'une case (Y étiré : les cases sont carrées à l'image)
OMBRE = math.cos(INCL) / math.sin(INCL)   # sol caché derrière (au nord) un objet, par unité de hauteur
Z_CHEMIN = 0.014
MARGE_CADRE = 0.1                         # en cases, autour de la grille
ORTHO = (6 + 2 * MARGE_CADRE) * S         # largeur vue par la caméra de la carte
TAILLE_CELLULE = 256                      # côté d'une image de la planche du héros

GABARITS_FAITS = {"quatre_pattes", "roulant"}
ESPECES_ROULANTES_FAITES = {"train", "tramway", "charrette", "chariot"}

# ================================================================== partie Blender
if DANS_BLENDER:

    def _arguments():
        a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        opts = {"mode": a[0] if a else "carte", "plan": a[1] if len(a) > 1 else "/work/plan.json",
                "taille": 2048, "echantillons": 24, "sortie": "/work/sortie", "nom": "fond"}
        i = 2
        while i < len(a):
            if a[i].startswith("--") and i + 1 < len(a):
                cle = a[i][2:]
                opts[cle] = int(a[i + 1]) if a[i + 1].isdigit() else a[i + 1]
                i += 2
            else:
                i += 1
        return opts

    # ---------------------------------------------------------------- couleurs et matières
    def lin(h):
        h = h.lstrip("#")
        c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

    def melange(h1, h2, t):
        a, b = h1.lstrip("#"), h2.lstrip("#")
        ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
        cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
        return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))

    def assombrir(h, t):
        return melange(h, "#000000", t)

    COULEURS = {"blanc": "#f4f1ea", "noir": "#3a3a40", "gris": "#a3a3ab", "brun": "#8a5a3b", "roux": "#c8642a",
                "beige": "#d9c3a0", "creme": "#f1e4c8", "jaune": "#f2c53d", "orange": "#ef8a2c", "rouge": "#d63a3c",
                "rose": "#f29db2", "violet": "#9064b8", "bleu": "#3f7fd0", "vert": "#4fa356", "dore": "#e0b040",
                "argente": "#c8ccd4"}

    MATS = {}

    def M(nom, hexa, rug=0.75, var=0.10, echelle=1.6, metal=0.0, emission=0.0, attribut=None):
        """Matière (créée une fois) : couleur légèrement variée par un bruit en coordonnées d'objet (aspect peint)."""
        if nom in MATS:
            return nom
        m = bpy.data.materials.new(nom)
        m.use_nodes = True
        nt = m.node_tree
        p = nt.nodes["Principled BSDF"]
        p.inputs["Roughness"].default_value = rug
        p.inputs["Metallic"].default_value = metal
        if "Specular IOR Level" in p.inputs:
            p.inputs["Specular IOR Level"].default_value = 0.3
        elif "Specular" in p.inputs:
            p.inputs["Specular"].default_value = 0.3
        if attribut:
            src = nt.nodes.new("ShaderNodeAttribute")
            src.attribute_name = attribut
            sortie_couleur = src.outputs["Color"]
        else:
            src = nt.nodes.new("ShaderNodeRGB")
            src.outputs[0].default_value = (*lin(hexa), 1.0)
            sortie_couleur = src.outputs[0]
        if var > 0:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            n1 = nt.nodes.new("ShaderNodeTexNoise")
            n1.inputs["Scale"].default_value = echelle
            n1.inputs["Detail"].default_value = 3.0
            nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
            n2 = nt.nodes.new("ShaderNodeTexNoise")
            n2.inputs["Scale"].default_value = echelle * (10.0 if attribut else 9.0)
            nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
            f1 = nt.nodes.new("ShaderNodeMath")
            f1.operation = "MULTIPLY_ADD"
            f1.inputs[1].default_value = 2 * var
            f1.inputs[2].default_value = 1 - var
            nt.links.new(n1.outputs["Fac"], f1.inputs[0])
            f2 = nt.nodes.new("ShaderNodeMath")
            f2.operation = "MULTIPLY_ADD"
            grain = 0.5 if attribut else var * 0.8      # sol : grain fin marqué (aspect feutre, aucune plage unie)
            f2.inputs[1].default_value = grain
            f2.inputs[2].default_value = 1 - grain / 2
            nt.links.new(n2.outputs["Fac"], f2.inputs[0])
            f3 = nt.nodes.new("ShaderNodeMath")
            f3.operation = "MULTIPLY"
            nt.links.new(f1.outputs[0], f3.inputs[0])
            nt.links.new(f2.outputs[0], f3.inputs[1])
            vm = nt.nodes.new("ShaderNodeVectorMath")
            vm.operation = "SCALE"
            nt.links.new(sortie_couleur, vm.inputs[0])
            nt.links.new(f3.outputs[0], vm.inputs["Scale"])
            nt.links.new(vm.outputs[0], p.inputs["Base Color"])
        else:
            nt.links.new(sortie_couleur, p.inputs["Base Color"])
        if emission > 0:
            if "Emission Color" in p.inputs:
                p.inputs["Emission Color"].default_value = (*lin(hexa), 1.0)
            p.inputs["Emission Strength"].default_value = emission
        MATS[nom] = m
        return nom

    def Mc(hexa, rug=0.75, var=0.08, **kw):
        """Matière désignée par sa seule couleur."""
        return M(f"c{hexa.lstrip('#')}_{int(rug * 100)}_{int(var * 100)}", hexa, rug, var, **kw)

    # ---------------------------------------------------------------- construction groupée (bmesh par matière)
    class Lot:
        """Géométrie regroupée par matière : un objet par matière à la fin (rapide, léger)."""

        def __init__(self, nom):
            self.nom = nom
            self.bms = {}

        def bm(self, mat):
            if mat not in self.bms:
                self.bms[mat] = bmesh.new()
            return self.bms[mat]

        @staticmethod
        def _lisse(ret, lisse=True):
            for v in ret["verts"]:
                for f in v.link_faces:
                    f.smooth = lisse

        def boite(self, mat, c, dims, rz=0.0, rx=0.0):
            m = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X") \
                @ Matrix.Diagonal((dims[0], dims[1], dims[2], 1.0))
            r = bmesh.ops.create_cube(self.bm(mat), size=1.0, matrix=m)
            self._lisse(r, False)

        def cylindre(self, mat, base, r, h, segs=16, r2=None, rz=0.0, lisse=True):
            m = Matrix.Translation(Vector(base) + Vector((0, 0, h / 2))) @ Matrix.Rotation(rz, 4, "Z")
            ret = bmesh.ops.create_cone(self.bm(mat), cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                                        radius2=r if r2 is None else r2, depth=h, matrix=m)
            self._lisse(ret, lisse)

        def tige(self, mat, a, b, r, segs=10, r2=None, lisse=True):
            a, b = Vector(a), Vector(b)
            d = b - a
            if d.length < 1e-6:
                return
            q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
            m = Matrix.Translation((a + b) / 2) @ q
            ret = bmesh.ops.create_cone(self.bm(mat), cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                                        radius2=r if r2 is None else r2, depth=d.length, matrix=m)
            self._lisse(ret, lisse)

        def sphere(self, mat, c, r, ech=(1, 1, 1), subdiv=2, rz=0.0, lisse=True, rx=0.0):
            m = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X") \
                @ Matrix.Diagonal((r * ech[0], r * ech[1], r * ech[2], 1.0))
            ret = bmesh.ops.create_icosphere(self.bm(mat), subdivisions=subdiv, radius=1.0, matrix=m)
            self._lisse(ret, lisse)

        def tore(self, mat, c, grand, petit, segs=20, anneaux=8, rx=0.0, rz=0.0):
            bm = self.bm(mat)
            m = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X")
            vs = []
            for i in range(segs):
                a = 2 * math.pi * i / segs
                ligne = []
                for j in range(anneaux):
                    b = 2 * math.pi * j / anneaux
                    rr = grand + petit * math.cos(b)
                    ligne.append(bm.verts.new(m @ Vector((rr * math.cos(a), rr * math.sin(a), petit * math.sin(b)))))
                vs.append(ligne)
            for i in range(segs):
                for j in range(anneaux):
                    f = bm.faces.new((vs[i][j], vs[(i + 1) % segs][j], vs[(i + 1) % segs][(j + 1) % anneaux],
                                      vs[i][(j + 1) % anneaux]))
                    f.smooth = True

        def poly(self, mat, sommets, faces, lisse=False):
            bm = self.bm(mat)
            vs = [bm.verts.new(Vector(s)) for s in sommets]
            for f in faces:
                try:
                    fa = bm.faces.new([vs[i] for i in f])
                    fa.smooth = lisse
                except ValueError:
                    pass

        def finir(self, prefixe="haut", lissage_auto=True, biseau=0.0):
            objs = []
            for mat, bm in self.bms.items():
                me = bpy.data.meshes.new(f"{prefixe}_{self.nom}_{mat}")
                bm.normal_update()
                bm.to_mesh(me)
                bm.free()
                if lissage_auto and hasattr(me, "use_auto_smooth"):
                    me.use_auto_smooth = True
                    me.auto_smooth_angle = math.radians(35)
                me.materials.append(MATS[mat])
                o = bpy.data.objects.new(me.name, me)
                bpy.context.scene.collection.objects.link(o)
                if biseau > 0:
                    b = o.modifiers.new("biseau", "BEVEL")
                    b.width = biseau
                    b.segments = 2
                    b.limit_method = "ANGLE"
                objs.append(o)
            self.bms = {}
            return objs

    class Repere:
        """Repère local d'une brique : face avant vers -Y local, tourné de rz, mis à l'échelle e."""

        def __init__(self, cx, cy, rz=0.0, e=1.0, z=0.0):
            self.cx, self.cy, self.rz, self.e, self.z = cx, cy, rz, e, z
            self.c, self.s = math.cos(rz), math.sin(rz)

        def p(self, lx, ly, lz=0.0):
            x, y = lx * self.e, ly * self.e
            return (self.cx + x * self.c - y * self.s, self.cy + x * self.s + y * self.c, self.z + lz * self.e)

        def d(self, *dims):
            return tuple(v * self.e for v in dims)

    def toit(L, mat, R, lx, ly, lz, w, d, h, debord=0.06):
        """Toit à deux pans (faîte selon X local)."""
        w2, d2 = w / 2 + debord, d / 2 + debord
        s = [R.p(lx - w2, ly - d2, lz), R.p(lx + w2, ly - d2, lz), R.p(lx + w2, ly + d2, lz), R.p(lx - w2, ly + d2, lz),
             R.p(lx - w2, ly, lz + h), R.p(lx + w2, ly, lz + h)]
        ep = 0.035 * R.e
        s2 = [(x, y, z + ep) for (x, y, z) in s]
        L.poly(mat, s + s2, [(0, 1, 5, 4), (2, 3, 4, 5), (6, 7, 11, 10), (8, 9, 10, 11), (0, 3, 9, 6), (1, 2, 8, 7),
                             (0, 6, 10, 4), (1, 7, 11, 5), (3, 9, 10, 4), (2, 8, 11, 5)])
        # pignons
        L.poly(mat, [R.p(lx - w / 2, ly - d / 2, lz), R.p(lx - w / 2, ly + d / 2, lz), R.p(lx - w / 2, ly, lz + h - 0.02)],
               [(0, 1, 2)])
        L.poly(mat, [R.p(lx + w / 2, ly - d / 2, lz), R.p(lx + w / 2, ly + d / 2, lz), R.p(lx + w / 2, ly, lz + h - 0.02)],
               [(0, 2, 1)])

    # ---------------------------------------------------------------- bruit déterministe
    def _h(i, j, s):
        n = (i * 374761393 + j * 668265263 + s * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0

    def bruit(x, y, s=0):
        ix, iy = math.floor(x), math.floor(y)
        fx, fy = x - ix, y - iy
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a, b = _h(ix, iy, s), _h(ix + 1, iy, s)
        c, d = _h(ix, iy + 1, s), _h(ix + 1, iy + 1, s)
        return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy

    def lisser_marche(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)

    # ---------------------------------------------------------------- géométrie plane
    def W(x, y):
        """Plan (cases, y vers le bas) -> monde (X, Y)."""
        return (x * S, -y * CY)

    def dist_point_seg(p, a, b):
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / l2))
        return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)

    def _croise(p1, p2, p3, p4):
        def o(a, b, c):
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        d1, d2, d3, d4 = o(p3, p4, p1), o(p3, p4, p2), o(p1, p2, p3), o(p1, p2, p4)
        return (d1 * d2 < 0) and (d3 * d4 < 0)

    def dist_seg_seg(a, b, c, d):
        if _croise(a, b, c, d):
            return 0.0
        return min(dist_point_seg(a, c, d), dist_point_seg(b, c, d), dist_point_seg(c, a, b), dist_point_seg(d, a, b))

    def dist_polyligne(p, pts):
        return min(dist_point_seg(p, pts[i], pts[i + 1]) for i in range(len(pts) - 1)) if len(pts) > 1 else 1e9

    def chaikin(pts, n=3):
        for _ in range(n):
            nv = [pts[0]]
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                nv.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
                nv.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
            nv.append(pts[-1])
            pts = nv
        return pts

    # ---------------------------------------------------------------- tables du décor
    SOL = {
        "hiver": {"pre": "#e4ebf0", "foret": "#dae3e6", "village": "#d6d3cf", "montagne": "#cdd4dc", "champ": "#e9e5dc",
                  "rive": "#c6d1d6", "jardin": "#e1ebe4"},
        "printemps": {"pre": "#8fcf6a", "foret": "#62a04e", "village": "#cdbfa5", "montagne": "#9ca88c", "champ": "#b5d26c",
                      "rive": "#cbc29c", "jardin": "#80cf73"},
        "ete": {"pre": "#a9c95c", "foret": "#5f8e40", "village": "#d3c29d", "montagne": "#a8a288", "champ": "#e0c466",
                "rive": "#d9cd9d", "jardin": "#8ec960"},
        "automne": {"pre": "#b5ad5c", "foret": "#9c7b3c", "village": "#cab697", "montagne": "#9d947e", "champ": "#c79a55",
                    "rive": "#c6b690", "jardin": "#a5b152"},
    }
    RELIEF = {"montagne": 0.55, "pre": 0.08, "foret": 0.12, "champ": 0.03, "jardin": 0.02, "village": 0.0, "rive": 0.0}
    NATURE_DU_MILIEU = {"pre": "sentier", "foret": "chemin_de_foret", "village": "ruelle", "montagne": "sentier_de_montagne",
                        "champ": "chemin_de_terre", "rive": "chemin_de_rive", "jardin": "allee"}
    STYLE_CHEMIN = {   # couleur, bord, largeur (monde)
        "sentier": ("#c9a878", "#a3845a", 0.22), "chemin_de_foret": ("#9b7650", "#74563a", 0.26),
        "ruelle": ("#b8b0a4", "#857d72", 0.32), "sentier_de_montagne": ("#aaa59b", "#7f7a72", 0.22),
        "chemin_de_terre": ("#c49a62", "#9b7646", 0.28), "chemin_de_rive": ("#dccfa8", "#ad9f7c", 0.24),
        "allee": ("#e0d6c0", "#b0a48c", 0.26), "pont": ("#a87a4e", "#6e4e30", 0.30), "gue": ("#9aa0a6", "#6f757b", 0.26),
        "rails": ("#8f8579", "#6a6158", 0.34),
    }
    EAU = {"ruisseau": 0.55, "riviere": 0.95}

    # ---------------------------------------------------------------- la scène de la carte
    class Carte:
        def __init__(self, donnees, opts):
            self.d = donnees
            self.plan = donnees["plan"]
            self.g = donnees["graphe"]
            self.opts = opts
            self.saison = self.plan.get("saison") or "ete"
            self.hiver = self.saison == "hiver"
            self.reseau = self.plan.get("reseau") or self.g.get("reseau") or "chemins"
            self.graine = int(self.g.get("graine") or 0)
            empreinte = hashlib.sha256(json.dumps(self.plan, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
            self.rng = random.Random(f"carte-{self.graine}-{empreinte}")
            self.grille = self.plan["grille"]
            self.pts = {p["id"]: p for p in self.g["points"]}
            self.pw = {p["id"]: W(p["x"], p["y"]) for p in self.g["points"]}
            self.segs = []          # (A, B, largeur, id)
            for t in self.g["troncons"]:
                larg = STYLE_CHEMIN["rails" if t["nature"] == "rails" else NATURE_DU_MILIEU[self.milieu_plan(
                    (self.pts[t["a"]]["x"] + self.pts[t["b"]]["x"]) / 2, (self.pts[t["a"]]["y"] + self.pts[t["b"]]["y"]) / 2)]][2]
                self.segs.append((self.pw[t["a"]], self.pw[t["b"]], larg, t["id"]))
            self.eaux = []          # (polyligne monde, largeur, type)
            self.briques = []       # (cx, cy, r, h, id)
            self.occupe = {}
            self.alertes = []
            self.lieux_rendus = {}
            self.briques_repli = []
            self.lot_decor = Lot("decor")
            self.lot_sol = Lot("sol")

        # -- milieux
        def milieu_plan(self, x, y):
            c = min(5, max(0, int(math.floor(x))))
            l = min(5, max(0, int(math.floor(y))))
            return self.grille[l][c]

        def milieu_monde(self, X, Y):
            return self.milieu_plan(X / S, -Y / CY)

        # -- espace libre
        def _cle(self, X, Y):
            return (int(math.floor(X / 0.6)), int(math.floor(Y / 0.6)))

        def occuper(self, X, Y, r):
            self.occupe.setdefault(self._cle(X, Y), []).append((X, Y, r))

        def dist_eau(self, p):
            m = 1e9
            for pts, larg, _ in self.eaux:
                m = min(m, dist_polyligne(p, pts) - larg / 2)
            return m

        def libre(self, X, Y, r, h, marge=0.05, eau_ok=False, sauf_porte=None):
            haut = (X, Y + h * OMBRE)
            for a, b, larg, tid in self.segs:
                if sauf_porte is not None:
                    pa = sauf_porte
                    # on ignore la portion d'un tronçon qui touche la porte (la brique lui fait face)
                    if (abs(a[0] - pa[0]) < 1e-9 and abs(a[1] - pa[1]) < 1e-9) or (abs(b[0] - pa[0]) < 1e-9 and abs(b[1] - pa[1]) < 1e-9):
                        o, q = (a, b) if abs(a[0] - pa[0]) < 1e-9 and abs(a[1] - pa[1]) < 1e-9 else (b, a)
                        lg = math.hypot(q[0] - o[0], q[1] - o[1])
                        if lg < 0.35:
                            continue
                        t = 0.3 / lg
                        a, b = (o[0] + (q[0] - o[0]) * t, o[1] + (q[1] - o[1]) * t), q
                if dist_seg_seg((X, Y), haut, a, b) < r + larg / 2 + marge:
                    return False
            if not eau_ok and self.eaux and self.dist_eau((X, Y)) < r + 0.03:
                return False
            for cx, cy, rb, hb, _ in self.briques:
                if dist_point_seg((cx, cy), (X, Y), haut) < r + rb + 0.22:
                    return False
                # l'objet ne doit pas être caché derrière une brique plus haute (au nord de celle-ci, dans son ombre)
                if dist_point_seg((X, Y), (cx, cy), (cx, cy + hb * OMBRE)) < r * 0.5 + rb * 0.6 and Y > cy:
                    return False
            kx, ky = self._cle(X, Y)
            for i in (kx - 1, kx, kx + 1):
                for j in (ky - 1, ky, ky + 1):
                    for ox, oy, orr in self.occupe.get((i, j), ()):
                        if math.hypot(ox - X, oy - Y) < (r + orr) * 0.82:
                            return False
            return True

        # -- relief du sol (nul près des chemins, de l'eau et des lieux)
        def hauteur(self, X, Y):
            m = self.milieu_monde(X, Y)
            amp = RELIEF.get(m, 0.0)
            if amp <= 0:
                return 0.0
            d = 9.0
            for a, b, larg, _ in self.segs:
                d = min(d, dist_point_seg((X, Y), a, b) - larg / 2)
                if d < 0.3:
                    return 0.0
            if self.eaux:
                d = min(d, self.dist_eau((X, Y)))
            for cx, cy, rb, hb, _ in self.briques:
                d = min(d, math.hypot(X - cx, Y - cy) - rb)
            f = lisser_marche(0.3, 1.1, d)
            return amp * f * (0.55 * bruit(X * 0.9, Y * 0.9, 7) + 0.45 * bruit(X * 2.1, Y * 2.1, 8))

        # ============================================================ éléments linéaires (eau, route)
        def poser_eaux(self):
            for e in self.plan.get("elements") or []:
                if e["type"] not in ("ruisseau", "riviere", "route"):
                    continue      # les rails suivent le graphe (réseau « rails »)
                cases = e["cases"]
                pts = [(c + 0.5, l + 0.5) for c, l in cases]
                # prolongement jusqu'au-delà du bord quand la suite touche un bord de la grille
                for bout, voisin in ((0, 1), (-1, -2)):
                    c, l = cases[bout]
                    if len(cases) > 1:
                        vc, vl = cases[voisin]
                        dc, dl = c - vc, l - vl
                    else:
                        dc, dl = 0, 1
                    sur_bord = c in (0, 5) or l in (0, 5)
                    if sur_bord:
                        if c == 0 and dc <= 0 and not (l in (0, 5) and dl != 0):
                            ext = (-1.6, l + 0.5)
                        elif c == 5 and dc >= 0 and not (l in (0, 5) and dl != 0):
                            ext = (7.6, l + 0.5)
                        elif l == 0:
                            ext = (c + 0.5, -1.6)
                        elif l == 5:
                            ext = (c + 0.5, 7.6)
                        else:
                            ext = None
                        if ext:
                            if bout == 0:
                                pts.insert(0, ext)
                            else:
                                pts.append(ext)
                lisse = chaikin(pts, 3)
                monde = [W(x, y) for x, y in lisse]
                larg = EAU.get(e["type"], 0.5) if e["type"] != "route" else 0.5
                self.eaux.append((monde, larg, e["type"])) if e["type"] != "route" else self.routes_a_poser.append(monde)

        def dessiner_eaux(self):
            L = self.lot_sol
            for pts, larg, typ in self.eaux:
                rive = "#b9c6ce" if self.hiver else "#cdbf98"
                eau = "#7fbfe0" if self.hiver else "#4aa3d8"
                self._ruban(L, Mc(rive, 0.9, 0.12), pts, larg + 0.22, 0.004, 0.25)
                self._ruban(L, M("eau_" + self.saison, eau, rug=0.25 if self.hiver else 0.08, var=0.08, echelle=0.8),
                            pts, larg, 0.008, 0.12)
                # galets ou glaçons le long des rives
                for i in range(0, len(pts) - 1, 2):
                    a, b = pts[i], pts[i + 1]
                    tx, ty = b[0] - a[0], b[1] - a[1]
                    n = math.hypot(tx, ty) or 1
                    nx, ny = -ty / n, tx / n
                    for cote in (-1, 1):
                        if self.rng.random() < 0.5:
                            o = larg / 2 + 0.05 + self.rng.random() * 0.06
                            X, Y = a[0] + nx * o * cote, a[1] + ny * o * cote
                            if self.libre(X, Y, 0.04, 0.04, 0.0, eau_ok=True):
                                L.sphere(Mc("#9fa4a8" if not self.hiver else "#eef4f7", 0.8, 0.1), (X, Y, 0.01),
                                         0.035 + self.rng.random() * 0.03, (1.2, 1, 0.5), 1, lisse=False)
            for pts in self.routes_a_poser:
                self._ruban(L, Mc("#8f8a84", 0.85, 0.08), pts, 0.6, 0.006, 0.0)
                self._ruban(L, Mc("#a9a49c", 0.85, 0.1), pts, 0.5, 0.007, 0.0)

        def _ruban(self, L, mat, pts, larg, z, ondule):
            sommets, faces = [], []
            for i, p in enumerate(pts):
                a = pts[max(0, i - 1)]
                b = pts[min(len(pts) - 1, i + 1)]
                tx, ty = b[0] - a[0], b[1] - a[1]
                n = math.hypot(tx, ty) or 1
                nx, ny = -ty / n, tx / n
                w = larg / 2 * (1 + ondule * (bruit(p[0] * 1.3, p[1] * 1.3, 3) - 0.5))
                sommets += [(p[0] + nx * w, p[1] + ny * w, z), (p[0] - nx * w, p[1] - ny * w, z)]
                if i:
                    k = 2 * i
                    faces.append((k - 2, k - 1, k + 1, k))
            L.poly(mat, sommets, faces, lisse=True)

        # ============================================================ chemins (le long du graphe)
        def dessiner_chemins(self):
            L = Lot("chemins")
            self._couche = 0          # chaque morceau de chemin à sa hauteur : jamais deux faces superposées au même niveau
            for t in self.g["troncons"]:
                A, B = self.pw[t["a"]], self.pw[t["b"]]
                lg = math.hypot(B[0] - A[0], B[1] - A[1])
                n = max(1, int(math.ceil(lg / 0.08)))
                styles = []
                for i in range(n):
                    u = (i + 0.5) / n
                    P = (A[0] + (B[0] - A[0]) * u, A[1] + (B[1] - A[1]) * u)
                    sur_eau = self.eaux and self.dist_eau(P) < 0.07
                    if sur_eau:
                        st = "gue" if t["nature"] == "gue" else "pont"
                    elif t["nature"] == "rails":
                        st = "rails"
                    else:
                        st = NATURE_DU_MILIEU[self.milieu_monde(*P)]
                    styles.append(st)
                # suites de même style
                i = 0
                while i < n:
                    j = i
                    while j + 1 < n and styles[j + 1] == styles[i]:
                        j += 1
                    u0, u1 = i / n, (j + 1) / n
                    P0 = (A[0] + (B[0] - A[0]) * u0, A[1] + (B[1] - A[1]) * u0)
                    P1 = (A[0] + (B[0] - A[0]) * u1, A[1] + (B[1] - A[1]) * u1)
                    self._troncon(L, styles[i], P0, P1, rails_sur_pont=(t["nature"] == "rails"))
                    i = j + 1
            # disques aux points (raccords arrondis)
            for p in self.g["points"]:
                P = self.pw[p["id"]]
                if self.eaux and self.dist_eau(P) < 0.07:
                    continue
                st = "rails" if self.reseau == "rails" else NATURE_DU_MILIEU[self.milieu_monde(*P)]
                coul, bord, larg = self._style(st)
                L.cylindre(Mc(bord, 0.9, 0.1), (P[0], P[1], Z_CHEMIN - 0.0035), larg / 2 + 0.035, 0.006, 20)
                L.cylindre(Mc(coul, 0.9, 0.14, echelle=4.0), (P[0], P[1], Z_CHEMIN - 0.002), larg / 2, 0.005, 20)
            L.finir("bas")

        def _style(self, st):
            coul, bord, larg = STYLE_CHEMIN[st]
            if self.hiver and st not in ("pont", "rails", "gue"):
                coul, bord = assombrir(coul, 0.12), assombrir(bord, 0.08)
            return coul, bord, larg

        def _troncon(self, L, st, P0, P1, rails_sur_pont=False):
            coul, bord, larg = self._style(st)
            self._couche += 1
            dz = 0.0004 * (self._couche % 10)
            dx, dy = P1[0] - P0[0], P1[1] - P0[1]
            lg = math.hypot(dx, dy)
            if lg < 1e-6:
                return
            ang = math.atan2(dy, dx)
            ux, uy = dx / lg, dy / lg
            mx, my = (P0[0] + P1[0]) / 2, (P0[1] + P1[1]) / 2
            if st in ("pont",):
                # tablier de planches, garde-corps, déborde un peu sur les rives
                ext = lg + 0.16
                n = max(2, int(ext / 0.085))
                for k in range(n):
                    u = -ext / 2 + (k + 0.5) * ext / n
                    L.boite(Mc("#a87a4e" if k % 2 else "#9a6d44", 0.85, 0.12), (mx + ux * u, my + uy * u, 0.05),
                            (0.075, larg + 0.08, 0.035), ang)
                for cote in (-1, 1):
                    ox, oy = -uy * (larg / 2 + 0.05) * cote, ux * (larg / 2 + 0.05) * cote
                    L.boite(Mc("#7a5434", 0.8, 0.1), (mx + ox, my + oy, 0.13), (ext, 0.03, 0.03), ang)
                    for k in range(int(ext / 0.25) + 1):
                        u = -ext / 2 + k * ext / max(1, int(ext / 0.25))
                        L.boite(Mc("#7a5434", 0.8, 0.1), (mx + ox + ux * u, my + oy + uy * u, 0.09), (0.035, 0.035, 0.1), ang)
                if rails_sur_pont:
                    self._rails(L, P0, P1, ang, ux, uy, lg, z=0.075, ballast=False)
                return
            if st == "gue":
                n = max(2, int(lg / 0.12))
                for k in range(n + 1):
                    u = k / n
                    X, Y = P0[0] + dx * u, P0[1] + dy * u
                    L.sphere(Mc("#b2b6ba", 0.7, 0.1), (X, Y, 0.02), 0.075, (1.2, 1, 0.45), 1, rz=ang + k, lisse=False)
                return
            L.boite(Mc(bord, 0.9, 0.1), (mx, my, Z_CHEMIN - 0.008 + dz), (lg, larg + 0.07, 0.006), ang)
            L.boite(Mc(coul, 0.9, 0.14, echelle=4.0), (mx, my, Z_CHEMIN - 0.004 + dz), (lg, larg, 0.006), ang)
            if st == "rails":
                self._rails(L, P0, P1, ang, ux, uy, lg, z=Z_CHEMIN)
            elif st == "ruelle":
                # pavés : petites dalles posées sur la ruelle
                n = int(lg / 0.09)
                for k in range(n):
                    u = (k + 0.5) / max(1, n)
                    for o in (-0.09, 0.0, 0.09):
                        if self.rng.random() < 0.55:
                            X, Y = P0[0] + dx * u - uy * o, P0[1] + dy * u + ux * o
                            L.boite(Mc(assombrir(coul, 0.08 + 0.1 * self.rng.random()), 0.85, 0.05),
                                    (X, Y, Z_CHEMIN), (0.07, 0.07, 0.006), ang)
            elif st == "allee":
                # bordure de petites pierres
                n = int(lg / 0.11)
                for k in range(n):
                    u = (k + 0.5) / max(1, n)
                    for cote in (-1, 1):
                        X = P0[0] + dx * u - uy * (larg / 2 + 0.02) * cote
                        Y = P0[1] + dy * u + ux * (larg / 2 + 0.02) * cote
                        L.sphere(Mc("#f2efe6", 0.7, 0.05), (X, Y, Z_CHEMIN), 0.025, (1.3, 1, 0.6), 1)

        def _rails(self, L, P0, P1, ang, ux, uy, lg, z, ballast=True):
            n = max(1, int(lg / 0.11))
            for k in range(n):
                u = (k + 0.5) / n
                X, Y = P0[0] + (P1[0] - P0[0]) * u, P0[1] + (P1[1] - P0[1]) * u
                L.boite(Mc("#6b4a33", 0.85, 0.1), (X, Y, z + 0.006), (0.05, 0.28, 0.02), ang)
            mx, my = (P0[0] + P1[0]) / 2, (P0[1] + P1[1]) / 2
            for cote in (-1, 1):
                ox, oy = -uy * 0.08 * cote, ux * 0.08 * cote
                L.boite(M("rail_acier", "#b9bcc2", rug=0.35, var=0.0, metal=0.8), (mx + ox, my + oy, z + 0.026),
                        (lg + 0.02, 0.022, 0.026), ang)

        # ============================================================ lieux (briques)
        GABARIT = {   # rayon, hauteur (monde, échelle 1)
            "maison": (0.62, 1.25), "boulangerie": (0.66, 1.3), "ferme": (0.82, 1.2), "moulin": (0.55, 1.95),
            "gare": (0.85, 0.95), "cabane": (0.46, 0.8), "terrier": (0.5, 0.38), "haie": (0.62, 0.42),
            "boite_aux_lettres": (0.24, 0.8), "place": (0.25, 0.6), "nid": (0.34, 0.28), "arbre": (0.55, 1.8),
            "pont": (0.0, 0.0),
        }

        def poser_lieux(self):
            etapes = [e["lieu"] for e in self.plan.get("etapes") or []]
            # les lieux d'étape d'abord (ils choisissent leur place en premier)
            ordre = sorted(self.plan["lieux"], key=lambda l: (0 if l["id"] in etapes else 1, self.plan["lieux"].index(l)))
            portes = {p["lieu"]: p["id"] for p in self.g["points"] if p.get("lieu")}
            for l in ordre:
                pid = portes.get(l["id"])
                P = self.pw[pid] if pid else W(l["case"][0] + 0.5, l["case"][1] + 0.5)
                self._poser_lieu(l, P, pid)
            for l in self.plan["lieux"]:
                if l.get("signe"):
                    self._poser_signe(l, self.lieux_rendus[l["id"]], l["signe"])

        def _directions_libres(self, P, pid):
            """Angles (monde) des tronçons qui partent de la porte."""
            angs = []
            if pid is None:
                return angs
            for t in self.g["troncons"]:
                if pid in (t["a"], t["b"]):
                    q = self.pw[t["b"] if t["a"] == pid else t["a"]]
                    angs.append(math.atan2(q[1] - P[1], q[0] - P[0]))
            return angs

        def _placer(self, P, pid, r, h, preferer_nord=True, d_sup=0.22, nom=""):
            """Centre, échelle et rotation d'une brique autour de sa porte, loin des chemins, face à la porte."""
            angs = self._directions_libres(P, pid)
            meilleur = None
            essais = [(e, ex) for ex in (50, 30, 15) for e in (1.0, 0.9, 0.8, 0.7, 0.6)]
            for e, ex in essais:
                for k in range(16):
                    a = math.pi / 2 + ((k + 1) // 2) * (math.pi / 8) * (1 if k % 2 else -1)
                    if angs:
                        ecart = min(abs((a - g + math.pi) % (2 * math.pi) - math.pi) for g in angs)
                        if ecart < math.radians(ex):
                            continue
                    dd = r * e + d_sup
                    cx, cy = P[0] + math.cos(a) * dd, P[1] + math.sin(a) * dd
                    gx, gy = cx / S, -cy / CY
                    if not (0.08 < gx < 5.92 and 0.05 < gy < 5.95):
                        continue
                    # le haut de la brique doit rester dans le cadre (la hauteur monte à l'écran)
                    haut_ecran = gy - r * e / CY - h * e * math.cos(INCL) / S
                    if haut_ecran < -MARGE_CADRE + 0.02 or gx - r * e / S < -MARGE_CADRE + 0.02 or gx + r * e / S > 6 + MARGE_CADRE - 0.02:
                        continue
                    if self.libre(cx, cy, r * e * 0.85, h * e, 0.03, sauf_porte=P):
                        nord = math.sin(a)
                        score = e * 3 + 0.3 * nord
                        if meilleur is None or score > meilleur[0]:
                            meilleur = (score, cx, cy, e, a)
                if meilleur is not None:
                    break
            if meilleur is None:
                # aucune place entièrement libre : la plus éloignée des chemins, réduite
                e = 0.6
                choix = None
                for k in range(24):
                    a = k * math.pi / 12
                    dd = r * e + d_sup
                    x, y = P[0] + math.cos(a) * dd, P[1] + math.sin(a) * dd
                    marge = min(dist_seg_seg((x, y), (x, y + h * e * OMBRE), sa, sb) - larg / 2 for sa, sb, larg, _ in self.segs)
                    if choix is None or marge > choix[0]:
                        choix = (marge, x, y)
                _, cx, cy = choix
                self.alertes.append(f"lieu « {nom} » : aucune place sans chemin devant ; posé au plus loin des chemins, réduit")
            else:
                _, cx, cy, e, a = meilleur
                if e < 0.85:
                    self.alertes.append(f"lieu « {nom} » : brique réduite à {e:.0%} pour laisser passer les chemins")
            rz = math.atan2(P[0] - cx, -(P[1] - cy))
            return cx, cy, e, rz

        def _poser_lieu(self, l, P, pid):
            code = l["brique"]
            nom = l["nom"]
            L = Lot("lieu_" + l["id"])
            if code == "pont":
                self._brique_pont(L, P)
                info = {"centre": P, "r": 0.5, "h": 0.25, "e": 1.0}
            elif code == "place":
                L.cylindre(Mc("#cbc3b5" if not self.hiver else "#d8d4cd", 0.9, 0.12), (P[0], P[1], 0.002), 0.62, 0.008, 40)
                cx, cy, e, rz = self._placer(P, pid, 0.25, 0.65, d_sup=0.42, nom=nom)
                self._fontaine(L, Repere(cx, cy, rz, e))
                info = {"centre": (cx, cy), "r": 0.25 * e, "h": 0.65 * e, "e": e}
            elif code in self.GABARIT:
                r, h = self.GABARIT[code]
                variante = self._variante_arbre(l) if code == "arbre" else None
                if variante == "lisiere":
                    r, h = 0.8, 1.7
                elif variante == "tronc_creux":
                    r, h = 0.5, 0.45
                elif variante == "colline":
                    r, h = 0.75, 1.5
                cx, cy, e, rz = self._placer(P, pid, r, h, nom=nom, d_sup=0.12 if code in ("boite_aux_lettres", "nid") else 0.22)
                R = Repere(cx, cy, rz, e * (1.5 if code == "boite_aux_lettres" else 1.0))
                getattr(self, "_brique_" + code)(L, R, variante)
                info = {"centre": (cx, cy), "r": r * e, "h": h * e, "e": e}
            else:
                self.briques_repli.append(l["id"])
                cx, cy, e, rz = self._placer(P, pid, 0.3, 0.7, nom=nom)
                self._brique_repere(L, Repere(cx, cy, rz, e))
                info = {"centre": (cx, cy), "r": 0.3 * e, "h": 0.7 * e, "e": e, "porte": P}
                if not l.get("signe"):
                    l = dict(l, signe="etoile")
                    self.lieux_rendus[l["id"]] = info
                    self._poser_signe(l, info, "etoile")
            if code != "pont" and info["r"] > 0:
                self._socle(self.lot_sol, info["centre"], info["r"], P)
            L.finir("haut", biseau=0.012)
            if info["r"] > 0:
                self.briques.append((info["centre"][0], info["centre"][1], info["r"], info["h"], l["id"]))
            info["porte"] = P
            self.lieux_rendus[l["id"]] = info

        def _socle(self, L, c, r, P):
            """Socle clair (sol tassé) sous la brique et jusqu'à sa porte : le lieu se détache du décor."""
            coul = "#cbbfa9" if self.hiver else "#d8c798"
            bord = assombrir(coul, 0.18)
            L.cylindre(Mc(bord, 0.9, 0.1), (c[0], c[1], 0.0), r + 0.2, 0.008, 40)
            L.cylindre(Mc(coul, 0.9, 0.14, echelle=3.0), (c[0], c[1], 0.0), r + 0.15, 0.011, 40)
            # passage du socle à la porte
            dx, dy = P[0] - c[0], P[1] - c[1]
            lg = math.hypot(dx, dy)
            n = int(lg / 0.1)
            for i in range(1, n + 1):
                u = i / (n + 1)
                L.cylindre(Mc(coul, 0.9, 0.14, echelle=3.0), (c[0] + dx * u, c[1] + dy * u, 0.0), 0.15, 0.0095 + 0.0003 * (i % 3), 20)

        def _variante_arbre(self, l):
            t = (l["nom"] + " " + l["id"]).lower()
            for mot, v in (("lisi", "lisiere"), ("tronc", "tronc_creux"), ("colline", "colline"), ("sapin", "sapin"),
                           ("chêne", "chene"), ("chene", "chene"), ("for", "lisiere")):
                if mot in t:
                    return v
            return "chene" if not self.hiver else "sapin"

        # -- briques
        def _neige(self, L, c, r, ech=(1, 1, 0.35)):
            if self.hiver:
                L.sphere(Mc("#f7fafc", 0.6, 0.04), c, r, ech, 2)

        def _brique_maison(self, L, R, v=None, mur="#f3e3c3", toit_c="#c8553d"):
            L.boite(Mc(mur, 0.85, 0.08), R.p(0, 0, 0.32), R.d(0.95, 0.72, 0.64), R.rz)
            toit(L, Mc(toit_c, 0.7, 0.1), R, 0, 0, 0.64, 0.95, 0.72, 0.45)
            if self.hiver:
                toit(L, Mc("#f7fafc", 0.6, 0.04), R, 0, 0, 0.66, 0.97, 0.74, 0.45, debord=0.07)
            L.boite(Mc("#7a4a2c", 0.7, 0.05), R.p(0, -0.365, 0.2), R.d(0.2, 0.04, 0.38), R.rz)          # porte
            L.sphere(Mc("#e0b040", 0.3, 0.0, metal=0.6), R.p(0.06, -0.39, 0.2), 0.018 * R.e)
            for x in (-0.3, 0.3):
                L.boite(M("vitre", "#ffe9a8", rug=0.3, var=0.0, emission=0.6), R.p(x, -0.365, 0.4), R.d(0.16, 0.03, 0.16), R.rz)
                L.boite(Mc("#ffffff", 0.6, 0.0), R.p(x, -0.37, 0.4), R.d(0.2, 0.02, 0.2), R.rz)
            L.boite(Mc("#9b4a3a", 0.8, 0.1), R.p(0.28, 0.12, 1.0), R.d(0.13, 0.13, 0.4), R.rz)          # cheminée
            if self.hiver:
                L.boite(Mc("#f7fafc", 0.6, 0.04), R.p(0.28, 0.12, 1.21), R.d(0.15, 0.15, 0.04), R.rz)
            # petit perron et buissons
            L.boite(Mc("#bdb5a6", 0.9, 0.1), R.p(0, -0.46, 0.02), R.d(0.32, 0.16, 0.04), R.rz)
            for x in (-0.52, 0.52):
                L.sphere(Mc("#4f8f45" if not self.hiver else "#5d7f66", 0.8, 0.1), R.p(x, -0.25, 0.08), 0.11 * R.e, (1, 1, 0.85))
                self._neige(L, R.p(x, -0.25, 0.15), 0.08 * R.e)

        def _brique_boulangerie(self, L, R, v=None):
            self._brique_maison(L, R, v, mur="#f6d9a8", toit_c="#a8553a")
            # auvent rayé
            for k in range(6):
                L.boite(Mc("#d63a3c" if k % 2 else "#fbf3e6", 0.8, 0.05), R.p(-0.4 + k * 0.16, -0.46, 0.58),
                        R.d(0.16, 0.22, 0.03), R.rz, rx=math.radians(-22))
            # enseigne : un pain doré
            L.tige(Mc("#5c3b24", 0.7, 0.05), R.p(0.5, -0.36, 0.62), R.p(0.5, -0.56, 0.62), 0.012 * R.e)
            L.sphere(Mc("#e0a24c", 0.6, 0.1), R.p(0.5, -0.56, 0.52), 0.09 * R.e, (1.4, 0.7, 0.7))
            for k in (-1, 0, 1):
                L.boite(Mc("#b9773a", 0.6, 0.05), R.p(0.5 + k * 0.05, -0.6, 0.56), R.d(0.015, 0.02, 0.05), R.rz)

        def _brique_cabane(self, L, R, v=None):
            for k in range(5):
                L.tige(Mc("#8a5a3b" if k % 2 else "#7a4e32", 0.85, 0.12), R.p(-0.36, -0.28, 0.06 + k * 0.1),
                       R.p(0.36, -0.28, 0.06 + k * 0.1), 0.05 * R.e)
                L.tige(Mc("#8a5a3b", 0.85, 0.12), R.p(-0.36, 0.28, 0.06 + k * 0.1), R.p(0.36, 0.28, 0.06 + k * 0.1), 0.05 * R.e)
                L.tige(Mc("#7a4e32", 0.85, 0.12), R.p(-0.36, -0.28, 0.06 + k * 0.1), R.p(-0.36, 0.28, 0.06 + k * 0.1), 0.05 * R.e)
                L.tige(Mc("#7a4e32", 0.85, 0.12), R.p(0.36, -0.28, 0.06 + k * 0.1), R.p(0.36, 0.28, 0.06 + k * 0.1), 0.05 * R.e)
            toit(L, Mc("#5a4632", 0.85, 0.12), R, 0, 0, 0.5, 0.8, 0.66, 0.3)
            if self.hiver:
                toit(L, Mc("#f7fafc", 0.6, 0.04), R, 0, 0, 0.52, 0.82, 0.68, 0.3, debord=0.07)
            L.boite(Mc("#3b2a1e", 0.9, 0.0), R.p(0, -0.31, 0.2), R.d(0.2, 0.02, 0.32), R.rz)
            L.cylindre(Mc("#a07850", 0.9, 0.1), R.p(0.5, -0.1, 0), 0.08 * R.e, 0.12 * R.e, 10)      # bûches
            L.cylindre(Mc("#a07850", 0.9, 0.1), R.p(0.5, 0.06, 0), 0.08 * R.e, 0.12 * R.e, 10)

        def _brique_ferme(self, L, R, v=None):
            L.boite(Mc("#b8453a", 0.85, 0.08), R.p(0, 0, 0.36), R.d(1.0, 0.75, 0.72), R.rz)
            toit(L, Mc("#6e6a66", 0.75, 0.08), R, 0, 0, 0.72, 1.0, 0.75, 0.42)
            if self.hiver:
                toit(L, Mc("#f7fafc", 0.6, 0.04), R, 0, 0, 0.74, 1.02, 0.77, 0.42, debord=0.07)
            L.boite(Mc("#f4efe6", 0.7, 0.0), R.p(0, -0.385, 0.27), R.d(0.42, 0.03, 0.52), R.rz)
            L.boite(Mc("#8a3a30", 0.8, 0.05), R.p(0, -0.395, 0.25), R.d(0.36, 0.03, 0.46), R.rz)
            L.boite(Mc("#f4efe6", 0.7, 0.0), R.p(0, -0.41, 0.25), R.d(0.36, 0.02, 0.035), R.rz)   # traverses blanches
            L.boite(Mc("#f4efe6", 0.7, 0.0), R.p(0, -0.41, 0.25), R.d(0.035, 0.02, 0.46), R.rz)
            L.cylindre(Mc("#d8d2c6", 0.6, 0.06), R.p(0.68, 0.12, 0), 0.2 * R.e, 0.95 * R.e, 20)            # silo
            L.sphere(Mc("#8f9aa3", 0.4, 0.05, metal=0.4), R.p(0.68, 0.12, 0.95), 0.2 * R.e, (1, 1, 0.7))
            for k in range(5):   # barrière
                L.boite(Mc("#f1e9da", 0.8, 0.05), R.p(-0.7, -0.45 + k * 0.2, 0.09), R.d(0.03, 0.03, 0.18), R.rz)
            L.boite(Mc("#f1e9da", 0.8, 0.05), R.p(-0.7, -0.05, 0.14), R.d(0.02, 0.85, 0.03), R.rz)
            self._neige(L, R.p(0.68, 0.12, 1.06), 0.14 * R.e, (1, 1, 0.5))

        def _brique_moulin(self, L, R, v=None):
            L.cylindre(Mc("#efe6d6", 0.85, 0.08), R.p(0, 0, 0), 0.34 * R.e, 1.1 * R.e, 24, r2=0.25 * R.e)
            L.cylindre(Mc("#9a4b38", 0.7, 0.08), R.p(0, 0, 1.1), 0.3 * R.e, 0.35 * R.e, 24, r2=0.0)
            if self.hiver:
                L.cylindre(Mc("#f7fafc", 0.6, 0.04), R.p(0, 0, 1.25), 0.2 * R.e, 0.22 * R.e, 24, r2=0.0)
            L.boite(Mc("#6b4329", 0.8, 0.05), R.p(0, -0.32, 0.18), R.d(0.18, 0.06, 0.34), R.rz)
            L.boite(M("vitre", "#ffe9a8", rug=0.3, var=0.0, emission=0.6), R.p(0, -0.29, 0.7), R.d(0.1, 0.04, 0.12), R.rz)
            moyeu = R.p(0, -0.34, 1.02)
            L.sphere(Mc("#5c3b24", 0.7, 0.05), moyeu, 0.05 * R.e)
            for k in range(4):
                a = math.radians(45 + 90 * k + 12)
                bout = R.p(0.75 * math.cos(a), -0.36, 1.02 + 0.75 * math.sin(a))
                L.tige(Mc("#6b4329", 0.8, 0.05), moyeu, bout, 0.018 * R.e)
            for k in range(4):     # pales : panneaux tournés le long de leur bras
                a = math.radians(45 + 90 * k + 12)
                c = Vector(R.p(0.45 * math.cos(a), -0.37, 1.02 + 0.45 * math.sin(a)))
                m = Matrix.Translation(c) @ Matrix.Rotation(R.rz, 4, "Z") @ Matrix.Rotation(-(a - math.pi / 2), 4, "Y") \
                    @ Matrix.Diagonal((0.17 * R.e, 0.015 * R.e, 0.52 * R.e, 1))
                bmesh.ops.create_cube(L.bm(Mc("#f4efe6", 0.8, 0.05)), size=1.0, matrix=m)

        def _brique_gare(self, L, R, v=None):
            # le quai longe la voie : la porte est devant (sur les rails), le quai derrière
            L.boite(Mc("#d9cfbd", 0.9, 0.08), R.p(0, -0.05, 0.06), R.d(1.3, 0.34, 0.12), R.rz)
            L.boite(Mc("#f2c53d", 0.7, 0.0), R.p(0, -0.21, 0.121), R.d(1.3, 0.03, 0.004), R.rz)
            L.boite(Mc("#f0dfc0", 0.85, 0.08), R.p(0, 0.32, 0.3), R.d(0.85, 0.38, 0.6), R.rz)
            toit(L, Mc("#3f6fa8", 0.7, 0.08), R, 0, 0.32, 0.6, 0.85, 0.38, 0.28)
            if self.hiver:
                toit(L, Mc("#f7fafc", 0.6, 0.04), R, 0, 0.32, 0.62, 0.87, 0.4, 0.28, debord=0.07)
            L.boite(Mc("#5c3b24", 0.7, 0.05), R.p(-0.18, 0.12, 0.25), R.d(0.16, 0.03, 0.3), R.rz)
            for x in (0.1, 0.3):
                L.boite(M("vitre", "#ffe9a8", rug=0.3, var=0.0, emission=0.6), R.p(x, 0.12, 0.38), R.d(0.12, 0.03, 0.14), R.rz)
            # marquise sur poteaux
            for x in (-0.5, 0.0, 0.5):
                L.tige(Mc("#3f6fa8", 0.5, 0.0), R.p(x, -0.1, 0.12), R.p(x, -0.1, 0.55), 0.018 * R.e)
            L.boite(Mc("#3f6fa8", 0.6, 0.05), R.p(0, -0.07, 0.57), R.d(1.25, 0.32, 0.03), R.rz, rx=math.radians(8))
            self._neige(L, R.p(0, -0.07, 0.6), 0.6 * R.e, (1, 0.25, 0.06))
            L.cylindre(Mc("#ffffff", 0.4, 0.0), R.p(0.32, 0.12, 0.66), 0.07 * R.e, 0.02 * R.e, 20)   # horloge
            L.tige(Mc("#333333", 0.5, 0.0), R.p(0.6, -0.15, 0.12), R.p(0.6, -0.15, 0.5), 0.012 * R.e)   # lanterne
            L.sphere(M("lampe", "#ffd27a", rug=0.3, var=0.0, emission=2.0), R.p(0.6, -0.15, 0.52), 0.04 * R.e)

        def _brique_terrier(self, L, R, v=None):
            herbe = "#6d9a4a" if not self.hiver else "#8a9a6a"
            L.sphere(Mc(herbe, 0.9, 0.12), R.p(0, 0.05, 0.0), 0.5 * R.e, (1, 0.85, 0.55))
            self._neige(L, R.p(0, 0.12, 0.17), 0.36 * R.e, (1, 0.8, 0.3))
            L.sphere(Mc("#8a6a4a", 0.95, 0.1), R.p(0, -0.3, 0.1), 0.2 * R.e, (1.1, 0.5, 0.75))
            L.sphere(Mc("#2a1d14", 0.95, 0.0), R.p(0, -0.36, 0.11), 0.15 * R.e, (1.0, 0.4, 0.8))
            for x in (-0.3, 0.32):
                L.tige(Mc("#6b4a33", 0.9, 0.05), R.p(x, -0.25, 0.12), R.p(x * 1.4, -0.42, 0.0), 0.025 * R.e)
            L.sphere(Mc("#5f8a44" if not self.hiver else "#5d7f66", 0.8, 0.1), R.p(0.3, 0.25, 0.3), 0.12 * R.e)
            L.tige(Mc("#7a5a3a", 0.8, 0.05), R.p(-0.15, 0.2, 0.25), R.p(-0.15, 0.2, 0.55), 0.015 * R.e)
            L.sphere(Mc("#d63a3c", 0.6, 0.05), R.p(-0.15, 0.2, 0.55), 0.04 * R.e, (1, 1, 0.6))   # petit fanion rond

        def _brique_haie(self, L, R, v=None):
            vert = "#4a8a40" if not self.hiver else "#4f7a5a"
            for k in range(6):
                x = -0.55 + k * 0.22
                L.sphere(Mc(vert, 0.85, 0.12), R.p(x, 0, 0.2), 0.16 * R.e, (1, 0.9, 1.25))
                self._neige(L, R.p(x, 0, 0.36), 0.12 * R.e, (1, 0.9, 0.3))
            if not self.hiver:
                for k in range(5):
                    L.sphere(Mc("#d63a3c", 0.5, 0.0), R.p(-0.45 + k * 0.22, -0.13, 0.25 + 0.05 * (k % 2)), 0.025 * R.e)

        def _brique_boite_aux_lettres(self, L, R, v=None):
            L.tige(Mc("#5c3b24", 0.8, 0.05), R.p(0, 0, 0), R.p(0, 0, 0.38), 0.025 * R.e)
            L.boite(Mc("#d63a3c", 0.6, 0.05), R.p(0, 0, 0.45), R.d(0.18, 0.26, 0.15), R.rz)
            L.tige(Mc("#d63a3c", 0.6, 0.05), R.p(0, -0.13, 0.525), R.p(0, 0.13, 0.525), 0.09 * R.e, segs=20)
            L.boite(Mc("#f2c53d", 0.5, 0.0), R.p(0.1, 0.05, 0.56), R.d(0.015, 0.03, 0.14), R.rz)     # fanion
            L.boite(Mc("#2b2b30", 0.8, 0.0), R.p(0, -0.131, 0.48), R.d(0.1, 0.01, 0.02), R.rz)      # fente
            self._neige(L, R.p(0, 0, 0.6), 0.12 * R.e, (0.8, 1.1, 0.25))

        def _brique_nid(self, L, R, v=None):
            L.tore(Mc("#9a7448", 0.95, 0.15), R.p(0, 0, 0.08), 0.2 * R.e, 0.08 * R.e)
            L.cylindre(Mc("#7a5a38", 0.95, 0.1), R.p(0, 0, 0.0), 0.2 * R.e, 0.07 * R.e, 20)
            for k in range(10):
                a = k * 0.63
                L.tige(Mc("#c9a660", 0.9, 0.1), R.p(0.26 * math.cos(a), 0.26 * math.sin(a), 0.1),
                       R.p(0.3 * math.cos(a + 0.5), 0.3 * math.sin(a + 0.5), 0.16), 0.008 * R.e)
            for k in range(3):
                L.sphere(Mc("#f4efe6" if k else "#bfe3f2", 0.5, 0.0), R.p(-0.06 + k * 0.06, 0.02 * k, 0.1), 0.045 * R.e, (0.8, 0.8, 1.1))

        def _brique_arbre(self, L, R, v=None):
            if v == "sapin":
                self.sapin(L, R.p(0, 0, 0), 1.8 * R.e)
            elif v == "lisiere":
                for x, y, h in ((-0.45, 0.1, 1.5), (0.1, 0.25, 1.8), (0.55, 0.0, 1.4)):
                    self.sapin(L, R.p(x, y, 0), h * R.e) if self.hiver or x > 0 else self.feuillu(L, R.p(x, y, 0), h * R.e)
            elif v == "tronc_creux":
                a, b = R.p(-0.45, 0.05, 0.17), R.p(0.45, 0.05, 0.17)
                L.tige(Mc("#7a5234", 0.9, 0.12), a, b, 0.17 * R.e, 16)
                L.sphere(Mc("#2a1d14", 0.95, 0.0), R.p(-0.46, 0.05, 0.17), 0.13 * R.e, (0.3, 1, 1))
                L.tige(Mc("#c9a070", 0.9, 0.05), R.p(0.452, 0.05, 0.17), R.p(0.47, 0.05, 0.17), 0.15 * R.e, 16)
                self._neige(L, R.p(0, 0.05, 0.33), 0.4 * R.e, (1.1, 0.35, 0.15))
                L.sphere(Mc("#4f8a44", 0.8, 0.1), R.p(0.1, 0.05, 0.36), 0.06 * R.e, (1.5, 1, 0.4))
                # le tronc creux est vu de face : on oriente son ouverture vers la porte
            elif v == "colline":
                L.sphere(Mc("#7aa056" if not self.hiver else "#8fa070", 0.9, 0.12), R.p(0, 0.1, -0.05), 0.75 * R.e, (1, 0.85, 0.45))
                self._neige(L, R.p(0, 0.15, 0.16), 0.55 * R.e, (1, 0.8, 0.3))
                self.feuillu(L, R.p(0.05, 0.15, 0.28), 1.1 * R.e) if not self.hiver else self.sapin(L, R.p(0.05, 0.15, 0.28), 1.1 * R.e)
            else:
                self.feuillu(L, R.p(0, 0, 0), 1.8 * R.e, gros=True)

        def _brique_pont(self, L, P):
            # pont de pierre en dos d'âne, en travers de l'eau la plus proche
            best, ang = 1e9, 0.0
            for pts, larg, _ in self.eaux:
                for i in range(len(pts) - 1):
                    d = dist_point_seg(P, pts[i], pts[i + 1])
                    if d < best:
                        best = d
                        ang = math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0]) + math.pi / 2
            R = Repere(P[0], P[1], ang - math.pi / 2)
            pierre = Mc("#c9c0b0", 0.85, 0.12)
            # tablier bas (le héros y passe dans tous les sens : rien de haut sur le passage)
            for k in range(7):
                u = -0.6 + k * 0.2
                z = 0.03 + 0.025 * math.cos(u / 0.6 * math.pi / 2)
                L.boite(pierre, R.p(u, 0, z - 0.01), R.d(0.21, 0.7, 0.04), R.rz)
            for x in (-0.66, 0.66):
                for y in (-0.36, 0.36):
                    L.cylindre(Mc("#b3aa9a", 0.85, 0.12), R.p(x, y, 0), 0.05, 0.09, 12)
                    self._neige(L, R.p(x, y, 0.09), 0.05, (1, 1, 0.5))

        def _fontaine(self, L, R):
            L.cylindre(Mc("#bfb6a6", 0.8, 0.1), R.p(0, 0, 0), 0.25 * R.e, 0.14 * R.e, 24)
            L.cylindre(Mc("#9fd3ea" if not self.hiver else "#dff1f8", 0.15, 0.04), R.p(0, 0, 0.13), 0.21 * R.e, 0.012 * R.e, 24)
            L.cylindre(Mc("#bfb6a6", 0.8, 0.1), R.p(0, 0, 0.14), 0.05 * R.e, 0.32 * R.e, 12)
            L.cylindre(Mc("#bfb6a6", 0.8, 0.1), R.p(0, 0, 0.42), 0.12 * R.e, 0.05 * R.e, 16)
            L.sphere(Mc("#bfb6a6", 0.8, 0.1), R.p(0, 0, 0.52), 0.05 * R.e)
            for x in (-0.42, 0.42):     # deux lanternes
                L.tige(Mc("#333333", 0.5, 0.0), R.p(x, 0.05, 0), R.p(x, 0.05, 0.55), 0.012 * R.e)
                L.sphere(M("lampe", "#ffd27a", rug=0.3, var=0.0, emission=2.0), R.p(x, 0.05, 0.58), 0.04 * R.e)

        def _brique_repere(self, L, R):
            """Lieu sans brique au catalogue rendu : petit kiosque rond (le signe dit ce que c'est)."""
            L.cylindre(Mc("#d8cfbf", 0.9, 0.1), R.p(0, 0, 0), 0.3 * R.e, 0.06 * R.e, 20)
            for k in range(6):
                a = k * math.pi / 3
                L.tige(Mc("#f4efe6", 0.6, 0.0), R.p(0.24 * math.cos(a), 0.24 * math.sin(a), 0.06),
                       R.p(0.24 * math.cos(a), 0.24 * math.sin(a), 0.45), 0.02 * R.e)
            L.cylindre(Mc("#6fa3c8", 0.7, 0.08), R.p(0, 0, 0.45), 0.34 * R.e, 0.25 * R.e, 6, r2=0.0, lisse=False)

        # -- signe (pictogramme sur panneau)
        def _poser_signe(self, l, info, signe):
            P = info["porte"]
            c = info["centre"]
            meilleur = None
            for k in range(12):
                a = k * math.pi / 6
                for dd in (0.42, 0.55, 0.7):
                    X, Y = P[0] + math.cos(a) * dd, P[1] + math.sin(a) * dd
                    if math.hypot(X - c[0], Y - c[1]) < info["r"] + 0.12:
                        continue
                    if self.libre(X, Y, 0.1, 0.6, 0.03):
                        sc = -abs(dd - 0.5) + 0.2 * math.sin(a)
                        if meilleur is None or sc > meilleur[0]:
                            meilleur = (sc, X, Y)
            if meilleur is None:
                self.alertes.append(f"lieu « {l['nom']} » : pas de place pour son signe « {signe} »")
                return
            _, X, Y = meilleur
            L = Lot("signe_" + l["id"])
            R = Repere(X, Y, 0.0)
            L.tige(Mc("#6b4a33", 0.8, 0.05), R.p(0, 0, 0), R.p(0, 0, 0.42), 0.02)
            incl = math.radians(-30)
            fond = Mc("#2f5f8f" if signe in ("flocon", "lune", "etoile") else "#f4efe6", 0.6, 0.0)
            L.boite(fond, R.p(0, 0, 0.5), (0.3, 0.04, 0.24), 0.0, rx=incl)
            L.boite(Mc("#6b4a33", 0.8, 0.0), R.p(0, 0.004, 0.5), (0.33, 0.035, 0.27), 0.0, rx=incl)
            self._pictogramme(L, signe, Vector(R.p(0, -0.03, 0.5)), incl)
            L.finir("haut")
            self.occuper(X, Y, 0.12)
            self.briques.append((X, Y, 0.1, 0.6, "signe_" + l["id"]))

        def _pictogramme(self, L, signe, c, incl):
            rot = Matrix.Rotation(incl, 4, "X")

            def pt(x, z):
                return c + (rot @ Vector((x, -0.012, z)).to_4d()).to_3d()

            def barre(mat, x0, z0, x1, z1, ep=0.022):
                L.tige(mat, pt(x0, z0), pt(x1, z1), ep / 2, segs=8)

            if signe == "flocon":
                m = Mc("#ffffff", 0.4, 0.0)
                for k in range(3):
                    a = k * math.pi / 3
                    barre(m, -0.09 * math.cos(a), -0.09 * math.sin(a), 0.09 * math.cos(a), 0.09 * math.sin(a))
            elif signe in ("coeur",):
                m = Mc("#d63a3c", 0.5, 0.0)
                L.sphere(m, pt(-0.03, 0.02), 0.04, (1, 0.4, 1))
                L.sphere(m, pt(0.03, 0.02), 0.04, (1, 0.4, 1))
                L.sphere(m, pt(0.0, -0.03), 0.045, (1, 0.4, 1.0))
            elif signe in ("pomme", "soleil", "lune", "fleur", "cadeau", "gateau", "champignon", "pelote"):
                coul = {"pomme": "#d63a3c", "soleil": "#f2c53d", "lune": "#f2e08a", "fleur": "#e86aa0", "cadeau": "#d63a3c",
                        "gateau": "#f0c9a0", "champignon": "#d63a3c", "pelote": "#9064b8"}[signe]
                L.sphere(Mc(coul, 0.5, 0.0), pt(0, 0), 0.07, (1, 0.35, 1))
                if signe == "fleur":
                    for k in range(5):
                        a = k * 2 * math.pi / 5
                        L.sphere(Mc("#f6f0a0", 0.5, 0.0), pt(0.075 * math.cos(a), 0.075 * math.sin(a)), 0.035, (1, 0.3, 1))
                if signe in ("pomme",):
                    barre(Mc("#5a7a2a", 0.6, 0.0), 0, 0.06, 0.02, 0.1, 0.012)
            elif signe == "note":
                m = Mc("#2b2b30", 0.5, 0.0)
                L.sphere(m, pt(-0.03, -0.05), 0.035, (1.2, 0.35, 0.9))
                barre(m, 0.005, -0.05, 0.005, 0.07, 0.014)
                barre(m, 0.005, 0.07, 0.05, 0.04, 0.014)
            else:                      # étoile (et repli des autres signes)
                m = Mc("#f2c53d", 0.4, 0.0, emission=0.3)
                for k in range(5):
                    a = math.pi / 2 + k * 2 * math.pi / 5
                    barre(m, 0, 0, 0.085 * math.cos(a), 0.085 * math.sin(a), 0.035)

        # ============================================================ décor semé
        def feuillu(self, L, base, h, gros=False):
            x, y, z = base
            tronc = Mc("#7a5234", 0.9, 0.1)
            L.cylindre(tronc, (x, y, z - 0.02), 0.07 * h * (1.4 if gros else 1), h * 0.45, 10, r2=0.05 * h)
            s = self.saison
            coul = {"printemps": "#79c25a", "ete": "#4f9a44", "automne": self.rng.choice(["#e0822e", "#d0552e", "#e2b33c"]),
                    "hiver": "#6f8f74"}[s]
            r = 0.3 * h
            for dx, dy, dz, k in ((0, 0, 0.62, 1.0), (-0.16, 0.04, 0.5, 0.75), (0.16, -0.02, 0.52, 0.75), (0.02, 0.06, 0.78, 0.7)):
                L.sphere(Mc(coul, 0.85, 0.12), (x + dx * h, y + dy * h, z + dz * h), r * k, (1, 1, 0.92))
                if self.hiver:
                    L.sphere(Mc("#f7fafc", 0.6, 0.04), (x + dx * h, y + dy * h, z + dz * h + r * k * 0.45), r * k * 0.85, (1, 1, 0.45))
            if s == "printemps":
                for k in range(5):
                    a = k * 1.3
                    L.sphere(Mc("#f7c6d8", 0.6, 0.0), (x + math.cos(a) * r * 0.8, y + math.sin(a) * r * 0.8 - 0.05, z + h * (0.6 + 0.05 * k)), 0.035 * h)

        def sapin(self, L, base, h):
            x, y, z = base
            L.cylindre(Mc("#6b4a33", 0.9, 0.1), (x, y, z - 0.02), 0.05 * h, 0.25 * h, 8)
            vert = Mc("#2f6b45" if not self.hiver else "#2e5e48", 0.85, 0.1)
            for k, (zz, rr, hh) in enumerate(((0.18, 0.34, 0.42), (0.42, 0.26, 0.36), (0.62, 0.18, 0.34))):
                L.cylindre(vert, (x, y, z + zz * h), rr * h, hh * h, 10, r2=0.0)
                if self.hiver:
                    L.cylindre(Mc("#f7fafc", 0.6, 0.04), (x, y, z + (zz + hh * 0.42) * h), rr * h * 0.6, hh * h * 0.6, 10, r2=0.0)

        def buisson(self, L, base, t):
            x, y, z = base
            c = {"printemps": "#5aa84a", "ete": "#4b8f3e", "automne": "#b0702e", "hiver": "#5d7f66"}[self.saison]
            for dx, dy, k in ((0, 0, 1), (-0.08, 0.03, 0.75), (0.08, 0.02, 0.8)):
                L.sphere(Mc(c, 0.85, 0.12), (x + dx * t * 2, y + dy * t * 2, z + 0.08 * t * 2), 0.11 * t * 2 * k, (1, 1, 0.8))
                self._neige(L, (x + dx * t * 2, y + dy * t * 2, z + 0.14 * t * 2), 0.09 * t * 2 * k)

        def rocher(self, L, base, t, gris="#9a9a96"):
            x, y, z = base
            L.sphere(Mc(gris, 0.8, 0.12), (x, y, z + 0.02), t, (1.2, 1, 0.7), 1, rz=self.rng.random() * 6, lisse=False)
            if self.hiver:
                L.sphere(Mc("#f7fafc", 0.6, 0.04), (x, y, z + t * 0.45), t * 0.9, (1.1, 0.95, 0.35), 1, lisse=False)

        def semer(self):
            L = self.lot_decor
            rng = self.rng
            for l in range(-1, 7):
                for c in range(-1, 7):
                    m = self.grille[min(5, max(0, l))][min(5, max(0, c))]
                    for typ, n in self._recette(m):
                        for _ in range(n * 3):
                            if n <= 0:
                                break
                            X = (c + rng.random()) * S
                            Y = -(l + rng.random()) * CY
                            t = 0.75 + rng.random() * 0.5
                            r, h = self._taille(typ, t)
                            if not self.libre(X, Y, r, h, eau_ok=typ in ("roseaux",)):
                                continue
                            if typ == "roseaux" and (not self.eaux or self.dist_eau((X, Y)) > 0.25):
                                continue
                            z = self.hauteur(X, Y) - 0.02
                            self._poser_objet(L, typ, (X, Y, z), t)
                            self.occuper(X, Y, r)
                            n -= 1
            # sillons des champs
            for l in range(-1, 7):
                for c in range(-1, 7):
                    if self.grille[min(5, max(0, l))][min(5, max(0, c))] == "champ":
                        self._sillons(L, c, l)
            L.finir("haut")

        def _recette(self, m):
            hiver = self.hiver
            s = self.saison
            # Sol de la saison : neige (hiver), fleurs (printemps), herbe haute et quelques fleurs (été), feuilles mortes (automne)
            fl = {"printemps": 10, "ete": 3}.get(s, 0)
            fe = 1 if s == "automne" else 0
            r = {
                "foret": [("sapin", 7 if hiver else 4), ("feuillu", 2 if hiver else 5), ("buisson", 2), ("souche", 1),
                          ("champignons", 0 if hiver else (4 if fe else 2)), ("fougeres", 0 if hiver else 2), ("rocher", 1),
                          ("tas_neige", 3 if hiver else 0), ("feuilles", 8 * fe)],
                "pre": [("buisson", 2), ("rocher", 2), ("touffe", 12 if s == "ete" else 8), ("fleurs", fl), ("feuillu", 1),
                        ("tas_neige", 5 if hiver else 0), ("feuilles", 8 * fe)],
                "village": [("maisonnette", 2), ("lampadaire", 1), ("barriere", 2), ("buisson", 1), ("banc", 1), ("tas_neige", 3 if hiver else 0),
                            ("feuilles", 3 * fe)],
                "montagne": [("pic", 2), ("rocher", 4), ("sapin", 2), ("eboulis", 2)],
                "rive": [("roseaux", 6), ("galets", 6), ("rocher", 2), ("buisson", 1)],
                "jardin": [("massif", 0 if hiver else 2), ("boule_taillee", 3), ("arbre_fruitier", 1), ("barriere", 2), ("tas_neige", 3 if hiver else 0),
                           ("feuilles", 4 * fe), ("fleurs", fl // 2)],
                "champ": [("meule", 0 if hiver else 1), ("buisson", 1), ("feuilles", 2 * fe)],
            }
            return r.get(m, r["pre"])

        def _taille(self, typ, t):
            return {"sapin": (0.32 * t, 1.25 * t), "feuillu": (0.36 * t, 1.25 * t), "buisson": (0.2 * t, 0.3 * t),
                    "souche": (0.12, 0.15), "champignons": (0.08, 0.1), "fougeres": (0.14, 0.15), "rocher": (0.16 * t, 0.18 * t),
                    "tas_neige": (0.18 * t, 0.12 * t), "touffe": (0.06, 0.08), "fleurs": (0.06, 0.08),
                    "maisonnette": (0.42, 0.8), "lampadaire": (0.08, 0.55), "barriere": (0.25, 0.18), "banc": (0.18, 0.15),
                    "pic": (0.62 * t, 1.25 * t), "eboulis": (0.18, 0.12), "meule": (0.18, 0.28), "roseaux": (0.07, 0.3),
                    "galets": (0.06, 0.04), "massif": (0.2, 0.12), "boule_taillee": (0.12, 0.25), "arbre_fruitier": (0.28, 0.9),
                    "feuilles": (0.1, 0.03),
                    }[typ]

        def _poser_objet(self, L, typ, p, t):
            rng = self.rng
            x, y, z = p
            if typ == "sapin":
                self.sapin(L, p, 1.25 * t)
            elif typ == "feuillu":
                self.feuillu(L, p, 1.2 * t)
            elif typ == "arbre_fruitier":
                self.feuillu(L, p, 0.85 * t)
                if self.saison in ("ete", "automne"):
                    for k in range(4):
                        a = k * 1.6
                        L.sphere(Mc("#d63a3c", 0.5, 0.0), (x + math.cos(a) * 0.18, y + math.sin(a) * 0.18 - 0.08, z + 0.55), 0.035)
            elif typ == "buisson":
                self.buisson(L, p, t * 0.6)
            elif typ == "boule_taillee":
                L.sphere(Mc("#3f7f42" if not self.hiver else "#4f7a5a", 0.85, 0.1), (x, y, z + 0.14), 0.13)
                self._neige(L, (x, y, z + 0.24), 0.1, (1, 1, 0.35))
            elif typ == "souche":
                L.cylindre(Mc("#7a5234", 0.9, 0.1), (x, y, z), 0.1, 0.13, 12)
                L.cylindre(Mc("#c9a070" if not self.hiver else "#f7fafc", 0.9, 0.05), (x, y, z + 0.13), 0.085, 0.01, 12)
            elif typ == "champignons":
                for k in range(3):
                    a = k * 2.1
                    cx, cy = x + math.cos(a) * 0.05, y + math.sin(a) * 0.05
                    L.cylindre(Mc("#f4efe6", 0.7, 0.0), (cx, cy, z), 0.012, 0.05, 8)
                    L.sphere(Mc("#d63a3c", 0.5, 0.0), (cx, cy, z + 0.055), 0.035, (1, 1, 0.55))
            elif typ == "fougeres":
                for k in range(5):
                    a = k * 1.25
                    L.sphere(Mc("#4f8f3a" if self.saison != "automne" else "#b0702e", 0.8, 0.1),
                             (x + math.cos(a) * 0.06, y + math.sin(a) * 0.06, z + 0.06), 0.09, (1, 0.3, 0.12), 1, rz=a)
            elif typ == "rocher":
                self.rocher(L, p, 0.14 * t)
            elif typ == "eboulis":
                for k in range(4):
                    self.rocher(L, (x + (rng.random() - 0.5) * 0.2, y + (rng.random() - 0.5) * 0.2, z), 0.05 + rng.random() * 0.04)
            elif typ == "tas_neige":
                L.sphere(Mc("#f4f8fb", 0.6, 0.05), (x, y, z), 0.18 * t, (1.2, 1, 0.5))
            elif typ == "touffe":
                c = {"printemps": "#5aa84a", "ete": "#7a9a3e", "automne": "#a08a40", "hiver": "#9aa58c"}[self.saison]
                for k in range(4):
                    a = k * 1.57 + rng.random()
                    L.cylindre(Mc(c, 0.8, 0.1), (x + math.cos(a) * 0.02, y + math.sin(a) * 0.02, z), 0.015, 0.09, 5, r2=0.0)
            elif typ == "fleurs":
                c = rng.choice(["#f6e05a", "#ffffff", "#e86aa0", "#8a7ae0", "#f08a3a"])
                for k in range(4):
                    a = k * 1.57 + rng.random()
                    L.sphere(Mc(c, 0.6, 0.0), (x + math.cos(a) * 0.04, y + math.sin(a) * 0.04, z + 0.05), 0.022)
            elif typ == "maisonnette":
                R = Repere(x, y, rng.choice([0.0, 0.0, 0.3, -0.3]), 0.62 * t, z)
                mur = rng.choice(["#f3e3c3", "#e8d4b8", "#f1dfc9", "#dfe7ef"])
                tc = rng.choice(["#b8574a", "#8a6a5a", "#6f7f8f", "#a8553a"])
                L.boite(Mc(mur, 0.85, 0.08), R.p(0, 0, 0.3), R.d(0.9, 0.7, 0.6), R.rz)
                toit(L, Mc(tc, 0.7, 0.1), R, 0, 0, 0.6, 0.9, 0.7, 0.4)
                if self.hiver:
                    toit(L, Mc("#f7fafc", 0.6, 0.04), R, 0, 0, 0.62, 0.92, 0.72, 0.4, debord=0.07)
                L.boite(Mc("#6b4a33", 0.7, 0.05), R.p(0, -0.355, 0.18), R.d(0.18, 0.03, 0.34), R.rz)
                L.boite(M("vitre", "#ffe9a8", rug=0.3, var=0.0, emission=0.6), R.p(0.27, -0.355, 0.38), R.d(0.14, 0.03, 0.14), R.rz)
            elif typ == "lampadaire":
                L.tige(Mc("#3a3a40", 0.5, 0.0), (x, y, z), (x, y, z + 0.5), 0.015)
                L.sphere(M("lampe", "#ffd27a", rug=0.3, var=0.0, emission=2.0), (x, y, z + 0.53), 0.045)
            elif typ in ("barriere",):
                a = rng.choice([0.0, math.pi / 2])
                R = Repere(x, y, a, 1.0, z)
                for k in range(4):
                    L.boite(Mc("#f1e9da" if typ else "#8a5a3b", 0.8, 0.05), R.p(-0.2 + k * 0.133, 0, 0.08), (0.03, 0.03, 0.16), a)
                L.boite(Mc("#f1e9da", 0.8, 0.05), R.p(0, 0, 0.12), (0.45, 0.02, 0.025), a)
                L.boite(Mc("#f1e9da", 0.8, 0.05), R.p(0, 0, 0.06), (0.45, 0.02, 0.025), a)
            elif typ == "banc":
                L.boite(Mc("#8a5a3b", 0.8, 0.1), (x, y, z + 0.08), (0.3, 0.1, 0.025))
                L.boite(Mc("#8a5a3b", 0.8, 0.1), (x, y + 0.05, z + 0.14), (0.3, 0.02, 0.08))
                for dx in (-0.12, 0.12):
                    L.boite(Mc("#3a3a40", 0.5, 0.0), (x + dx, y, z + 0.04), (0.02, 0.08, 0.08))
            elif typ == "pic":
                h = 1.2 * t
                r = 0.6 * t
                L.cylindre(Mc("#8d8f94", 0.85, 0.14), (x, y, z - 0.05), r, h, 7, r2=0.04, lisse=False)
                L.cylindre(Mc("#f7fafc" if self.hiver or rng.random() < 0.6 else "#8d8f94", 0.6, 0.04),
                           (x, y, z - 0.05 + h * 0.55), r * 0.47, h * 0.47, 7, r2=0.0, lisse=False)
                L.cylindre(Mc("#7d7f84", 0.85, 0.14), (x + r * 0.55, y + 0.1, z - 0.05), r * 0.55, h * 0.6, 6, r2=0.03, lisse=False)
            elif typ == "meule":
                L.cylindre(Mc("#e2b65a", 0.95, 0.12), (x, y, z), 0.17, 0.18, 14)
                L.sphere(Mc("#e2b65a", 0.95, 0.12), (x, y, z + 0.18), 0.17, (1, 1, 0.6))
            elif typ == "roseaux":
                for k in range(5):
                    a = k * 1.26 + rng.random()
                    bx, by = x + math.cos(a) * 0.035, y + math.sin(a) * 0.035
                    L.tige(Mc("#6f8a3a" if not self.hiver else "#a89a6a", 0.8, 0.1), (bx, by, z), (bx + 0.02, by, z + 0.28), 0.008)
                    L.sphere(Mc("#6b4a33", 0.8, 0.05), (bx + 0.018, by, z + 0.25), 0.018, (1, 1, 2.2))
            elif typ == "galets":
                for k in range(3):
                    L.sphere(Mc(rng.choice(["#b9b6ae", "#a7a39a", "#cfcac0"]), 0.7, 0.05),
                             (x + (rng.random() - 0.5) * 0.1, y + (rng.random() - 0.5) * 0.1, z + 0.01), 0.03 + rng.random() * 0.02,
                             (1.3, 1, 0.5), 1, lisse=False)
            elif typ == "feuilles":
                # tapis de feuilles mortes (automne) : petites ellipses plates orangées, rouges et dorées posées au sol
                for k in range(6):
                    a = rng.random() * 6.283
                    d = 0.02 + rng.random() * 0.07
                    L.sphere(Mc(rng.choice(["#e0822e", "#c9502c", "#e2b33c", "#a8642a"]), 0.85, 0.08),
                             (x + math.cos(a) * d, y + math.sin(a) * d, z + 0.022), 0.032, (1.4, 0.8, 0.18), 1,
                             rz=rng.random() * 3.14, lisse=False)
            elif typ == "massif":
                L.cylindre(Mc("#6b4a33", 0.95, 0.1), (x, y, z), 0.19, 0.04, 16)
                if self.hiver:
                    L.sphere(Mc("#f7fafc", 0.6, 0.04), (x, y, z + 0.04), 0.18, (1, 1, 0.25))
                else:
                    teintes = (["#d0552e", "#e2b33c", "#8a2a3a", "#f08a3a"] if self.saison == "automne"
                               else ["#e86aa0", "#f6e05a", "#ffffff", "#f08a3a"])
                    for k in range(8):
                        a = k * 0.785
                        L.sphere(Mc(rng.choice(teintes), 0.6, 0.0),
                                 (x + math.cos(a) * 0.12, y + math.sin(a) * 0.12, z + 0.07), 0.035)

        def _sillons(self, L, c, l):
            coul = "#a27a4e" if not self.hiver else "#b9a88e"
            for k in range(6):
                Yl = -(l + (k + 0.5) / 6) * CY
                X0 = c * S
                n = 16
                for i in range(n):
                    X = X0 + (i + 0.5) * S / n
                    if self.libre(X, Yl, 0.05, 0.03, 0.02):
                        L.boite(Mc(coul, 0.95, 0.12), (X, Yl, 0.01), (S / n * 0.98, 0.07, 0.04))
                        if self.hiver:
                            L.boite(Mc("#f7fafc", 0.6, 0.04), (X, Yl, 0.034), (S / n * 0.98, 0.05, 0.012))

        # -- décors des impasses (tirés par le graphe)
        def decors_impasses(self):
            L = Lot("impasses")
            for p in self.g["points"]:
                if not p.get("decor"):
                    continue
                P = self.pw[p["id"]]
                voisin = None
                for t in self.g["troncons"]:
                    if p["id"] in (t["a"], t["b"]):
                        voisin = self.pw[t["b"] if t["a"] == p["id"] else t["a"]]
                        break
                d = (P[0] - voisin[0], P[1] - voisin[1]) if voisin else (0, 1)
                n = math.hypot(*d) or 1
                X, Y = P[0] + d[0] / n * 0.24, P[1] + d[1] / n * 0.24
                dec = p["decor"]
                z = 0.0
                if dec == "heurtoir":
                    a = math.atan2(d[1], d[0])
                    R = Repere(X - d[0] / n * 0.1, Y - d[1] / n * 0.1, a + math.pi / 2)
                    for o in (-0.1, 0.1):
                        L.boite(Mc("#5a5a60", 0.6, 0.0), R.p(o, 0, 0.08), (0.04, 0.04, 0.16), R.rz)
                    L.boite(Mc("#d63a3c", 0.6, 0.0), R.p(0, 0, 0.15), (0.3, 0.06, 0.06), R.rz)
                    L.boite(Mc("#ffffff", 0.6, 0.0), R.p(0, -0.031, 0.15), (0.08, 0.005, 0.062), R.rz)
                elif dec in ("souche", "champignons", "rocher", "fougeres", "buisson", "fleurs_sauvages", "roseaux", "galets",
                             "meule", "eboulis"):
                    self._poser_objet(L, {"fleurs_sauvages": "fleurs"}.get(dec, dec), (X, Y, z), 1.0)
                    if dec == "fleurs_sauvages":
                        self._poser_objet(L, "fleurs", (X + 0.08, Y + 0.03, z), 1.0)
                elif dec == "banc":
                    self._poser_objet(L, "banc", (X, Y, z), 1.0)
                elif dec == "muret":
                    for k in range(4):
                        L.boite(Mc("#bdb5a6", 0.9, 0.12), (X - 0.18 + k * 0.12, Y, 0.06), (0.11, 0.1, 0.12))
                elif dec in ("jardinet", "massif_de_fleurs"):
                    self._poser_objet(L, "massif", (X, Y, z), 1.0)
                elif dec == "arrosoir":
                    L.cylindre(Mc("#4f8fc0", 0.4, 0.0, metal=0.3), (X, Y, 0), 0.06, 0.1, 14)
                    L.tige(Mc("#4f8fc0", 0.4, 0.0, metal=0.3), (X + 0.04, Y, 0.05), (X + 0.13, Y, 0.12), 0.012)
                elif dec == "belvedere":
                    L.cylindre(Mc("#bdb5a6", 0.9, 0.1), (X, Y, 0), 0.2, 0.05, 16)
                    for k in range(8):
                        a = k * math.pi / 4
                        L.tige(Mc("#7a5434", 0.8, 0.0), (X + 0.18 * math.cos(a), Y + 0.18 * math.sin(a), 0.05),
                               (X + 0.18 * math.cos(a), Y + 0.18 * math.sin(a), 0.18), 0.012)
                    L.tore(Mc("#7a5434", 0.8, 0.0), (X, Y, 0.18), 0.18, 0.012)
                else:
                    self._poser_objet(L, "rocher", (X, Y, z), 1.0)
                self.occuper(X, Y, 0.15)
            L.finir("haut")

        # ============================================================ sol
        def sol(self):
            pas = 12
            n = 8 * pas
            x0, y0 = -1.0, -1.0
            sommets, couleurs = [], []
            pal = SOL.get(self.saison, SOL["ete"])
            for j in range(n + 1):
                for i in range(n + 1):
                    x = x0 + i / pas
                    y = y0 + j / pas
                    X, Y = W(x, y)
                    acc = [0.0, 0.0, 0.0]
                    for k, (ox, oy) in enumerate(((0.13, 0.0), (-0.13, 0.0), (0.0, 0.13), (0.0, -0.13))):
                        jx = (bruit(x * 2.3, y * 2.3, 11 + k) - 0.5) * 0.25
                        jy = (bruit(x * 2.3, y * 2.3, 21 + k) - 0.5) * 0.25
                        c = lin(pal[self.milieu_plan(x + ox + jx, y + oy + jy)])
                        for q in range(3):
                            acc[q] += c[q] / 4
                    v = 0.94 + 0.12 * bruit(x * 3.1, y * 3.1, 5) + (_h(i, j, 99) - 0.5) * 0.1
                    couleurs.append((acc[0] * v, acc[1] * v, acc[2] * v, 1.0))
                    sommets.append((X, Y, self.hauteur(X, Y)))
            faces = []
            for j in range(n):
                for i in range(n):
                    a = j * (n + 1) + i
                    faces.append((a, a + n + 1, a + n + 2, a + 1))
            me = bpy.data.meshes.new("bas_sol")
            me.from_pydata(sommets, [], faces)
            me.update()
            attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            plat = [v for c in couleurs for v in c]
            attr.data.foreach_set("color", plat)
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            M("sol", "#ffffff", rug=0.95, var=0.12, echelle=1.2, attribut="Col")
            me.materials.append(MATS["sol"])
            o = bpy.data.objects.new("bas_sol", me)
            bpy.context.scene.collection.objects.link(o)

        # ============================================================ caméra, lumière, rendu
        def camera(self, ortho=ORTHO):
            cd = bpy.data.cameras.new("carte")
            cd.type = "ORTHO"
            cd.ortho_scale = ortho
            cd.clip_end = 500
            cam = bpy.data.objects.new("carte", cd)
            bpy.context.scene.collection.objects.link(cam)
            cx, cy = W(3.0, 3.0)
            d = 60.0
            cam.location = (cx, cy - d * math.cos(INCL), d * math.sin(INCL))
            cam.rotation_euler = (math.pi / 2 - INCL, 0, 0)
            bpy.context.scene.camera = cam
            return cam

        def construire(self):
            self.routes_a_poser = []
            self.poser_eaux()
            self.poser_lieux()
            self.decors_impasses()
            self.semer()
            self.sol()
            self.dessiner_eaux()
            self.lot_sol.finir("bas")
            self.dessiner_chemins()

    def eclairage(sc, saison):
        monde = bpy.data.worlds.new("ciel")
        monde.use_nodes = True
        bg = monde.node_tree.nodes["Background"]
        bg.inputs["Color"].default_value = (*lin("#cfe3f5" if saison == "hiver" else "#d8ecff"), 1)
        bg.inputs["Strength"].default_value = 0.85
        sc.world = monde
        soleil = bpy.data.lights.new("soleil", "SUN")
        soleil.energy = 2.6 if saison == "hiver" else 3.2
        soleil.angle = math.radians(12)
        soleil.color = lin("#fff4e4")
        o = bpy.data.objects.new("soleil", soleil)
        # soleil du sud-est, assez haut : les ombres tombent vers le nord-ouest, derrière les objets
        o.rotation_euler = (math.radians(38), 0, math.radians(28))
        sc.collection.objects.link(o)

    def regler_rendu(sc, taille_x, taille_y, echantillons, transparent=False, debruitage=False):
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = echantillons
        sc.cycles.seed = 0
        sc.cycles.use_animated_seed = False
        sc.cycles.max_bounces = 4
        sc.cycles.diffuse_bounces = 2
        sc.cycles.glossy_bounces = 2
        sc.cycles.transmission_bounces = 2
        sc.cycles.caustics_reflective = False
        sc.cycles.caustics_refractive = False
        sc.cycles.use_adaptive_sampling = False
        # Débruitage seulement s'il est demandé (`--debruitage 1`) ET présent dans ce Blender : par défaut, rendu sans
        # débruitage (décision des essais : 48 échantillons suffisent, et le résultat ne dépend pas du Blender installé).
        debruit = bool(debruitage) and bool(getattr(bpy.app.build_options, "openimagedenoise", False))
        sc.cycles.use_denoising = debruit
        if debruit:
            sc.cycles.denoiser = "OPENIMAGEDENOISE"
        sc.render.threads_mode = "FIXED"
        sc.render.threads = 4
        sc.render.resolution_x, sc.render.resolution_y = taille_x, taille_y
        sc.render.resolution_percentage = 100
        sc.render.film_transparent = transparent
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
        sc.render.image_settings.color_depth = "8"
        vs = sc.view_settings
        try:
            vs.view_transform = "AgX"
            try:
                vs.look = "AgX - Punchy"
            except TypeError:
                pass
        except TypeError:
            vs.view_transform = "Filmic"
        vs.exposure = 0.0
        return debruit

    def enregistrer_webp(sc, chemin_png, chemin_webp, qualite=88, alpha=False):
        """Le rendu PNG ré-enregistré en WebP (Blender 4 sait l'écrire) ; sinon rien (le PNG reste)."""
        formats = [i.identifier for i in sc.render.image_settings.bl_rna.properties["file_format"].enum_items]
        if "WEBP" not in formats:
            return False
        img = bpy.data.images.load(chemin_png, check_existing=False)
        s = sc.render.image_settings
        vs = sc.view_settings
        ancien = (s.file_format, s.quality, s.color_mode, vs.view_transform, vs.look, vs.exposure)
        # le PNG est déjà une image d'affichage : pas de seconde transformation de couleurs à l'écriture
        vs.view_transform = "Standard"
        vs.look = "None"
        vs.exposure = 0.0
        s.file_format = "WEBP"
        s.quality = qualite
        s.color_mode = "RGBA" if alpha else "RGB"
        img.save_render(chemin_webp, scene=sc)
        s.file_format, s.quality, s.color_mode = ancien[:3]
        vs.view_transform = ancien[3]
        try:
            vs.look = ancien[4]
        except TypeError:
            pass
        vs.exposure = ancien[5]
        bpy.data.images.remove(img)
        return True

    # ---------------------------------------------------------------- images numpy (aperçus, planche)
    def _np():
        import numpy as np
        return np

    def lire_rgba(chemin):
        np = _np()
        img = bpy.data.images.load(chemin, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        return np.flipud(px.reshape(h, w, 4)).copy()

    def ecrire_rgba(tab, chemin):
        np = _np()
        h, w = tab.shape[:2]
        img = bpy.data.images.new("ecrit", w, h, alpha=True)
        img.pixels.foreach_set(np.flipud(tab).astype(np.float32).ravel())
        img.filepath_raw = chemin
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def reduire(tab, f):
        h, w = tab.shape[:2]
        return tab[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f, tab.shape[2]).mean(axis=(1, 3))

    def tampon(tab, x, y, r, coul):
        np = _np()
        h, w = tab.shape[:2]
        x0, x1 = max(0, int(x - r)), min(w, int(x + r) + 1)
        y0, y1 = max(0, int(y - r)), min(h, int(y + r) + 1)
        if x0 >= x1 or y0 >= y1:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1]
        m = (xx - x) ** 2 + (yy - y) ** 2 <= r * r
        tab[y0:y1, x0:x1][m] = coul

    def nom_objet(nom):
        """« haut_lieu_maison_c…» -> « lieu maison » ; « haut_decor_… » -> « décor semé »."""
        p = nom.split("_")
        if len(p) > 2 and p[1] in ("lieu", "signe"):
            reste = "_".join(p[2:])
            for code in ("_c", "_vitre", "_lampe", "_reflet", "_rail", "_eau"):
                if code in reste:
                    reste = reste[:reste.index(code)]
            return f"{p[1]} {reste}"
        return {"decor": "décor semé", "impasses": "décor d'impasse"}.get(p[1] if len(p) > 1 else "", nom)

    # ---------------------------------------------------------------- mode carte
    def faire_carte(opts):
        t0 = time.time()
        with open(opts["plan"], encoding="utf-8") as f:
            donnees = json.load(f)
        sortie = opts["sortie"]
        os.makedirs(sortie, exist_ok=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        MATS.clear()
        sc = bpy.context.scene
        carte = Carte(donnees, opts)
        carte.construire()
        cam = carte.camera()
        eclairage(sc, carte.saison)
        taille = int(opts["taille"])
        debruit = regler_rendu(sc, taille, taille, int(opts["echantillons"]), debruitage=int(opts.get("debruitage", 0)))
        t_scene = time.time() - t0
        png = os.path.join(sortie, f"{opts['nom']}.png")
        sc.render.filepath = png
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        t_rendu = time.time() - t1
        webp = enregistrer_webp(sc, png, os.path.join(sortie, f"{opts['nom']}.webp"))
        # ---- projections exactes et occultations
        dg = bpy.context.evaluated_depsgraph_get()
        vers_cam = (cam.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()

        def px(X, Y, Z):
            v = world_to_camera_view(sc, cam, Vector((X, Y, Z)))
            return [round(v.x * taille, 1), round((1 - v.y) * taille, 1)]

        def cache(X, Y, Z):
            ok, loc, nor, idx, obj, mat = sc.ray_cast(dg, Vector((X, Y, Z)) + vers_cam * 0.002, vers_cam, distance=200)
            return obj.name if ok and obj.name.startswith("haut_") else None

        points = []
        masques = {}
        for p in donnees["graphe"]["points"]:
            X, Y = carte.pw[p["id"]]
            q = {"id": p["id"], "px": px(X, Y, Z_CHEMIN), "genre": p["genre"], "lieu": p.get("lieu"), "decor": p.get("decor")}
            ob = cache(X, Y, 0.1)
            if ob:
                q["cache_par"] = ob
            points.append(q)
        troncons = []
        for t in donnees["graphe"]["troncons"]:
            A, B = carte.pw[t["a"]], carte.pw[t["b"]]
            lg = math.hypot(B[0] - A[0], B[1] - A[1])
            n = max(2, int(lg / 0.1))
            caches = []
            for i in range(n + 1):
                u = i / n
                ob = cache(A[0] + (B[0] - A[0]) * u, A[1] + (B[1] - A[1]) * u, 0.1)
                if ob:
                    caches.append(ob)
            part = len(caches) / (n + 1)
            e = {"id": t["id"], "a": t["a"], "b": t["b"], "nature": t["nature"]}
            if part > 0:
                e["part_cachee"] = round(part, 2)
                e["cache_par"] = sorted(set(caches))
                carte.alertes.append(f"tronçon {t['id']} ({t['a']}-{t['b']}) : {part:.0%} du trajet caché derrière "
                                     + ", ".join(sorted(set(nom_objet(c) for c in caches))))
            troncons.append(e)
        etapes = []
        for e in donnees["plan"].get("etapes") or []:
            if e["lieu"] not in etapes:
                etapes.append(e["lieu"])
        lieux = []
        for l in donnees["plan"]["lieux"]:
            info = carte.lieux_rendus[l["id"]]
            cx, cy = info["centre"]
            r, h = max(info["r"], 0.3), max(info["h"], 0.2)
            coins = [px(cx + dx, cy + dy, dz) for dx in (-r, r) for dy in (-r, r) for dz in (0, h)]
            pid = next((p["id"] for p in donnees["graphe"]["points"] if p.get("lieu") == l["id"]), None)
            lieux.append({"id": l["id"], "nom": l["nom"], "brique": l["brique"], "signe": l.get("signe"), "case": l["case"],
                          "porte": pid, "porte_px": px(info["porte"][0], info["porte"][1], Z_CHEMIN),
                          "centre_px": px(cx, cy, 0.0), "haut_px": px(cx, cy, h),
                          "boite_px": [min(c[0] for c in coins), min(c[1] for c in coins), max(c[0] for c in coins), max(c[1] for c in coins)],
                          "echelle_brique": round(info["e"], 2), "repli": l["id"] in carte.briques_repli})
        o = px(*W(0, 0), Z_CHEMIN)
        ax = px(*W(1, 0), Z_CHEMIN)
        ay = px(*W(0, 1), Z_CHEMIN)
        heros = donnees["plan"].get("heros") or {}
        fait, raison = heros_faisable(heros)
        res = {
            "version": 1, "lot": donnees.get("lot"), "titre": donnees.get("titre"), "fond": f"{opts['nom']}.webp" if webp else f"{opts['nom']}.png",
            "taille": [taille, taille], "graine": carte.graine, "saison": carte.saison, "reseau": carte.reseau,
            "px_par_unite": round(taille / ORTHO, 4),
            "plan_vers_pixels": {"origine": o, "par_colonne": [round(ax[0] - o[0], 3), round(ax[1] - o[1], 3)],
                                 "par_ligne": [round(ay[0] - o[0], 3), round(ay[1] - o[1], 3)],
                                 "note": "point du graphe (x, y en cases) -> pixel = origine + x * par_colonne + y * par_ligne"},
            "lieux": lieux, "lieux_d_etape": etapes, "points": points, "troncons": troncons,
            "heros": {"nom": heros.get("nom"), "gabarit": heros.get("gabarit"), "espece": heros.get("espece"),
                      "fichier": "heros.webp" if fait else None, "fait": fait, "raison": raison},
            "briques_repli": carte.briques_repli, "alertes": carte.alertes,
            "rendu": {"echantillons": int(opts["echantillons"]), "debruitage": debruit, "duree_scene_s": round(t_scene, 1),
                      "duree_rendu_s": round(t_rendu, 1), "blender": bpy.app.version_string,
                      "objets": len(bpy.data.objects), "sommets": sum(len(o.data.vertices) for o in bpy.data.objects if o.type == "MESH")},
        }
        with open(os.path.join(sortie, "carte.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        # ---- contrôles
        # controle_carte.py : à côté de ce script (voisin generation-3d), à côté du plan ou dans /work (lanceur)
        for chemin in (os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.abspath(opts["plan"])), "/work"):
            if chemin not in sys.path:
                sys.path.insert(0, chemin)
        import controle_carte
        ctrl = controle_carte.controler(sortie)
        with open(os.path.join(sortie, "controle.json"), "w", encoding="utf-8") as f:
            json.dump(ctrl, f, ensure_ascii=False, indent=1)
        # ---- aperçus (1024 px ; et le graphe dessiné par-dessus, pour juger les chemins)
        np = _np()
        tab = lire_rgba(png)
        f_ = max(1, taille // 1024)
        petit = reduire(tab, f_)
        ecrire_rgba(petit, os.path.join(sortie, "apercu.png"))
        g = petit.copy()
        k = 1.0 / f_
        for t in troncons:
            a = next(p for p in points if p["id"] == t["a"])["px"]
            b = next(p for p in points if p["id"] == t["b"])["px"]
            n = int(math.hypot(b[0] - a[0], b[1] - a[1]) * k) + 1
            coul = (0.85, 0.1, 0.1, 1) if "part_cachee" not in t else (1.0, 0.0, 1.0, 1)
            for i in range(n + 1):
                u = i / n
                tampon(g, (a[0] + (b[0] - a[0]) * u) * k, (a[1] + (b[1] - a[1]) * u) * k, 1.6, coul)
        for p in points:
            tampon(g, p["px"][0] * k, p["px"][1] * k, 6 if p["genre"] == "porte" else 3.5,
                   (0.1, 0.3, 0.95, 1) if p["genre"] == "porte" else (1, 0.85, 0.1, 1))
        ecrire_rgba(g, os.path.join(sortie, "apercu_graphe.png"))
        import resource
        mesures = {"duree_totale_s": round(time.time() - t0, 1), "duree_rendu_s": round(t_rendu, 1),
                   "memoire_max_mo_blender": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                   "controle": ctrl}
        with open(os.path.join(sortie, "mesures.json"), "w", encoding="utf-8") as f:
            json.dump(mesures, f, ensure_ascii=False, indent=1)
        print("CARTE", json.dumps({k: mesures[k] for k in ("duree_totale_s", "duree_rendu_s", "memoire_max_mo_blender")}))
        print("CONTROLE", json.dumps(ctrl, ensure_ascii=False))
        for a in carte.alertes:
            print("ALERTE", a)

    # ================================================================ héros
    def heros_faisable(heros):
        if not heros or heros.get("immobile"):
            return False, "héros immobile : mode visite, pas de planche de marche"
        g = heros.get("gabarit")
        if g not in GABARITS_FAITS:
            libelle = {"deux_pattes": "deux pattes", "oiseau": "oiseau", "flottant": "flottant"}.get(g, str(g))
            return False, f"non fait : gabarit « {libelle} » pas encore écrit (faits : quatre pattes, roulant)"
        if g == "roulant" and heros.get("espece") not in ESPECES_ROULANTES_FAITES:
            return False, f"non fait : roulant « {heros.get('espece')} » pas encore écrit (faits : train, tramway, charrette, chariot)"
        return True, None

    ESPECES_4P = {   # oreilles, queue, museau, pattes, taille, suppléments
        "souris": ("rondes", "fine", 0.07, 0.07, 0.9, ()), "chat": ("pointues", "levee", 0.04, 0.1, 1.0, ()),
        "chien": ("tombantes", "courte_levee", 0.08, 0.1, 1.05, ()), "chevre": ("tombantes", "courte", 0.07, 0.15, 1.15, ("cornes", "barbiche")),
        "renard": ("pointues_grandes", "touffue", 0.09, 0.1, 1.05, ()), "lapin": ("longues", "pompon", 0.04, 0.08, 0.95, ()),
        "lievre": ("longues", "pompon", 0.05, 0.11, 1.0, ()), "ours": ("petites", "courte", 0.07, 0.1, 1.3, ()),
        "herisson": ("petites", "aucune", 0.07, 0.05, 0.9, ("piquants",)), "ecureuil": ("pointues", "panache", 0.04, 0.07, 0.9, ()),
        "cerf": ("pointues", "courte", 0.08, 0.17, 1.25, ("bois",)), "mouton": ("tombantes", "courte", 0.05, 0.1, 1.1, ("laine",)),
        "cheval": ("pointues", "touffue", 0.11, 0.18, 1.35, ("criniere",)), "ane": ("longues", "fine", 0.1, 0.15, 1.2, ("criniere",)),
        "vache": ("tombantes", "fine", 0.08, 0.14, 1.35, ("cornes",)), "cochon": ("pointues", "tire_bouchon", 0.05, 0.07, 1.1, ("groin",)),
        "loup": ("pointues_grandes", "touffue", 0.1, 0.12, 1.15, ()), "blaireau": ("petites", "courte", 0.08, 0.07, 1.0, ()),
        "taupe": ("aucune", "courte", 0.06, 0.05, 0.85, ()), "tortue": ("aucune", "aucune", 0.04, 0.05, 0.95, ("carapace",)),
    }

    def couleurs_heros(heros):
        cs = [c for c in heros.get("couleurs") or [] if c in COULEURS] or ["brun"]
        corps = COULEURS[cs[0]]
        rose = "rose" in cs[1:]
        autres = [c for c in cs[1:] if c != "rose"]
        accent = COULEURS[autres[0]] if autres else (COULEURS["rose"] if rose else COULEURS["rouge"])
        accent2 = COULEURS[autres[1]] if len(autres) > 1 else melange(accent, "#ffffff", 0.35)
        return {"corps": corps, "ventre": melange(corps, "#fff6e8", 0.55), "interieur": COULEURS["rose"] if rose else melange(corps, "#f2a0a8", 0.5),
                "nez": "#e8788e" if rose else "#3a2a2a", "accent": accent, "accent2": accent2,
                "sombre": assombrir(corps, 0.25)}

    def quatre_pattes(L, heros, phase, parle):
        esp = ESPECES_4P.get(heros.get("espece"), ("rondes", "courte", 0.06, 0.09, 1.0, ()))
        oreilles, queue, museau, lp, k, sup = esp
        C = couleurs_heros(heros)
        if heros.get("espece") == "renard" and heros.get("couleurs") in (None, []):
            C["corps"] = COULEURS["roux"]
        mc = Mc(C["corps"], 0.8, 0.06, echelle=6.0)
        mv = Mc(C["ventre"], 0.8, 0.04)
        mi = Mc(C["interieur"], 0.7, 0.0)
        m_oeil = Mc("#1a1418", 0.15, 0.0)
        m_blanc = M("reflet", "#ffffff", rug=0.1, var=0.0, emission=1.0)
        t = 0.0 if phase is None else phase * 2 * math.pi
        bob = 0.0 if phase is None else 0.012 * abs(math.sin(t))
        hz = (lp + 0.1) * k + bob                # hauteur du centre du corps
        lx, ly = 0.085 * k, 0.12 * k             # demi-largeur, demi-longueur
        L.sphere(mc, (0, 0, hz), 1.0, (lx, ly * 1.05, 0.085 * k), 3)
        L.sphere(mv, (0, -0.01, hz - 0.03 * k), 1.0, (lx * 0.8, ly * 0.85, 0.06 * k), 2)
        # pattes : paires diagonales en opposition
        for i, (sx, sy, dec) in enumerate(((-1, -1, 0.0), (1, -1, math.pi), (-1, 1, math.pi), (1, 1, 0.0))):
            hx, hy = sx * lx * 0.62, sy * ly * 0.62
            a = 0.0 if phase is None else math.radians(28) * math.sin(t + dec)
            lev = 0.0 if phase is None else max(0.0, math.cos(t + dec)) * 0.025 * k
            jambe = (lp + 0.048) * k
            pied = (hx, hy - math.sin(a) * jambe, max(0.022 * k, hz - 0.03 * k - math.cos(a) * jambe + lev))
            L.tige(mc, (hx, hy, hz - 0.03 * k), pied, 0.03 * k, 10, r2=0.026 * k)
            pm = Mc(C["accent"], 0.6, 0.0) if "bottes" in (heros.get("accessoires") or []) else mv
            L.sphere(pm, (pied[0], pied[1] - 0.012 * k, pied[2] - 0.004), 0.03 * k, (1, 1.3, 0.7))
        # tête
        hoche = 0.0 if phase is None else 0.008 * math.sin(2 * t)
        lev_tete = 0.03 * k if parle else 0.0
        tx, ty, tz = 0.0, -ly - 0.035 * k, hz + 0.075 * k + hoche + lev_tete
        rt = 0.098 * k
        L.sphere(mc, (tx, ty, tz), rt, (1.0, 0.95, 0.92), 3)
        # museau
        mz = tz - rt * 0.25
        L.sphere(mv, (0, ty - rt * 0.75, mz), 1.0, (rt * 0.45, museau * k * 0.9 + 0.02, rt * 0.38), 2)
        bout = ty - rt * 0.75 - museau * k * 0.9 - 0.012
        if "groin" in sup:
            L.cylindre(mi, (0, bout - 0.005, mz - 0.025 * k), 0.035 * k, 0.05 * k, 16)
        else:
            L.sphere(Mc(C["nez"], 0.3, 0.0), (0, bout + 0.006, mz + 0.012 * k), 0.017 * k, (1.2, 0.9, 0.9))
        if parle:
            L.sphere(Mc("#5a1f24", 0.6, 0.0), (0, bout + 0.02 * k, mz - 0.032 * k), 0.022 * k, (1.2, 0.8, 1.0))
            L.sphere(Mc("#e86a7a", 0.6, 0.0), (0, bout + 0.018 * k, mz - 0.04 * k), 0.012 * k, (1.2, 0.8, 0.6))
        # yeux et joues
        for sx in (-1, 1):
            oe = (sx * rt * 0.42, ty - rt * 0.78, tz + rt * 0.18)
            L.sphere(m_oeil, oe, 0.018 * k, (1, 0.8, 1.2))
            L.sphere(m_blanc, (oe[0] + 0.006 * k, oe[1] - 0.012 * k, oe[2] + 0.008 * k), 0.0065 * k)
            L.sphere(Mc("#f08a96", 0.8, 0.0), (sx * rt * 0.62, ty - rt * 0.62, tz - rt * 0.2), 0.016 * k, (1.2, 0.6, 0.8))
        # oreilles
        for sx in (-1, 1):
            base = (sx * rt * 0.6, ty + rt * 0.1, tz + rt * 0.7)
            if oreilles == "rondes":
                L.sphere(mc, (base[0] * 1.3, base[1], base[2] + 0.01 * k), 0.065 * k, (1, 0.5, 1))
                L.sphere(mi, (base[0] * 1.3, base[1] - 0.018 * k, base[2] + 0.01 * k), 0.047 * k, (1, 0.4, 1))
            elif oreilles in ("pointues", "pointues_grandes"):
                hh = 0.07 * k * (1.4 if oreilles == "pointues_grandes" else 1)
                L.tige(mc, base, (base[0] * 1.2, base[1], base[2] + hh), 0.035 * k, 4, r2=0.002, lisse=False)
                L.tige(mi, (base[0], base[1] - 0.012 * k, base[2]), (base[0] * 1.2, base[1] - 0.014 * k, base[2] + hh * 0.75),
                       0.022 * k, 4, r2=0.002, lisse=False)
            elif oreilles == "longues":
                L.sphere(mc, (base[0] * 0.8, base[1], base[2] + 0.08 * k), 1.0, (0.025 * k, 0.015 * k, 0.09 * k), 2)
                L.sphere(mi, (base[0] * 0.8, base[1] - 0.01 * k, base[2] + 0.08 * k), 1.0, (0.016 * k, 0.008 * k, 0.07 * k), 2)
            elif oreilles == "tombantes":
                L.sphere(Mc(C["sombre"], 0.8, 0.05), (sx * rt * 0.95, ty + rt * 0.05, tz + rt * 0.1), 1.0, (0.02 * k, 0.04 * k, 0.065 * k), 2)
            elif oreilles == "petites":
                L.sphere(mc, (base[0], base[1], base[2]), 0.03 * k, (1, 0.6, 1))
        # suppléments d'espèce
        if "cornes" in sup:
            for sx in (-1, 1):
                L.tige(Mc("#d8cfbf", 0.5, 0.0), (sx * rt * 0.3, ty + rt * 0.2, tz + rt * 0.85),
                       (sx * rt * 0.45, ty + rt * 0.75, tz + rt * 1.35), 0.014 * k, 8, r2=0.004)
        if "bois" in sup:
            for sx in (-1, 1):
                b0 = (sx * rt * 0.3, ty + rt * 0.1, tz + rt * 0.85)
                b1 = (sx * rt * 0.8, ty + rt * 0.2, tz + rt * 1.8)
                L.tige(Mc("#9a7448", 0.7, 0.0), b0, b1, 0.01 * k)
                L.tige(Mc("#9a7448", 0.7, 0.0), ((b0[0] + b1[0]) / 2, b0[1], (b0[2] + b1[2]) / 2),
                       (sx * rt * 1.1, ty, tz + rt * 1.5), 0.008 * k)
        if "barbiche" in sup:
            L.tige(Mc(C["ventre"], 0.8, 0.0), (0, bout + 0.02, mz - 0.03 * k), (0, bout + 0.03, mz - 0.08 * k), 0.012 * k, 6, r2=0.002)
        if "piquants" in sup:
            for i in range(26):
                a = i * 2.4
                u = (i % 9) / 8.0
                bx, by = math.cos(a) * lx * 0.7, -ly * 0.8 + u * ly * 1.8
                L.tige(Mc("#6b4a33", 0.8, 0.05), (bx, by, hz + 0.05 * k), (bx * 1.5, by + 0.03 * k, hz + 0.12 * k), 0.012 * k, 4, r2=0.0)
        if "carapace" in sup:
            L.sphere(Mc("#5f8a44", 0.6, 0.1), (0, 0.01, hz + 0.02 * k), 1.0, (lx * 1.25, ly * 1.2, 0.09 * k), 2)
        if "laine" in sup:
            for i in range(14):
                a = i * 0.9
                L.sphere(Mc("#f6f2ea", 0.95, 0.05), (math.cos(a) * lx * 0.7, -ly * 0.6 + (i % 5) * ly * 0.3, hz + 0.04 * k), 0.045 * k)
        if "criniere" in sup:
            for i in range(5):
                L.sphere(Mc(C["sombre"], 0.8, 0.05), (0, ty + rt * 0.6 + i * 0.03 * k, tz + rt * 0.6 - i * 0.03 * k), 0.025 * k, (0.7, 1, 1.2))
        # queue
        bal = 0.0 if phase is None else 0.35 * math.sin(t)
        qb = (0, ly * 0.95, hz + 0.01 * k)
        if queue == "fine":
            pts = [qb]
            for i in range(1, 8):
                u = i / 7
                pts.append((math.sin(bal + u * 2.2) * 0.04 * k * u, ly * 0.95 + u * 0.2 * k, hz + 0.01 * k - 0.04 * k * math.sin(u * 3) + 0.06 * k * u * u))
            for i in range(len(pts) - 1):
                L.tige(Mc(C["interieur"] if heros.get("espece") == "souris" else C["corps"], 0.7, 0.0), pts[i], pts[i + 1],
                       0.011 * k * (1 - i / 9), 6)
        elif queue in ("touffue", "panache"):
            grand = 1.6 if queue == "panache" else 1.0
            L.sphere(mc, (bal * 0.03, ly + 0.07 * k, hz + 0.05 * k * grand), 1.0, (0.04 * k * grand, 0.07 * k * grand, 0.05 * k * grand), 2,
                     rx=math.radians(-35 if queue == "touffue" else 30))
            if queue == "panache":
                L.sphere(mc, (bal * 0.03, ly + 0.08 * k, hz + 0.15 * k), 0.06 * k, (1, 1, 1.1))
            else:
                L.sphere(Mc("#f6f2ea", 0.8, 0.0), (bal * 0.03, ly + 0.13 * k, hz + 0.08 * k), 0.03 * k)
        elif queue == "pompon":
            L.sphere(Mc("#f6f2ea", 0.95, 0.05), (0, ly + 0.01 * k, hz + 0.02 * k), 0.035 * k)
        elif queue in ("levee", "courte_levee"):
            hq = 0.16 if queue == "levee" else 0.08
            L.tige(mc, qb, (bal * 0.05, ly + 0.05 * k, hz + hq * k), 0.016 * k, 8, r2=0.012 * k)
        elif queue == "tire_bouchon":
            for i in range(8):
                a = i * 0.9
                L.sphere(mi, (0.015 * k * math.cos(a), ly + 0.005 * i * k, hz + 0.015 * k * math.sin(a) + 0.02 * k), 0.008 * k)
        elif queue == "courte":
            L.sphere(mc, (0, ly + 0.005, hz + 0.01 * k), 0.022 * k)
        accessoires(L, heros, C, k, (tx, ty, tz), rt, hz, lx, ly)

    def accessoires(L, heros, C, k, tete, rt, hz, lx, ly):
        tx, ty, tz = tete
        acc = heros.get("accessoires") or []
        ma = Mc(C["accent"], 0.85, 0.08, echelle=8.0)
        if "bonnet" in acc:
            L.cylindre(Mc(melange(C["accent"], "#ffffff", 0.75), 0.9, 0.05), (tx, ty + rt * 0.05, tz + rt * 0.62), rt * 0.56, rt * 0.2, 20)
            L.cylindre(ma, (tx, ty + rt * 0.05, tz + rt * 0.8), rt * 0.5, rt * 0.7, 20, r2=rt * 0.1)
            L.sphere(Mc("#ffffff", 0.95, 0.05), (tx, ty + rt * 0.12, tz + rt * 1.55), rt * 0.2)
        if "chapeau" in acc:
            L.cylindre(ma, (tx, ty, tz + rt * 0.7), rt * 1.0, rt * 0.06, 24)
            L.cylindre(ma, (tx, ty, tz + rt * 0.75), rt * 0.55, rt * 0.5, 24)
        if "couronne" in acc:
            for i in range(6):
                a = i * math.pi / 3
                L.cylindre(Mc("#e0b040", 0.3, 0.0, metal=0.7), (tx + rt * 0.45 * math.cos(a), ty + rt * 0.45 * math.sin(a), tz + rt * 0.75),
                           rt * 0.12, rt * 0.35, 4, r2=0.0, lisse=False)
        if "echarpe" in acc or "foulard" in acc:
            L.tore(ma, (0, ty + rt * 0.55, tz - rt * 0.75), rt * 0.62, rt * 0.18, rx=math.radians(-25))
            L.boite(ma, (rt * 0.35, ty - rt * 0.05, tz - rt * 1.1), (rt * 0.28, rt * 0.12, rt * 0.6), rx=math.radians(-15))
            for i in range(3):
                L.boite(Mc(C["accent2"], 0.85, 0.0), (rt * 0.35, ty - rt * 0.1, tz - rt * (0.95 + i * 0.18)), (rt * 0.3, rt * 0.13, rt * 0.05))
        if "clochette" in acc or "noeud" in acc:
            L.tore(Mc(C["accent"], 0.7, 0.0), (0, ty + rt * 0.55, tz - rt * 0.75), rt * 0.6, rt * 0.08, rx=math.radians(-25))
            if "clochette" in acc:
                L.sphere(Mc("#e0b040", 0.3, 0.0, metal=0.8), (0, ty - rt * 0.05, tz - rt * 1.05), rt * 0.2)
            else:
                for sx in (-1, 1):
                    L.sphere(Mc(C["accent"], 0.7, 0.0), (sx * rt * 0.25, ty - rt * 0.05, tz - rt * 0.95), rt * 0.18, (1.3, 0.6, 1))
        if "sac" in acc or "panier" in acc:
            couleur = "#a0703f" if "sac" in acc else "#c9a060"
            L.boite(Mc(couleur, 0.85, 0.1), (lx * 0.9, 0.0, hz + 0.02 * k), (0.035 * k, 0.1 * k, 0.07 * k))
            L.tige(Mc("#6b4a33", 0.8, 0.0), (lx * 0.9, -0.04 * k, hz + 0.055 * k), (-lx * 0.5, -0.04 * k, hz + 0.09 * k), 0.006 * k)
        if "cape" in acc:
            L.sphere(ma, (0, 0.02 * k, hz + 0.05 * k), 1.0, (lx * 1.15, ly * 0.95, 0.05 * k), 2)
        if "lunettes" in acc:
            for sx in (-1, 1):
                L.tore(Mc("#2b2b30", 0.4, 0.0), (sx * rt * 0.42, ty - rt * 0.85, tz + rt * 0.18), rt * 0.2, rt * 0.04, rx=math.radians(90))
        if "lanterne" in acc:
            L.boite(M("lampe", "#ffd27a", rug=0.3, var=0.0, emission=2.0), (lx * 1.2, -ly * 0.3, hz + 0.02), (0.04 * k, 0.04 * k, 0.05 * k))

    def roulant(L, heros, phase, parle, wagon=False):
        esp = heros.get("espece")
        C = couleurs_heros(heros)
        t = 0.0 if phase is None else phase * 2 * math.pi
        bob = 0.0 if phase is None else 0.006 * abs(math.sin(2 * t))
        ma = Mc(C["corps"], 0.55, 0.05, echelle=5.0)
        mn = Mc("#2b2b30", 0.5, 0.03)
        mor = Mc("#e0b040", 0.3, 0.0, metal=0.7)

        def roue(x, y, r, larg=0.04):
            L.tige(mn, (x - larg / 2, y, r), (x + larg / 2, y, r), r, 20)
            L.tige(Mc("#d63a3c" if C["corps"] != COULEURS["rouge"] else "#f2c53d", 0.5, 0.0),
                   (x - larg / 2 - 0.002, y, r), (x + larg / 2 + 0.002, y, r), r * 0.45, 14)
            a = -t
            L.boite(Mc("#f4efe6", 0.5, 0.0), (x + (larg / 2 + 0.004) * (1 if x > 0 else -1), y + math.sin(a) * r * 0.6, r + math.cos(a) * r * 0.6),
                    (0.008, 0.025, 0.025))

        if esp in ("charrette", "chariot"):
            L.boite(Mc("#a0703f", 0.8, 0.1), (0, 0.02, 0.2 + bob), (0.3, 0.42, 0.12))
            L.boite(ma, (0, 0.02, 0.29 + bob), (0.32, 0.44, 0.06))
            for sx in (-1, 1):
                roue(sx * 0.18, 0.05, 0.13, 0.03)
                L.tige(Mc("#7a5434", 0.8, 0.0), (sx * 0.1, -0.18, 0.2 + bob), (sx * 0.1, -0.42, 0.16 + bob), 0.012)
            L.sphere(Mc("#e2b65a", 0.95, 0.1), (0, 0.02, 0.33 + bob), 0.13, (1, 1.3, 0.5))
            return
        if wagon:
            L.boite(Mc(C["accent"] if C["accent"] != C["corps"] else "#3f7fd0", 0.55, 0.05), (0, 0, 0.2 + bob), (0.26, 0.42, 0.18))
            for y in (-0.21, 0.21):
                L.boite(Mc("#f4efe6", 0.6, 0.0), (0, y, 0.3 + bob), (0.28, 0.03, 0.025))
            L.boite(mn, (0, 0, 0.1 + bob), (0.24, 0.44, 0.04))
            for sx in (-1, 1):
                for y in (-0.13, 0.13):
                    roue(sx * 0.12, y, 0.065, 0.03)
            L.sphere(Mc("#f2c53d", 0.6, 0.0), (0, -0.04, 0.34 + bob), 0.06)
            L.sphere(Mc("#e86aa0", 0.6, 0.0), (0.05, 0.08, 0.33 + bob), 0.05)
            return
        tram = esp == "tramway"
        # châssis
        L.boite(mn, (0, 0.02, 0.1 + bob), (0.26, 0.58, 0.05))
        if tram:
            L.boite(ma, (0, 0.02, 0.27 + bob), (0.28, 0.6, 0.3))
            L.boite(Mc("#bfe3f2", 0.2, 0.0), (0, 0.02, 0.32 + bob), (0.29, 0.5, 0.1))
            L.boite(Mc("#f4efe6", 0.6, 0.0), (0, 0.02, 0.43 + bob), (0.26, 0.56, 0.03))
            L.tige(mn, (0, 0.02, 0.45 + bob), (0, 0.1, 0.62 + bob), 0.008)
            front_y = -0.28
        else:
            # chaudière, boîte à fumée et visage
            L.tige(ma, (0, -0.24, 0.24 + bob), (0, 0.1, 0.24 + bob), 0.12, 24)
            L.tige(mor, (0, -0.06, 0.24 + bob), (0, -0.04, 0.24 + bob), 0.125, 24)
            L.tige(Mc("#3a3a40", 0.4, 0.0), (0, -0.27, 0.24 + bob), (0, -0.24, 0.24 + bob), 0.118, 24)
            front_y = -0.27
            visage = Mc("#e8e2d8", 0.5, 0.0)
            L.tige(visage, (0, front_y - 0.012, 0.24 + bob), (0, front_y, 0.24 + bob), 0.1, 24)
            # cheminée
            L.cylindre(mn, (0, -0.17, 0.33 + bob), 0.035, 0.12, 14, r2=0.05)
            L.cylindre(mor, (0, -0.17, 0.45 + bob), 0.055, 0.02, 14)
            # cabine
            L.boite(ma, (0, 0.2, 0.3 + bob), (0.28, 0.2, 0.32))
            L.boite(Mc(C["accent"] if C["accent"] != C["corps"] else assombrir(C["corps"], 0.4), 0.5, 0.0), (0, 0.2, 0.48 + bob), (0.32, 0.26, 0.04))
            for sx in (-1, 1):
                L.boite(Mc("#bfe3f2", 0.2, 0.0), (sx * 0.141, 0.2, 0.36 + bob), (0.005, 0.11, 0.1))
            L.boite(Mc("#bfe3f2", 0.2, 0.0), (0, 0.099, 0.37 + bob), (0.18, 0.005, 0.09))
            # chasse-neige
            L.poly(Mc("#d63a3c" if C["corps"] != COULEURS["rouge"] else "#2b2b30", 0.5, 0.0),
                   [(-0.13, -0.27, 0.13 + bob), (0.13, -0.27, 0.13 + bob), (0, -0.37, 0.06 + bob), (-0.13, -0.27, 0.06 + bob), (0.13, -0.27, 0.06 + bob)],
                   [(0, 2, 1), (0, 3, 2), (1, 2, 4)])
            # fumée
            if phase is not None or parle:
                n = 3 if not parle else 4
                for i in range(n):
                    u = ((phase or 0.0) + i / n) % 1.0
                    rr = 0.035 + 0.04 * u + (0.03 if parle else 0.0)
                    L.sphere(Mc("#f4f6f8", 0.95, 0.04), (0.02 * math.sin(u * 6), -0.17 + 0.18 * u, 0.5 + bob + 0.22 * u), rr)
        # roues
        for sx in (-1, 1):
            for y in ((-0.16, 0.0, 0.16) if not tram else (-0.18, 0.2)):
                roue(sx * 0.13, y, 0.075, 0.035)
        # bielle
        a = -t
        for sx in (-1, 1):
            L.boite(Mc("#c8ccd4", 0.3, 0.0, metal=0.8), (sx * 0.155, math.sin(a) * 0.04, 0.075 + math.cos(a) * 0.04), (0.01, 0.36, 0.012))
        # visage (yeux, sourire, joues)
        fz = 0.27 + bob
        fy = front_y - 0.015
        for sx in (-1, 1):
            L.sphere(Mc("#1a1418", 0.15, 0.0), (sx * 0.035, fy, fz), 0.017, (1, 0.6, 1.25))
            L.sphere(M("reflet", "#ffffff", rug=0.1, var=0.0, emission=1.0), (sx * 0.035 + 0.006, fy - 0.008, fz + 0.007), 0.006)
            L.sphere(Mc("#f08a96", 0.8, 0.0), (sx * 0.065, fy + 0.003, fz - 0.035), 0.016, (1.2, 0.5, 0.8))
        if parle:
            L.sphere(Mc("#5a1f24", 0.6, 0.0), (0, fy, fz - 0.05), 0.022, (1.3, 0.5, 1.0))
        else:
            for i in range(7):
                u = -1 + i / 3
                L.sphere(Mc("#5a1f24", 0.6, 0.0), (0.03 * u, fy, fz - 0.045 - 0.012 * (1 - u * u)), 0.006)
        if parle:
            L.sphere(M("lampe", "#ffd27a", rug=0.3, var=0.0, emission=3.0), (0, front_y - 0.01, 0.38 + bob), 0.025)

    def faire_heros(opts):
        t0 = time.time()
        with open(opts["plan"], encoding="utf-8") as f:
            donnees = json.load(f)
        sortie = opts["sortie"]
        os.makedirs(sortie, exist_ok=True)
        heros = donnees["plan"].get("heros") or {}
        fait, raison = heros_faisable(heros)
        if not fait:
            with open(os.path.join(sortie, "heros.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 1, "lot": donnees.get("lot"), "nom": heros.get("nom"), "gabarit": heros.get("gabarit"),
                           "espece": heros.get("espece"), "fait": False, "raison": raison}, f, ensure_ascii=False, indent=1)
            print("HEROS", raison)
            return
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        g = heros["gabarit"]
        roul = g == "roulant"
        k = ESPECES_4P.get(heros.get("espece"), (0, 0, 0, 0, 1.0))[4] if not roul else 1.0
        ortho = (0.78 * k) if not roul else 1.1
        cd = bpy.data.cameras.new("heros")
        cd.type = "ORTHO"
        cd.ortho_scale = ortho
        cam = bpy.data.objects.new("heros", cd)
        sc.collection.objects.link(cam)
        cible = Vector((0, 0, 0.17 * k if not roul else 0.22))
        d = 20.0
        cam.location = cible + Vector((0, -d * math.cos(INCL), d * math.sin(INCL)))
        cam.rotation_euler = (math.pi / 2 - INCL, 0, 0)
        sc.camera = cam
        eclairage(sc, donnees["plan"].get("saison") or "ete")
        bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, 0))
        attrape = bpy.context.active_object
        attrape.name = "attrape_ombre"
        attrape.is_shadow_catcher = True
        cell = TAILLE_CELLULE
        debruit = regler_rendu(sc, cell, cell, int(opts.get("echantillons_heros", 64)), transparent=True,
                               debruitage=int(opts.get("debruitage", 0)))
        directions = (("bas", 0.0), ("haut", math.pi), ("droite", math.pi / 2))
        colonnes = [("marche", i / 6.0, False) for i in range(6)] + [("repos", None, False), ("parle", None, True)]
        lignes = list(directions)
        avec_wagons = roul and heros.get("espece") == "train" and "wagons" in (heros.get("accessoires") or [])
        np = _np()
        nl = len(lignes) + (1 if avec_wagons else 0)
        planche = np.zeros((nl * cell, len(colonnes) * cell, 4), dtype=np.float32)
        t_rendu = time.time()
        n_images = 0

        def une_image(construire, rz, chemin):
            L = Lot("heros")
            construire(L)
            objs = L.finir("heros", biseau=0.0)
            for o in objs:
                o.rotation_euler = (0, 0, rz)
            sc.render.filepath = chemin
            bpy.ops.render.render(write_still=True)
            for o in objs:
                me = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.meshes.remove(me)
            return lire_rgba(chemin)

        for li, (nom_dir, rz) in enumerate(lignes):
            for ci, (nom_col, phase, parle) in enumerate(colonnes):
                chemin = f"/tmp/heros_{li}_{ci}.png"
                if roul:
                    img = une_image(lambda L: roulant(L, heros, phase, parle), rz, chemin)
                else:
                    img = une_image(lambda L: quatre_pattes(L, heros, phase, parle), rz, chemin)
                planche[li * cell:(li + 1) * cell, ci * cell:(ci + 1) * cell] = img
                n_images += 1
        if avec_wagons:
            for ci, (nom_dir, rz) in enumerate(lignes):
                img = une_image(lambda L: roulant(L, heros, None, False, wagon=True), rz, f"/tmp/wagon_{ci}.png")
                planche[len(lignes) * cell:(len(lignes) + 1) * cell, ci * cell:(ci + 1) * cell] = img
                n_images += 1
        t_rendu = time.time() - t_rendu
        png = os.path.join(sortie, "heros.png")
        ecrire_rgba(planche, png)
        webp = enregistrer_webp(sc, png, os.path.join(sortie, "heros.webp"), qualite=90, alpha=True)
        # ancre : le point du sol sous le héros (origine), en pixels de la cellule
        v = world_to_camera_view(sc, cam, Vector((0, 0, 0)))
        ancre = [round(v.x * cell, 1), round((1 - v.y) * cell, 1)]
        # aperçu sur fond clair
        fond = np.ones_like(planche)
        fond[..., :3] = (0.93, 0.92, 0.88)
        a = planche[..., 3:4]
        compo = fond * (1 - a) + np.concatenate([planche[..., :3], np.ones_like(a)], axis=2) * a
        compo[..., 3] = 1
        ecrire_rgba(reduire(compo, 2), os.path.join(sortie, "apercu_heros.png"))
        import resource
        info = {"version": 1, "lot": donnees.get("lot"), "nom": heros.get("nom"), "gabarit": g, "espece": heros.get("espece"),
                "couleurs": heros.get("couleurs"), "accessoires": heros.get("accessoires"), "fait": True,
                "fichier": "heros.webp" if webp else "heros.png", "cellule": [cell, cell],
                "lignes": [d[0] for d in lignes] + (["wagon (bas, haut, droite)"] if avec_wagons else []),
                "colonnes": [f"marche_{i + 1}" for i in range(6)] + ["repos", "parle"],
                "miroir": "gauche = ligne « droite » retournée horizontalement",
                "ancre": ancre, "px_par_unite_cellule": round(cell / ortho, 4),
                "echelle_sur_carte": round((2048 / ORTHO) / (cell / ortho), 4),
                "note_echelle": "taille d'affichage sur une carte = px_par_unite de carte.json / px_par_unite_cellule",
                "rendu": {"images": n_images, "debruitage": debruit, "duree_rendu_s": round(t_rendu, 1)}}
        with open(os.path.join(sortie, "heros.json"), "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        mesures = {"duree_totale_s": round(time.time() - t0, 1), "duree_rendu_s": round(t_rendu, 1),
                   "memoire_max_mo_blender": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}
        with open(os.path.join(sortie, "mesures.json"), "w", encoding="utf-8") as f:
            json.dump(mesures, f, ensure_ascii=False, indent=1)
        print("HEROS", json.dumps(mesures))

    def principal():
        opts = _arguments()
        if opts["mode"] == "heros":
            faire_heros(opts)
        elif opts["mode"] == "sonde":
            formats = [i.identifier for i in bpy.context.scene.render.image_settings.bl_rna.properties["file_format"].enum_items]
            print("SONDE", bpy.app.version_string, "webp" if "WEBP" in formats else "sans webp",
                  "oidn" if getattr(bpy.app.build_options, "openimagedenoise", False) else "sans oidn")
        else:
            faire_carte(opts)
            if opts.get("deux_fois"):
                o2 = dict(opts, nom="fond_bis")
                faire_carte(o2)
                import controle_carte
                r = controle_carte.comparer(os.path.join(opts["sortie"], "fond.png"), os.path.join(opts["sortie"], "fond_bis.png"))
                with open(os.path.join(opts["sortie"], "determinisme.json"), "w", encoding="utf-8") as f:
                    json.dump(r, f, ensure_ascii=False, indent=1)
                print("DETERMINISME", json.dumps(r, ensure_ascii=False))

    principal()

# ================================================================== lanceur (au poste)
else:
    import subprocess
    from pathlib import Path

    ICI = Path(__file__).resolve().parent
    SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    IMAGE = "myiafactory/blender"
    DUREE_MAX = 1800              # 30 min : au-delà, le rendu est arrêté
    MEMOIRE_MAX = 6 * 1024 ** 3   # 6 Go (le conteneur est de toute façon borné à 4 Go)
    SERVICES_A_SURVEILLER = ("svc-voix-essai", "svc-generation-3d", "svc-emission-trajet", "svc-generation-musique")

    def _serveur():
        chemin = Path.home() / "MyIAFactory" / "serveurs.json"
        return json.loads(chemin.read_text(encoding="utf-8"))[0]

    def _ssh(s, commande, delai=900):
        cmd = ["ssh", "-i", os.path.expanduser(s["cle"]), "-o", "BatchMode=yes", f'{s["utilisateur"]}@{s["hote"]}', commande]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=delai, creationflags=SANS_FENETRE,
                              encoding="utf-8", errors="replace")

    def _scp(s, *args):
        cmd = ["scp", "-q", "-i", os.path.expanduser(s["cle"]), "-o", "BatchMode=yes", *args]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=600, creationflags=SANS_FENETRE)

    def charge_du_serveur(s, sonde=None):
        """(libre, raisons, relevé) : pas de rendu si une génération de voix ou d'image tourne, si un autre rendu
        Blender tourne, si la charge est forte, ou si le service sondé répond lentement."""
        noms = " ".join(SERVICES_A_SURVEILLER)
        cmd = ("cat /proc/loadavg; nproc; "
               f"sudo -n docker ps -q --filter ancestor={IMAGE} | wc -l; "
               f"sudo -n docker stats --no-stream --format '{{{{.Name}}}} {{{{.CPUPerc}}}} {{{{.MemUsage}}}}' {noms} 2>/dev/null; ")
        if sonde:
            cmd += f"echo SONDE $(curl -s -o /dev/null -m 8 -w '%{{http_code}} %{{time_total}}' '{sonde}')"
        r = _ssh(s, cmd, 120)
        lignes = r.stdout.strip().splitlines()
        raisons = []
        try:
            charge1 = float(lignes[0].split()[0])
            coeurs = int(lignes[1])
            blender = int(lignes[2])
        except (IndexError, ValueError):
            return False, ["serveur injoignable ou réponse illisible"], r.stdout + r.stderr
        if blender:
            raisons.append(f"{blender} rendu(s) Blender déjà en cours")
        if charge1 > coeurs * 0.7:
            raisons.append(f"charge {charge1} pour {coeurs} cœurs")
        for l in lignes[3:]:
            if l.startswith("SONDE"):
                p = l.split()
                if len(p) < 3 or not p[1].startswith(("2", "3", "4")) or float(p[2]) > 1.5:
                    raisons.append(f"service sondé lent ou muet ({' '.join(p[1:])})")
                continue
            p = l.split()
            if len(p) >= 2 and p[1].endswith("%"):
                cpu = float(p[1].rstrip("%"))
                if cpu > 60:
                    raisons.append(f"{p[0]} occupé ({cpu:.0f} % de processeur) : génération en cours ?")
        return not raisons, raisons, "\n".join(lignes)

    def lancer(mode, plan, sortie, taille=2048, echantillons=24, deux_fois=False, sonde=None, attendre=True):
        s = _serveur()
        libre, raisons, releve = charge_du_serveur(s, sonde)
        print("RELEVE_AVANT", releve.replace("\n", " | "))
        if not libre:
            print("SERVEUR_OCCUPE", " ; ".join(raisons))
            return 4
        cible = f'{s["utilisateur"]}@{s["hote"]}'
        lot = Path(plan).stem
        job = f"modelisation/jobs/carte-{lot}-{mode}-{int(time.time())}"
        r = _ssh(s, f"mkdir -p ~/{job}/sortie && chmod 777 ~/{job}/sortie", 60)
        if r.returncode:
            print("serveur injoignable :", r.stderr[-200:])
            return 2
        for local, distant in ((ICI / "carte_conte.py", "carte_conte.py"), (ICI / "controle_carte.py", "controle_carte.py"),
                               (Path(plan), "plan.json")):
            r = _scp(s, str(local), f"{cible}:{job}/{distant}")
            if r.returncode:
                print("envoi impossible :", r.stderr[-200:])
                return 2
        opts = f"--taille {taille} --echantillons {echantillons}" + (" --deux_fois 1" if deux_fois else "")
        nom = f"carte-{int(time.time())}"
        script = f"""
cd ~/{job}
id=$(sudo -n docker run -d --name {nom} --network none --read-only --tmpfs /tmp:rw,size=1g --memory 4g --cpus 4 \
  --pids-limit 256 --cap-drop ALL --security-opt no-new-privileges -v $PWD:/work:rw {IMAGE} \
  blender -b --python-exit-code 7 -P /work/carte_conte.py -- {mode} /work/plan.json {opts})
cg=/sys/fs/cgroup/system.slice/docker-$id.scope
t0=$(date +%s.%N); s0=$(date +%s); pic=0; arret=""
while [ "$(sudo -n docker inspect -f '{{{{.State.Running}}}}' $id 2>/dev/null)" = "true" ]; do
  c=$(sudo -n cat $cg/memory.peak 2>/dev/null || sudo -n cat $cg/memory.current 2>/dev/null || echo 0)
  [ "$c" -gt "$pic" ] 2>/dev/null && pic=$c
  el=$(( $(date +%s) - s0 ))
  if [ "$el" -gt {DUREE_MAX} ]; then sudo -n docker kill $id >/dev/null; arret="duree"; fi
  if [ "$pic" -gt {MEMOIRE_MAX} ]; then sudo -n docker kill $id >/dev/null; arret="memoire"; fi
  sleep 1
done
t1=$(date +%s.%N)
echo "MESURE duree_s=$(awk "BEGIN{{printf \\"%.1f\\", $t1 - $t0}}") memoire_pic_octets=$pic arret=$arret code=$(sudo -n docker inspect -f '{{{{.State.ExitCode}}}}' $id) oom=$(sudo -n docker inspect -f '{{{{.State.OOMKilled}}}}' $id)"
sudo -n docker logs $id 2>&1 | grep -E '^(CARTE|CONTROLE|ALERTE|HEROS|DETERMINISME|SONDE|Error|Traceback|  File|[A-Za-z]+Error)' | tail -60
sudo -n docker rm $id >/dev/null
ls -la sortie
"""
        r = _ssh(s, script, DUREE_MAX + 600)
        print(r.stdout[-6000:])
        if r.stderr.strip():
            print("ERREUR_SSH", r.stderr[-1500:])
        os.makedirs(sortie, exist_ok=True)
        r2 = _ssh(s, f"ls ~/{job}/sortie", 60)
        for f in r2.stdout.split():
            _scp(s, f"{cible}:{job}/sortie/{f}", os.path.join(sortie, f))
        libre, raisons, releve = charge_du_serveur(s, sonde)
        print("RELEVE_APRES", releve.replace("\n", " | "))
        _ssh(s, f"rm -rf ~/{job}", 60)
        return 0

    if __name__ == "__main__":
        a = sys.argv[1:]
        if len(a) < 2 or a[0] not in ("carte", "heros", "sonde"):
            print(__doc__)
            sys.exit(2)

        def opt(nom, defaut):
            return a[a.index(nom) + 1] if nom in a else defaut

        sys.exit(lancer(a[0], a[1], opt("--sortie", str(ICI / "carte_conte" / "sortie" / Path(a[1]).stem / a[0])),
                        int(opt("--taille", 2048)), int(opt("--echantillons", 24)), "--deux-fois" in a, opt("--sonde", None)))
