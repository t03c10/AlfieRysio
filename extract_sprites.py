"""Cuts the two-cat sprite sheet into transparent PNG frames.

Usage:  python extract_sprites.py [spritesheet.jpg]
Output: sprites/<cat>/<anim>_<n>.png  +  sprites/meta.json (foot anchors)
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

SRC = sys.argv[1] if len(sys.argv) > 1 else "spritesheet.jpg"
OUT = "sprites"
CATS = ["brown", "silver"]
ANIMS = ["idle", "walk", "run", "sit", "sleep", "jump", "play", "stretch"]

a = np.array(Image.open(SRC).convert("RGB")).astype(int)
# erase the row labels / titles (y0, y1, x1) so they can't merge with a cat
LABELS = [(30, 72, 1190), (95, 134, 252), (253, 291, 198), (406, 451, 198), (552, 590, 178),
          (698, 744, 210), (848, 888, 204), (992, 1037, 374), (1144, 1189, 248),
          (1342, 1384, 1190), (1404, 1445, 252), (1559, 1605, 198), (1713, 1743, 200),
          (1848, 1894, 180), (1979, 2025, 210), (2121, 2159, 210), (2266, 2313, 374),
          (2409, 2456, 248)]
for y0, y1, x1 in LABELS:
    a[y0:y1, 48:x1] = (194, 201, 209)
r, g, b = a[..., 0], a[..., 1], a[..., 2]
# background + grid lines are a flat bluish grey; cats have black outlines
bluish = (b - r >= 7) & (b >= g - 2) & (a.min(2) >= 95)
lab, n = ndi.label(bluish)
sz = ndi.sum(bluish, lab, range(1, n + 1))
bg = np.isin(lab, [i + 1 for i, s in enumerate(sz) if s > 2500])
fg = ndi.binary_opening(~bg, iterations=1)
lab, n = ndi.label(fg, structure=np.ones((3, 3)))
idx = range(1, n + 1)
sizes = np.array(ndi.sum(fg, lab, idx))
coms = ndi.center_of_mass(fg, lab, idx)
objs = ndi.find_objects(lab)

main = [i for i in range(n) if sizes[i] > 1200]
main.sort(key=lambda i: coms[i][0])
rows = [[main[0]]]
for i in main[1:]:
    if coms[i][0] - np.mean([coms[j][0] for j in rows[-1]]) > 60:
        rows.append([i])
    else:
        rows[-1].append(i)
assert len(rows) == 16, [len(x) for x in rows]

meta = {}
for ri, row in enumerate(rows):
    cat, anim = CATS[ri // 8], ANIMS[ri % 8]
    row.sort(key=lambda i: coms[i][1])
    os.makedirs(f"{OUT}/{cat}", exist_ok=True)
    meta.setdefault(cat, {})[anim] = []
    for ci, m in enumerate(row):
        ys, xs = objs[m]
        y0, y1, x0, x1 = ys.start - 2, ys.stop + 2, xs.start - 2, xs.stop + 2
        own = lab[y0:y1, x0:x1] == m + 1
        keep = ndi.binary_fill_holes(own) | own
        rgba = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
        rgba[..., :3] = a[y0:y1, x0:x1]
        rgba[..., 3] = np.where(keep, 255, 0)
        Image.fromarray(rgba, "RGBA").save(f"{OUT}/{cat}/{anim}_{ci}.png")
        meta[cat][anim].append({"ax": (xs.start + xs.stop) / 2 - x0, "ay": float(ys.stop - y0)})
json.dump(meta, open(f"{OUT}/meta.json", "w"), indent=1)
print({c: {k: len(v) for k, v in d.items()} for c, d in meta.items()})
