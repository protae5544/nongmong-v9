"""assemble.py — P3/P5/P6/P7: ประกอบร่าง + ตา + สี/ลาย + เสื้อผ้า → GLB
- ร่าง: work/BODY_SDF_v07.ply (marching cubes)
- ตา: Mesh0_6 จาก V9 (มี UV ชี้ไปที่ atlas ม่านตา)
- เสื้อผ้า/ผ้าคาด: Mesh0_3 จาก V9 (มี UV ชี้ atlas ผ้า) → สเกล/จัดให้เข้าร่างใหม่
- สี: atlas 2560² ของ V9 (work/v9_texture.png) + UV แบบ tiling ต่อโซน

ผลลัพธ์: work/NONGMONG_v10_assembled.glb + renders/NONGMONG_v10_4views.png
"""
import json
import os
import sys
import time

import numpy as np
import psutil
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdf_lib as S

F = np.float32
ATLAS = "work/v9_texture.png"
TAG = os.environ.get("TAG", "v10")


def rss():
    return psutil.Process().memory_info().rss / 1e6


def log(*a):
    print(*a, flush=True)
    open("work/.heartbeat", "a").close()


# ---------------------------------------------------------------- atlas tiles
# atlas 5x5 (tile 512 px) — (col, row_from_top)
TILE = {
    "green": (1, 0), "teal": (2, 0), "pale": (3, 0), "cream": (4, 0),
    "gingham": (0, 1), "fabric": (1, 1), "leather": (2, 1), "green2": (3, 1), "iris": (4, 1),
    "pink": (0, 2), "orange": (1, 2), "flag": (2, 2), "gold": (3, 2), "darkred": (4, 2),
    "brown": (0, 3), "redpink": (1, 3), "cheek": (2, 3), "blue": (3, 3),
    "cream2": (0, 4),
}


def tile_rect(name, shrink=0.16):
    c, r = TILE[name]
    x0, x1 = c / 5.0, (c + 1) / 5.0
    y0, y1 = 1.0 - (r + 1) / 5.0, 1.0 - r / 5.0
    dx, dy = (x1 - x0) * shrink, (y1 - y0) * shrink
    return x0 + dx, x1 - dx, y0 + dy, y1 - dy


# ---------------------------------------------------------------- 1) ร่างกาย
t0 = time.time()
body = trimesh.load(os.environ.get("BODY", "work/BODY_SDF_v08.ply"), process=False)
V = np.asarray(body.vertices, np.float64)
Fc = np.asarray(body.faces, np.int32)
log(f"[1] ร่าง: V={len(V)} F={len(Fc)}  {rss():.0f}MB")

parts = json.load(open("work/param_table_draft.json"))
parts = S.mirror_parts(parts)
geo = [m for m in parts if m.get("op") != "sub"]

# ---------------------------------------------------------------- 2) แบ่งโซนสีต่อ vertex
P = V.astype(F)
best = np.full(len(V), 1e9, F)
region = np.zeros(len(V), np.int16)
names = []
for gi, m in enumerate(geo):
    d = S.sdf_part(P, m).astype(F)
    sel = d < best
    best[sel] = d[sel]
    region[sel] = gi
    names.append((m["name"], m.get("region", "")))
log(f"[2] แบ่งโซนจาก part ที่ใกล้สุด: {len(geo)} part  {time.time()-t0:.1f}s")

reg_of = np.array([r for _, r in names])
# โซนสี: green (ตัว) / cream (ท้อง+ปาก) / pink (แก้ม) / orange (หนาม)
zone = np.full(len(V), 0, np.int8)          # 0=green
_rg = reg_of[region].astype(str)
_spike = np.array([str(x).startswith(("spike", "ridge")) for x in _rg])
zone[_spike] = 3
zone[_rg == "torso"] = 0
zone[_rg == "tail"] = 0
# ท้อง/อก ด้านหน้า = ครีม
belly_patch = (reg_of[region] == "torso") & (V[:, 2] > 0.02) & (np.abs(V[:, 0]) < 0.30) & (V[:, 1] > 0.28) & (V[:, 1] < 0.92)
zone[belly_patch] = 1
# ปาก/จมูก = ครีม
muzzle_patch = (V[:, 1] > 1.09) & (V[:, 1] < 1.185) & (V[:, 2] > 0.28) & (np.abs(V[:, 0]) < 0.20)
zone[muzzle_patch] = 1
# แก้ม = ชมพู
for sx in (-1, 1):
    dch = np.linalg.norm(V - np.array([sx * 0.360, 1.290, 0.230]), axis=1)
    zone[dch < 0.135] = 2
