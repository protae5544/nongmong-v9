"""shell_thumbnails.py — ตารางภาพย่อราย shell ของ prim3 (ใช้ระบุว่า shell ไหนคือส่วนไหน)
แต่ละช่อง: เงาตัวทั้งตัวสีเทาอ่อน + shell นั้นสีแดง, มุมหน้าและมุมข้าง, พร้อมเลข comp
"""
import json, os, sys
import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_audit as R

GLB = "SK_NongMong_V9_fin.glb"
CELL = 132
COL, ROW = 8, 6

scene = trimesh.load(GLB, process=False)
G = scene.geometry["Mesh0_3"]
Tw = scene.graph.get("Node2_4", scene.graph.base_frame)[0]
V = np.asarray(trimesh.transform_points(np.asarray(G.vertices, np.float64), Tw), np.float32)
F = np.asarray(G.faces, np.int32)
m = trimesh.Trimesh(V, F, process=False)
m.merge_vertices()
m.update_faces(m.nondegenerate_faces())
parts = sorted(m.split(only_watertight=False), key=lambda p: -len(p.faces))

allV = np.vstack([p.vertices for p in parts])
lo, hi = allV.min(0), allV.max(0)
ctr = (lo + hi) / 2
half = float((hi - lo).max()) / 2 * 1.06

BODY_HINT = (0.985 * len(parts) if False else None)
# เงาตัวทั้งตัว: ใช้ทุก comp ยกเว้นตัวเอง (ทำครั้งเดียว: ตัวเต็มจาง ๆ)
VFULL = np.asarray(m.vertices, np.float32)
FFULL = np.asarray(m.faces, np.int32)
CFULL = np.full((len(FFULL), 3), 215, np.uint8)

views = [R.VIEWS[0], R.VIEWS[1]]


def render_pair(Vc, Fc):
    imgs = []
    for name, vd in views:
        img, _ = R.render_view(VFULL, FFULL, CFULL, vd, ctr, half, CELL, CELL, shade=False)
        img2, _ = R.render_view(np.asarray(Vc, np.float32), np.asarray(Fc, np.int32),
                                np.full((len(Fc), 3), (225, 80, 50), np.uint8), vd, ctr, half,
                                CELL, CELL, shade=False, zbuf_preset=None) if False else (None, None)
        imgs.append(img)
    return imgs


sheets = []
page = 0
for start in range(0, len(parts), COL * ROW):
    sheet = Image.new("RGB", (COL * CELL, ROW * (CELL * 2 + 14)), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for k in range(COL * ROW):
        i = start + k
        if i >= len(parts):
            break
        p = parts[i]
        cx, cy = (k % COL) * CELL, (k // COL) * (CELL * 2 + 14)
        for j, (name, vd) in enumerate(views):
            base, _ = R.render_view(VFULL, FFULL, CFULL, vd, ctr, half, CELL, CELL, shade=False)
            over, _ = R.render_view(np.asarray(p.vertices, np.float32), np.asarray(p.faces, np.int32),
                                    np.full((len(p.faces), 3), (225, 70, 40), np.uint8), vd, ctr, half,
                                    CELL, CELL, shade=False)
            # compositing: ใช้ over เฉพาะพิกเซลที่ไม่ใช่ BG
            mask = (over != R.BG).any(2)
            base[mask] = over[mask]
            sheet.paste(Image.fromarray(base), (cx, cy + j * (CELL + 14)))
        d.rectangle([cx, cy, cx + CELL - 1, cy + CELL - 1], outline=(0, 0, 0))
        d.text((cx + 3, cy + 2), f"c{i:02d} f{len(p.faces)}", fill=(0, 0, 0))
        if k % COL == 0 and k > 0:
            pass
    sheets.append(sheet)
    page += 1
    sheet.save(f"renders/shells_page{page}.png")
    print("saved", f"renders/shells_page{page}.png")
print("total parts", len(parts))
