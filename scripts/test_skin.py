"""test_skin.py — ทดสอบ rig จริง (ไม่ใช่แค่ตรวจโครงสร้าง)
ทำ linear blend skinning บน CPU ด้วยข้อมูลใน GLB เอง (JOINTS_0/WEIGHTS_0/IBM/node tree)
แล้วหมุนกระดูกหาง → ถ้าผิวขยับตาม = skin ทำงานแบบเดียวกับที่ viewer ทำ
ผลลัพธ์: renders/NONGMONG_v10_skin_test.png (rest | tail bent)
"""
import json
import struct
import sys
import os

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_audit as R
from PIL import Image

GLB = "work/NONGMONG_v10_rigged.glb"
raw = open(GLB, "rb").read()
jl = struct.unpack_from("<I", raw, 12)[0]
js = json.loads(raw[20:20 + jl])
off = 20 + jl
bl = struct.unpack_from("<I", raw, off)[0]
BIN = raw[off + 8:off + 8 + bl]

CT = {5126: ("f4", 4), 5123: ("u2", 2), 5125: ("u4", 4), 5121: ("u1", 1)}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_acc(i):
    a = js["accessors"][i]
    bv = js["bufferViews"][a["bufferView"]]
    dt, sz = CT[a["componentType"]]
    n = NC[a["type"]]
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    arr = np.frombuffer(BIN, dtype=np.dtype("<" + dt), count=a["count"] * n, offset=start)
    return arr.reshape(a["count"], n) if n > 1 else arr


prim = js["meshes"][0]["primitives"][0]
A = prim["attributes"]
V = read_acc(A["POSITION"]).astype(np.float64)
JN = read_acc(A["JOINTS_0"]).astype(np.int64)
W = read_acc(A["WEIGHTS_0"]).astype(np.float64)
F = read_acc(prim["indices"]).astype(np.int64).reshape(-1, 3)
IBM = read_acc(js["skins"][0]["inverseBindMatrices"]).astype(np.float64).reshape(-1, 4, 4)
IBM = np.transpose(IBM, (0, 2, 1))          # column-major → row-major
nodes = js["nodes"]
nj = len(js["skins"][0]["joints"])
print(f"[test] V={len(V)} F={len(F)} joints={nj} weights_sum≈{W.sum(1).mean():.4f}")


def world_mats(rot_deg=None):
    """คำนวณ world matrix ของแต่ละ joint (รองรับ translation + rotation รอบแกน X/Y/Z)"""
    n = len(nodes)
    local = []
    for i, nd in enumerate(nodes):
        m = np.eye(4)
        t = nd.get("translation", [0, 0, 0])
        if rot_deg and i in rot_deg:
            ax, ang = rot_deg[i]
            c, s = np.cos(ang), np.sin(ang)
            r = np.eye(4)
            if ax == "X":
                r[1, 1], r[1, 2], r[2, 1], r[2, 2] = c, -s, s, c
            elif ax == "Y":
                r[0, 0], r[0, 2], r[2, 0], r[2, 2] = c, s, -s, c
            else:
                r[0, 0], r[0, 1], r[1, 0], r[1, 1] = c, -s, s, c
            m = np.eye(4)
            m[:3, :3] = r[:3, :3]
        m[:3, 3] = t
        local.append(m)
    parent = [-1] * n
    for i, nd in enumerate(nodes):
        for c in nd.get("children", []):
            parent[c] = i
    Wm = [None] * n

    def calc(i):
        if Wm[i] is not None:
            return Wm[i]
        Wm[i] = local[i] if parent[i] < 0 else calc(parent[i]) @ local[i]
        return Wm[i]

    for i in range(n):
        calc(i)
    return np.array(Wm)


def skin(rot=None):
    Wm = world_mats(rot)
    M = np.array([Wm[j] @ IBM[k] for k, j in enumerate(js["skins"][0]["joints"])])
    out = np.zeros_like(V)
    for c in range(4):
        m = M[JN[:, c]]                      # (V,4,4)
        v = np.concatenate([V, np.ones((len(V), 1))], 1)[:, :, None]
        out += W[:, c][:, None] * (m @ v)[:, :3, 0]
    return out


rest = skin()
# หมุนกระดูกหางทีละข้อ (สะสม) รอบแกน X (ม้วนขึ้น-ลง) + Y (ซ้าย-ขวา)
tail_idx = [i for i, nd in enumerate(nodes) if nd.get("name", "").startswith("tail_")]
rot = {}
for k, i in enumerate(tail_idx[2:]):
    rot[i] = ("X", np.radians(7.0))
bent = skin(rot)
mv = np.linalg.norm(bent - rest, axis=1)
print(f"[test] กระดูกหาง {len(tail_idx)} ข้อ, ขยับ {len(tail_idx[2:])} ข้อ")
print(f"[test] vertex ที่ขยับ >1 mm: {(mv>0.001).sum()} / {len(V)}  สูงสุด {mv.max()*100:.1f} cm")
print(f"[test] ปลายหาง (tail node สุดท้าย) เดิม {np.round(rest[np.argmax(np.abs(sorted(rest[:,2]))[0])],3)}")

C = np.tile(np.array([[120, 195, 140]], np.uint8), (len(F), 1))
Fa = F.astype(np.int32)
s1, _, _ = R.render_4views({"rest": (rest.astype(np.float32), Fa, C)}, mode="solid", size=420, ssaa=1, verbose=False)
s2, _, _ = R.render_4views({"bent": (bent.astype(np.float32), Fa, C)}, mode="solid", size=420, ssaa=1, verbose=False)
sheet = np.hstack([s1, np.full((s1.shape[0], 12, 3), 255, np.uint8), s2])
os.makedirs("renders", exist_ok=True)
Image.fromarray(sheet).save("renders/NONGMONG_v10_skin_test.png")
print("[test] บันทึก renders/NONGMONG_v10_skin_test.png (ซ้าย=rest ขวา=bent)")