log(f"  โซน: เขียว {int((zone==0).sum())} ครีม {int((zone==1).sum())} ชมพู {int((zone==2).sum())} ส้ม {int((zone==3).sum())}")

# ---------------------------------------------------------------- 3) UV แบบ tiling ต่อโซน
TILE_M = 0.16                                  # 1 tile = 16 cm ของผิว
cy = 0.0
u_cyl = np.arctan2(V[:, 2] - cy, V[:, 0]) / (2 * np.pi) + 0.5
v_cyl = (V[:, 1] - 0.0) / TILE_M
uv = np.zeros((len(V), 2), np.float64)


def _tri(x):
    """คลื่นสามเหลี่ยม: tiling แบบสะท้อน → ไม่มีรอยต่อ/แถบที่ขอบ tile"""
    t = np.mod(x, 2.0)
    return np.where(t > 1.0, 2.0 - t, t)


def put_uv(idx, tile_name, uu, vv, shrink=0.16):
    x0, x1, y0, y1 = tile_rect(tile_name, shrink)
    uv[idx, 0] = x0 + _tri(uu) * (x1 - x0)
    uv[idx, 1] = y0 + _tri(vv) * (y1 - y0)


gi_green = zone == 0
put_uv(gi_green, "green", u_cyl[gi_green] * 7.0, v_cyl[gi_green] * 1.0)
gi_cream = zone == 1
x0, x1, y0, y1 = tile_rect("cream", 0.25)
uv[gi_cream, 0] = 0.5 * (x0 + x1)
uv[gi_cream, 1] = 0.5 * (y0 + y1)
gi_pink = zone == 2
x0, x1, y0, y1 = tile_rect("pink", 0.30)
uv[gi_pink, 0] = 0.5 * (x0 + x1)
uv[gi_pink, 1] = 0.55 * (y0 + y1)
gi_or = zone == 3
put_uv(gi_or, "orange", u_cyl[gi_or] * 4.0, v_cyl[gi_or] * 1.0)
log("[3] UV ต่อโซนเสร็จ")

verts_all = [V]
faces_all = [Fc]
uv_all = [uv]
col_all = [None]

# ---------------------------------------------------------------- 4) ดวงตาจาก V9
sc = trimesh.load("SK_NongMong_V9_fin.glb", process=False)
eye_g = sc.geometry["Mesh0_6"]
eV = np.asarray(eye_g.vertices, np.float64) * 0.001
eF = np.asarray(eye_g.faces, np.int32)
eUV = np.asarray(eye_g.visual.uv, np.float64)
# แยก 2 ข้าง แล้ววางในเบ้าตาใหม่
eye_mesh = trimesh.Trimesh(eV, eF, process=False)
shells = eye_mesh.split(only_watertight=False)
EYE_TARGET = 0.235
for sh in shells:
    c = sh.centroid
    sx = 1.0 if c[0] > 0 else -1.0
    scale = EYE_TARGET / max(sh.extents[0], 1e-6)
    tgt = np.array([sx * 0.185, 1.398, 0.372])
    vv = (sh.vertices - c) * scale + tgt
    sel = np.isin(np.arange(len(eV)), sh.faces.ravel())  # ไม่ใช้ — คำนวณใหม่ข้างล่าง
    # หา face index ของ shell นี้จาก centroid ของ face
    fc = eV[eF].mean(1)
    fsel = np.linalg.norm(fc - c, axis=1) < (np.linalg.norm(sh.extents) * 1.2)
    faces_use = eF[fsel]
    used = np.unique(faces_use)
    remap = -np.ones(len(eV), np.int64)
    remap[used] = np.arange(len(used))
    vv = (eV[used] - c) * scale + tgt
    ff = remap[faces_use]
    verts_all.append(vv)
    faces_all.append(ff + sum(len(x) for x in verts_all[:-1]))
    # UV ใหม่: map ดวงตา (จาน x-y รอบศูนย์กลาง) ลงบน tile ม่านตา → รูม่านตาอยู่กลางพอดี
    ex0, ex1, ey0, ey1 = tile_rect("iris", 0.02)
    rel = (vv - tgt)[:, [0, 1]] / (EYE_TARGET * 0.5)
    uv_all.append(np.stack([ex0 + (rel[:, 0] * 0.5 + 0.5) * (ex1 - ex0),
                            ey0 + (rel[:, 1] * 0.5 + 0.5) * (ey1 - ey0)], 1))
    col_all.append(None)

n_eye_verts = sum(len(x) for x in verts_all[1:])
log(f"[4] ตา: {len(shells)} ข้าง, เพิ่ม {n_eye_verts} vertex")

