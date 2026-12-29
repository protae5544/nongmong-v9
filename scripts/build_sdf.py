"""build_sdf.py — Prompt 2: สร้าง SDF + mesh ร่าง V10 จากตาราง parámetro
[v10 / Prompt 2] อ่าน work/param_table_draft.json → SDF บนกริด → marching cubes → mesh

หน่วย: เมตร / Y ขึ้น / หน้า +Z / สมมาตร X=0 / เท้า Y=0 / สูง 1.71
ข้อบังคับ: res ≤ 192, float32, RAM ≤ 2.5 GB (เช็คทุกก้อน), ห้ามทับไฟล์เดิม

ผลลัพธ์
  work/BODY_SDF_v01.npz   กริด SDF (float32) + bounds
  work/BODY_SDF_v01.ply   mesh ที่ได้
  renders/BODY_SDF_v01_4views.png
"""
import json
import os
import sys
import time

import numpy as np
import psutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdf_lib as S

F = np.float32
RES = int(os.environ.get("RES", "128"))
MARGIN = 0.03
TAG = os.environ.get("TAG", "v01")
LIMIT_MB = 2500


def rss_mb():
    return psutil.Process().memory_info().rss / 1e6


def guard(tag):
    m = rss_mb()
    if m > LIMIT_MB:
        raise SystemExit(f"[STOP] RSS {m:.0f} MB > {LIMIT_MB} MB ที่ {tag}")
    return m


t0 = time.time()
print("[ขั้นที่] Prompt 2 — สร้าง SDF + mesh (BODY_SDF_%s)" % TAG)
print("[จะทำอะไร] อ่านตาราง parámetro → ประเมิน SDF บนกริด %d³ → marching cubes" % RES)
print("[คำสั่ง] .venv/bin/python -u scripts/build_sdf.py")
print("[เหตุผล] ได้ทรงจริงไว้ตรวจ/แก้ต่อ ก่อนใส่หน้า-เสื้อผ้าในขั้นถัดไป")

parts = json.load(open("work/param_table_draft.json"))
parts = S.mirror_parts(parts)
print(f"  จำนวน part (หลัง mirror): {len(parts)}  RSS={rss_mb():.0f}MB")
guard("โหลดตาราง")

# ---------- ขอบเขต + กริดลูกบาศก์เท่ากันทุกแกน ----------
lo = np.array([1e9] * 3)
hi = np.array([-1e9] * 3)
for m in parts:
    if m["type"] == "ellipsoid":
        c = np.asarray(m["c"], float)
        r = np.asarray(m["r"], float)
        lo = np.minimum(lo, c - r)
        hi = np.maximum(hi, c + r)
    elif m["type"] == "torus":
        c = np.asarray(m["c"], float)
        e = np.array([m["R"] + m["r"]] * 3, float)
        ax = m.get("axis", "Z")
        e[{"X": 0, "Y": 1, "Z": 2}[ax]] = m["r"]
        lo = np.minimum(lo, c - e)
        hi = np.maximum(hi, c + e)
    else:
        a = np.asarray(m["a"], float)
        b = np.asarray(m["b"], float)
        lo = np.minimum(lo, np.minimum(a, b) - max(m["r1"], m["r2"]))
        hi = np.maximum(hi, np.maximum(a, b) + max(m["r1"], m["r2"]))
lo -= MARGIN
hi += MARGIN
ctr = (lo + hi) / 2
ext = float((hi - lo).max())
h = ext / (RES - 1)
lo = ctr - ext / 2
hi = ctr + ext / 2
print(f"  bounds {np.round(lo, 3)} .. {np.round(hi, 3)}  h={h*1000:.1f} mm")

_cache = f"work/BODY_SDF_{TAG}.npz"
if os.environ.get("REUSE", "0") == "1" and os.path.exists(_cache):
    _z = np.load(_cache)
    if int(_z["res"]) == RES and np.allclose(_z["lo"], lo, atol=1e-3) and np.allclose(_z["hi"], hi, atol=1e-3):
        grid = _z["sdf"]
        print("  ใช้กริด SDF เดิมจาก", _cache)
        _skip = True
    else:
        _skip = False
else:
    _skip = False
xs = np.linspace(lo[0], hi[0], RES, dtype=F)
ys = np.linspace(lo[1], hi[1], RES, dtype=F)
zs = np.linspace(lo[2], hi[2], RES, dtype=F)
grid = np.full((RES, RES, RES), 1e3, F)
if _skip:
    grid = np.load(_cache)["sdf"]

