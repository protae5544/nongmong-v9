"""diag_shells.py — แยก shell ของ prim3 แล้วจำแนกด้วยสี texture
ผลลัพธ์:
  work/shells_classified.json  (ทุก shell + สี + หมวดที่เดา)
  renders/shell_classes.png    (ภาพตรวจ: เขียว=ผิว, ฟ้า=เสื้อผ้า, ชมพู=หน้า, ส้ม=ครีบ, เหลือง=ของถือ)
"""
import json, sys, os
import numpy as np
import trimesh
import psutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_audit as R

GLB = "SK_NongMong_V9_fin.glb"
scene = trimesh.load(GLB, process=False)
G = scene.geometry["Mesh0_3"]
Tw = scene.graph.get("Node2_4", scene.graph.base_frame)[0]
V = np.asarray(trimesh.transform_points(np.asarray(G.vertices, np.float64), Tw), np.float32)
F = np.asarray(G.faces, np.int64)
C = R.face_colors(G).astype(np.float32)
UV = np.asarray(G.visual.uv)

m = trimesh.Trimesh(V, F, process=False, use_uv=False)
m.merge_vertices()
m.update_faces(m.nondegenerate_faces())
# map: face index ของ m -> สี (คำนวณ barycenter uv ใหม่จาก m)
img = np.asarray(G.visual.material.baseColorTexture.convert("RGB"))
h, w, _ = img.shape


def face_color(uva):
    u = uva.mean(1) % 1.0
    px = np.clip((u[:, 0] * (w - 1)).astype(int), 0, w - 1)
    py = np.clip(((1 - u[:, 1]) * (h - 1)).astype(int), 0, h - 1)
    return img[py, px].astype(np.float32)


parts = m.split(only_watertight=False)
parts = sorted(parts, key=lambda p: -len(p.faces))
rows, shaped = [], []
for i, p in enumerate(parts):
    # uv ของ p: ต้อง map กลับด้วยตำแหน่ง vertex → ใช้ barycenter ของ face ใน m ไม่ได้ตรง ๆ
    # ใช้วิธี: หา face ใน m ที่ centroid ตรงกัน (round)
    cen = np.round(p.triangles_center, 6)
    key = set(map(tuple, cen))
    idx = [j for j, tc in enumerate(m.triangles_center) if tuple(np.round(tc, 6)) in key]
    col = face_color(UV[m.faces[idx]]) if idx else np.zeros((1, 3), np.float32)
    mc = col.mean(0)
    r_, g_, b_ = mc
    # จำแนกคร่าว ๆ ด้วยสี
    if g_ > r_ * 1.12 and g_ > b_ * 1.15 and g_ > 55:
        cls = "skin"
    elif r_ > 150 and g_ > 90 and b_ < 90 and r_ > g_ * 1.25:
        cls = "fin"
    elif abs(r_ - g_) < 22 and abs(g_ - b_) < 22 and r_ > 110:
        cls = "cloth_white"
    elif r_ > g_ * 1.15 and (r_ > 90):
        cls = "cloth_red"
    else:
        cls = "other"
    rows.append(dict(comp=i, faces=int(len(p.faces)), verts=int(len(p.vertices)),
                     centroid=[round(float(x), 4) for x in p.centroid],
                     bmin=[round(float(x), 4) for x in p.bounds[0]],
                     bmax=[round(float(x), 4) for x in p.bounds[1]],
                     mean_rgb=[round(float(x), 1) for x in mc], cls=cls,
                     watertight=bool(p.is_watertight)))
    shaped.append(p)

json.dump(rows, open("work/shells_classified.json", "w"), indent=1)
from collections import Counter
print(Counter(r["cls"] for r in rows))
print("RSS %.0f MB" % (psutil.Process().memory_info().rss / 1e6))

# --- เรนเดอร์ตรวจ: สีตามหมวด ---
PAL = {"skin": (110, 200, 110), "cloth_white": (90, 140, 235), "cloth_red": (235, 90, 150),
       "fin": (250, 160, 40), "other": (255, 255, 60)}
parts_render = {}
for r, p in zip(rows, shaped):
    col = np.repeat(np.array([PAL[r["cls"]]], np.uint8), len(p.faces), 0)
    parts_render[f"c{r['comp']:02d}_{r['cls']}"] = (
        np.asarray(p.vertices, np.float32), np.asarray(p.faces, np.int32), col)

sheet, tiles, _ = R.render_4views(parts_render, mode="full", size=512, ssaa=1)
from PIL import Image
Image.fromarray(sheet).save("renders/shell_classes.png")
print("saved renders/shell_classes.png")