# ---------------------------------------------------------------- 5) เสื้อผ้าจาก V9
cloth_g = sc.geometry["Mesh0_3"] if os.environ.get("CLOTH","1")=="1" else None
if cloth_g is None:
    log("[5] ข้ามเสื้อผ้า V9 (CLOTH=0) — จะทำเสื้อผ้าใหม่ให้เข้าร่างนี้")
    cV = np.zeros((0, 3)); cF = np.zeros((0, 3), np.int32); cUV = np.zeros((0, 2))
else:
    cV = np.asarray(cloth_g.vertices, np.float64) * 0.001
    cF = np.asarray(cloth_g.faces, np.int32)
    cUV = np.asarray(cloth_g.visual.uv, np.float64)
used = np.unique(cF) if len(cF) else np.zeros(0, np.int64)
remap = -np.ones(len(cV), np.int64)
remap[used] = np.arange(len(used))
cV2 = cV[used] if len(used) else np.zeros((0, 3))
# refit: สเกลตามความกว้างลำตัวใหม่/V9 แล้วเลื่อนให้เอวตรงกัน
SXZ = float(os.environ.get("CLOTH_SXZ", "1.10"))
SY = float(os.environ.get("CLOTH_SY", "0.92"))
DY = float(os.environ.get("CLOTH_DY", "-0.10"))
pivot = np.array([0.0, 0.55, 0.0])
cV2 = (cV2 - pivot) * np.array([SXZ, SY, SXZ]) + pivot + np.array([0.0, DY, 0.0])
if len(cV2):
    verts_all.append(cV2)
    faces_all.append(remap[cF] + sum(len(x) for x in verts_all[:-1]))
    uv_all.append(cUV[used])
    col_all.append(None)
log(f"[5] เสื้อผ้า: {len(cV2)} vertex (สเกล x{SXZ} y{SY} เลื่อน {DY})")

# ---------------------------------------------------------------- 6) รวม + GLB
Vf = np.vstack(verts_all)
Ff = np.vstack(faces_all).astype(np.int32)
UVf = np.vstack(uv_all)
log(f"[6] รวม: V={len(Vf)} F={len(Ff)}")

from PIL import Image
tex = Image.open(ATLAS).convert("RGB")
me = trimesh.Trimesh(Vf, Ff, process=False)
me.visual = trimesh.visual.TextureVisuals(uv=UVf, image=tex)
os.makedirs("work", exist_ok=True)
me.export(f"work/NONGMONG_{TAG}_assembled.glb")
sz = os.path.getsize(f"work/NONGMONG_{TAG}_assembled.glb") / 1e6
log(f"    บันทึก work/NONGMONG_{TAG}_assembled.glb ({sz:.1f} MB)  RSS={rss():.0f}MB")

# ---------------------------------------------------------------- 7) เรนเดอร์ 4 มุม
import render_audit as R
C = np.zeros((len(Ff), 3), np.uint8)
for i, f in enumerate(Ff):
    z = zone[f[0]] if f[0] < len(zone) else 0
    C[i] = [(120, 190, 120), (240, 235, 210), (240, 160, 170), (240, 150, 40)][z]
sheet, tiles, _ = R.render_4views({"nongmong": (Vf.astype(F), Ff, C)}, mode="full", size=512, ssaa=2)
from PIL import Image as I2
I2.fromarray(sheet).save(f"renders/NONGMONG_{TAG}_4views.png")

# เรนเดอร์พรีวิวแบบ "采样สีจาก atlas จริง" (ไม่ใช่ vertex color) เพื่อตรวจว่า UV ถูก
_a = np.asarray(tex.convert("RGB"), np.uint8)
_H, _W = _a.shape[:2]
_uvf = UVf[Ff].mean(1)
_xi = np.clip((_uvf[:, 0] * (_W - 1)).astype(np.int32), 0, _W - 1)
_yi = np.clip(((1.0 - _uvf[:, 1]) * (_H - 1)).astype(np.int32), 0, _H - 1)
Ctex = _a[_yi, _xi]
sheet2, _, _ = R.render_4views({"tex": (Vf.astype(F), Ff, Ctex)}, mode="full", size=512, ssaa=2)
I2.fromarray(sheet2).save(f"renders/NONGMONG_{TAG}_tex_4views.png")
log(f"[8] renders/NONGMONG_{TAG}_tex_4views.png (สีจาก atlas จริง)")
log(f"[7] renders/NONGMONG_{TAG}_4views.png  เวลารวม {time.time()-t0:.1f}s RSS={rss():.0f}MB")