# ---------- ประเมิน SDF ทีละแผ่น z (คุม RAM) ----------
t1 = time.time()
X, Y = np.meshgrid(xs, ys, indexing="ij")
chunk = 16
for k0 in (range(0, 0) if _skip else range(0, RES, chunk)):
    k1 = min(k0 + chunk, RES)
    P = np.empty((RES, RES, k1 - k0, 3), F)
    P[..., 0] = X[:, :, None]
    P[..., 1] = Y[:, :, None]
    P[..., 2] = zs[None, None, k0:k1]
    grid[:, :, k0:k1] = S.sdf_all(P, parts, k_default=0.06)
    if k0 % 32 == 0:
        print(f"   z {k0:3d}-{k1:3d}  {time.time()-t1:5.1f}s  RSS={rss_mb():.0f}MB", flush=True)
guard("ประเมิน SDF")
print(f"  SDF เสร็จใน {time.time()-t1:.1f}s  ช่วงค่า {grid.min():.3f}..{grid.max():.3f}")

np.savez_compressed(f"work/BODY_SDF_{TAG}.npz", sdf=grid, lo=lo, hi=hi, res=RES)
print(f"  บันทึก work/BODY_SDF_{TAG}.npz  ({os.path.getsize(f'work/BODY_SDF_{TAG}.npz')/1e6:.1f} MB)")

# ---------- marching cubes ----------
from skimage import measure
import trimesh

t2 = time.time()
verts, faces, _, _ = measure.marching_cubes(grid, level=0.0, spacing=(h, h, h))
verts = (verts + lo).astype(np.float64)
me = trimesh.Trimesh(verts, faces, process=True)
print(f"  ก่อนซ่อม: watertight={me.is_watertight} components={len(me.split(only_watertight=False))}")
trimesh.repair.fill_holes(me)
trimesh.repair.fix_normals(me)
me.update_faces(me.nondegenerate_faces())
me.remove_unreferenced_vertices()
print(f"  หลังซ่อม: watertight={me.is_watertight} components={len(me.split(only_watertight=False))}")
print(f"  marching cubes {time.time()-t2:.1f}s  V={len(me.vertices)} F={len(me.faces)}  RSS={rss_mb():.0f}MB")

# ลบขั้นบันได marching cubes ด้วย Taubin smoothing
if os.environ.get("SMOOTH", "1") == "1":
    t3 = time.time()
    from trimesh.smoothing import filter_taubin
    me = filter_taubin(me, lamb=0.5, nu=0.53, iterations=12)
    print(f"  Taubin smoothing 12 รอบ {time.time()-t3:.1f}s  watertight={me.is_watertight}")

# จัดเท้าให้อยู่ Y=0 เป๊ะ (marching cubes ทำให้คลาด ~1 ช่องกริด)
dy = -float(me.bounds[0][1])
if abs(dy) > 1e-6:
    me.apply_translation([0.0, dy, 0.0])
    print(f"  เลื่อน mesh ขึ้น {dy*1000:+.1f} mm ให้เท้าอยู่ Y=0")

vol = float(me.volume)
if vol < 0:
    me.invert()
    vol = -vol
    print("  กลับทิศ normals (ปริมาตรติดลบ)")
me.export(f"work/BODY_SDF_{TAG}.ply")

b = me.bounds
print("=" * 62)
print(f"  watertight      : {me.is_watertight}")
print(f"  winding_consistent: {me.is_winding_consistent}")
print(f"  ปริมาตร          : {vol*1000:.1f} L")
print(f"  bounds X {b[0][0]:+.3f}..{b[1][0]:+.3f}  Y {b[0][1]:+.3f}..{b[1][1]:+.3f}  Z {b[0][2]:+.3f}..{b[1][2]:+.3f}")
print(f"  สูงรวม          : {b[1][1]-b[0][1]:.3f} m (เป้า 1.71 ±2%)")
print(f"  เท้า Y          : {b[0][1]:+.4f} (เป้า 0 ±5 mm)")
print(f"  สมมาตร X        : |min+max| = {abs(b[0][0]+b[1][0])*1000:.2f} mm")
print(f"  เวลารวม         : {time.time()-t0:.1f}s  RSS={rss_mb():.0f}MB")
print("=" * 62)

# ---------- เรนเดอร์ 4 มุม ----------
import render_audit as R
from PIL import Image

V_ = np.asarray(me.vertices, np.float32)
Fa = np.asarray(me.faces, np.int32)
Ca = np.tile(np.array([[120, 200, 130]], np.uint8), (len(Fa), 1))
sheet, tiles, _ = R.render_4views({"body": (V_, Fa, Ca)}, mode="solid", size=512, ssaa=2, verbose=True)
Image.fromarray(sheet).save(f"renders/BODY_SDF_{TAG}_4views.png")
print(f"  บันทึก renders/BODY_SDF_{TAG}_4views.png  RSS={rss_mb():.0f}MB")
