"""Contrôles automatiques d'une carte de conte rendue par carte_conte.py.

Tourne dans le conteneur Blender (lecture de l'image par bpy, calcul par numpy) juste après le rendu, ou à la main
sur un dossier rapatrié (lecture par Pillow si elle est installée) :

    python controle_carte.py <dossier>                   # fond.png (ou fond.webp) + carte.json du dossier
    python controle_carte.py --meme <image_a> <image_b>  # graine déterministe : les deux rendus sont identiques

Contrôles (plan docs/superpowers/plans/2026-12-19-carte-contes.md, tâche 3) :
- aucun pixel transparent dans le fond ;
- aucune zone unie de plus de 3 % de l'image (blocs de 16 px presque sans variation, voisins et de même teinte) ;
- chaque lieu d'étape a sa porte et sa brique dans le cadre (coordonnées pixels de carte.json) ;
- même plan = même image (empreinte identique de deux rendus).
"""
import hashlib
import json
import os
import sys

import numpy as np

ZONE_UNIE_MAX = 0.03      # part de l'image
BLOC = 16                 # côté minimal d'un bloc, en pixels (1/64 de l'image au-delà de 1024 px)
ECART_UNI = 2.5           # écart type (0..255) sous lequel un bloc est « uni »
TEINTE_PROCHE = 6.0       # deux blocs unis voisins dont les moyennes diffèrent de moins forment une même zone


def lire_image(chemin):
    """Image en tableau (hauteur, largeur, 4) d'entiers 0..255, ligne 0 en haut."""
    try:
        from PIL import Image
        with Image.open(chemin) as im:
            return np.asarray(im.convert("RGBA"), dtype=np.uint8).copy()
    except ImportError:
        import bpy
        img = bpy.data.images.load(chemin, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        # bpy : ligne 0 en bas, valeurs 0..1 déjà dans l'espace du fichier (PNG sRGB lu en octets)
        tab = np.flipud(px.reshape(h, w, 4))
        return np.clip(np.round(tab * 255.0), 0, 255).astype(np.uint8)


def pixels_transparents(rgba) -> int:
    return int((rgba[..., 3] < 255).sum())


def plus_grande_zone_unie(rgba, bloc=None, ecart=ECART_UNI, proche=TEINTE_PROCHE) -> float:
    """Part de l'image couverte par la plus grande zone unie (blocs unis voisins de teinte proche).
    Bloc proportionnel à l'image : le contrôle juge la même surface de carte à toute résolution."""
    if bloc is None:
        bloc = max(BLOC, min(rgba.shape[:2]) // 64)
    rgb = rgba[..., :3].astype(np.float32)
    h, w = rgb.shape[:2]
    nh, nw = h // bloc, w // bloc
    b = rgb[:nh * bloc, :nw * bloc].reshape(nh, bloc, nw, bloc, 3).transpose(0, 2, 1, 3, 4).reshape(nh, nw, bloc * bloc, 3)
    moy = b.mean(axis=2)
    ec = b.std(axis=2).max(axis=2)
    uni = ec < ecart
    vu = np.zeros((nh, nw), dtype=bool)
    meilleure = 0
    for i in range(nh):
        for j in range(nw):
            if not uni[i, j] or vu[i, j]:
                continue
            pile, n = [(i, j)], 0
            vu[i, j] = True
            while pile:
                a, c = pile.pop()
                n += 1
                for da, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    x, y = a + da, c + dc
                    if 0 <= x < nh and 0 <= y < nw and uni[x, y] and not vu[x, y] \
                            and np.abs(moy[x, y] - moy[a, c]).max() < proche:
                        vu[x, y] = True
                        pile.append((x, y))
            meilleure = max(meilleure, n)
    return meilleure / float(nh * nw)


def lieux_hors_cadre(carte) -> list:
    """Lieux d'étape dont la porte ou la brique sort de l'image (ou n'a pas de coordonnées)."""
    w, h = carte["taille"]
    etapes = set(carte.get("lieux_d_etape") or [l["id"] for l in carte["lieux"]])
    defauts = []
    for l in carte["lieux"]:
        if l["id"] not in etapes:
            continue
        pts = [l.get("porte_px"), l.get("centre_px")]
        if any(p is None for p in pts):
            defauts.append(f"{l['id']} : coordonnées absentes")
            continue
        for p in pts:
            if not (0 <= p[0] < w and 0 <= p[1] < h):
                defauts.append(f"{l['id']} : point {p} hors de l'image {w}x{h}")
                break
    return defauts


def empreinte(chemin) -> str:
    """Empreinte des pixels (pas du fichier : l'en-tête PNG peut changer sans que l'image change)."""
    return hashlib.sha256(lire_image(chemin).tobytes()).hexdigest()


def comparer(chemin_a, chemin_b) -> dict:
    """Deux rendus du même plan. Cycles sur processeur à plusieurs fils peut changer un pixel d'un niveau (ordre des
    sommes en virgule flottante) : « même image » = écart d'au plus 1 niveau sur moins de 0,001 % des pixels."""
    a, b = lire_image(chemin_a).astype(np.int16), lire_image(chemin_b).astype(np.int16)
    if a.shape != b.shape:
        return {"meme_image": False, "identiques": False, "raison": "tailles différentes"}
    d = np.abs(a - b).max(axis=2)
    part = float((d > 0).mean())
    return {"identiques": bool(d.max() == 0), "meme_image": bool(d.max() <= 1 and part < 1e-5),
            "ecart_max": int(d.max()), "part_pixels_differents": part,
            "empreinte_a": hashlib.sha256(a.tobytes()).hexdigest(), "empreinte_b": hashlib.sha256(b.tobytes()).hexdigest()}


def controler(dossier) -> dict:
    fond = next((os.path.join(dossier, n) for n in ("fond.png", "fond.webp") if os.path.exists(os.path.join(dossier, n))), None)
    if fond is None:
        return {"ok": False, "defauts": ["fond absent"]}
    rgba = lire_image(fond)
    with open(os.path.join(dossier, "carte.json"), encoding="utf-8") as f:
        carte = json.load(f)
    transp = pixels_transparents(rgba)
    zone = plus_grande_zone_unie(rgba)
    hors = lieux_hors_cadre(carte)
    taille_ok = list(rgba.shape[1::-1]) == list(carte["taille"])
    defauts = []
    if transp:
        defauts.append(f"{transp} pixels transparents")
    if zone > ZONE_UNIE_MAX:
        defauts.append(f"zone unie de {zone:.1%} (au plus {ZONE_UNIE_MAX:.0%})")
    defauts += hors
    if not taille_ok:
        defauts.append(f"taille {rgba.shape[1]}x{rgba.shape[0]} différente de carte.json {carte['taille']}")
    return {"ok": not defauts, "pixels_transparents": transp, "zone_unie_max": round(zone, 4),
            "lieux_hors_cadre": hors, "empreinte": hashlib.sha256(rgba.tobytes()).hexdigest(), "defauts": defauts}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    if "--" in sys.argv:          # lancé par Blender : arguments après --
        args = sys.argv[sys.argv.index("--") + 1:]
    if args[:1] == ["--meme"] and len(args) == 3:
        r = comparer(args[1], args[2])
        print(json.dumps(r, ensure_ascii=False))
        sys.exit(0 if r["meme_image"] else 1)
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    r = controler(args[0])
    print(json.dumps(r, ensure_ascii=False, indent=1))
    sys.exit(0 if r["ok"] else 1)
