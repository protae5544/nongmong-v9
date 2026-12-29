"""export_rig.py — P8: ใส่กระดูกถึงปลายหาง + ส่งออก GLB ที่มี skin
ไม่มี Blender → เขียน glTF 2.0 (skin/JOINTS_0/WEIGHTS_0/inverseBindMatrices) เอง

อินพุต : work/NONGMONG_v10_assembled.glb
เอาต์พุต: work/NONGMONG_v10_rigged.glb  +  work/rig_joints_v10.json
"""
import json
import os
import struct
import sys
import time

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SRC = "work/NONGMONG_v10_assembled.glb"
OUT = "work/NONGMONG_v10_rigged.glb"

# ---------------------------------------------------------------- 1) กระดูก
# (name, parent, head) หน่วยเมตร — สอดคล้องกับ param table
J = []
J.append(("root", -1, (0.0, 0.30, 0.05)))
J.append(("spine_01", 0, (0.0, 0.52, 0.045)))
J.append(("spine_02", 1, (0.0, 0.88, 0.010)))
J.append(("neck", 2, (0.0, 1.05, 0.000)))
J.append(("head", 3, (0.0, 1.33, 0.000)))
J.append(("head_end", 4, (0.0, 1.62, 0.000)))
for s in (1, -1):
    p = "L" if s > 0 else "R"
    b = len(J)
    J.append((f"shoulder_{p}", 2, (s * 0.272, 0.890, 0.020)))
    J.append((f"elbow_{p}", b, (s * 0.395, 0.765, 0.040)))
    J.append((f"wrist_{p}", b + 1, (s * 0.450, 0.625, 0.075)))
    J.append((f"hand_end_{p}", b + 2, (s * 0.480, 0.545, 0.100)))
for s in (1, -1):
    p = "L" if s > 0 else "R"
    b = len(J)
    J.append((f"hip_{p}", 0, (s * 0.190, 0.300, 0.010)))
    J.append((f"knee_{p}", b, (s * 0.200, 0.180, 0.015)))
    J.append((f"ankle_{p}", b + 1, (s * 0.205, 0.080, 0.030)))
    J.append((f"toe_{p}", b + 2, (s * 0.205, 0.040, 0.220)))
# หาง: 10 ข้อ ตามเส้น C-curl (คำนวณตรงจากสูตรเดียวกับ param_table)
import math
TAIL_Y, TAIL_Z_ROOT, TAIL_Z_BASE = 0.420, -0.240, -0.420
SPIRAL_C = np.array([0.0, TAIL_Y + 0.220, TAIL_Z_BASE])
R0, R1, PHI_MAX = 0.220, 0.035, 5.8
tb = len(J)
J.append(("tail_00", 0, (0.0, TAIL_Y, TAIL_Z_ROOT)))
prev = tb
for i in range(1, 10):
    t = i / 9.0
    if i == 1:
        p = np.array([0.0, TAIL_Y, TAIL_Z_BASE])
    else:
        phi = PHI_MAX * (i - 1) / 8.0
        Rr = R0 + (R1 - R0) * (phi / PHI_MAX)
        p = SPIRAL_C + Rr * np.array([0.0, -math.cos(phi), -math.sin(phi)])
        p[0] = 0.0
    J.append((f"tail_{i:02d}", prev, tuple(np.round(p, 4))))
    prev = len(J) - 1

nj = len(J)
heads = np.array([j[2] for j in J], np.float64)
print(f"[rig] กระดูก {nj} ชิ้น (หาง 10 ข้อถึงปลาย)")

# ---------------------------------------------------------------- 2) mesh
_sc = trimesh.load(SRC, process=False)
_tex = None
if isinstance(_sc, trimesh.Scene):
    for g in _sc.geometry.values():
        try:
            if getattr(g.visual, "material", None) is not None and getattr(g.visual.material, "image", None) is not None:
                _tex = g.visual.material.image
                break
        except Exception:
            pass
    me = trimesh.util.concatenate([g for g in _sc.geometry.values()])
else:
    me = _sc
V = np.asarray(me.vertices, np.float64)
F = np.asarray(me.faces, np.int64)
try:
    UV = np.asarray(me.visual.uv, np.float64)
except Exception:
    UV = np.zeros((len(V), 2))
tex = _tex
if tex is None:
    from PIL import Image as _I
    tex = _I.open('work/v9_texture.png').convert('RGB').resize((2048, 2048), _I.LANCZOS)
    print('[rig] ใช้ atlas จาก work/v9_texture.png โดยตรง')
print(f"[rig] mesh V={len(V)} F={len(F)} UV={'มี' if UV.any() else 'ไม่มี'} tex={'มี' if tex else 'ไม่มี'}")

# ---------------------------------------------------------------- 3) น้ำหนัก (2 กระดูกใกล้สุด)
seg_a, seg_b = [], []
for i, (nm, par, hd) in enumerate(J):
    kids = [k for k, (_, p2, _) in enumerate(J) if p2 == i]
    if kids:
        seg_a.append(np.array(hd))
        seg_b.append(np.array(J[children_head := kids[0]][2]))
    else:
        seg_a.append(np.array(J[par][2]) if par >= 0 else np.array(hd))
        seg_b.append(np.array(hd))
seg_a = np.array(seg_a)
seg_b = np.array(seg_b)
ab = seg_b - seg_a
ab2 = np.maximum((ab * ab).sum(1), 1e-9)

D = np.empty((len(V), nj), np.float32)
for i in range(nj):
    ap = V - seg_a[i]
    t = np.clip((ap * ab[i]).sum(1) / ab2[i], 0, 1)
    proj = seg_a[i] + t[:, None] * ab[i]
    D[:, i] = np.linalg.norm(V - proj, axis=1)

idx2 = np.argsort(D, axis=1)[:, :2]
d2 = np.take_along_axis(D, idx2, 1)
w = 1.0 / (d2 ** 4 + 1e-8)
w /= w.sum(1, keepdims=True)
JOINTS = np.zeros((len(V), 4), np.uint16)
WEIGHTS = np.zeros((len(V), 4), np.float32)
JOINTS[:, 0] = idx2[:, 0]
JOINTS[:, 1] = idx2[:, 1]
WEIGHTS[:, 0] = w[:, 0]
WEIGHTS[:, 1] = w[:, 1]
print("[rig] คำนวณน้ำหนักเสร็จ")

# ---------------------------------------------------------------- 4) เขียน GLB
NORM = np.asarray(me.vertex_normals, np.float64)

bin_parts = []
views = []


def add_view(data, target=None):
    off = sum(len(b) for b in bin_parts)
    pad = (-off) % 4
    if pad:
        bin_parts.append(b"\x00" * pad)
        off += pad
    bin_parts.append(data)
    v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
    if target:
        v["target"] = target
    views.append(v)
    return len(views) - 1


acc = []


def add_acc(view, ctype, count, atype, mn=None, mx=None, norm=False):
    a = {"bufferView": view, "componentType": ctype, "count": int(count), "type": atype}
    if mn is not None:
        a["min"] = mn
        a["max"] = mx
    acc.append(a)
    return len(acc) - 1


v_pos = add_view(np.asarray(V, np.float32).tobytes(), 34962)
a_pos = add_acc(v_pos, 5126, len(V), "VEC3", V.min(0).tolist(), V.max(0).tolist())
v_nrm = add_view(np.asarray(NORM, np.float32).tobytes(), 34962)
a_nrm = add_acc(v_nrm, 5126, len(V), "VEC3")
v_uv = add_view(np.asarray(UV, np.float32).tobytes(), 34962)
a_uv = add_acc(v_uv, 5126, len(V), "VEC2")
v_j = add_view(JOINTS.tobytes(), 34962)
a_j = add_acc(v_j, 5123, len(V), "VEC4")
v_w = add_view(WEIGHTS.astype(np.float32).tobytes(), 34962)
a_w = add_acc(v_w, 5126, len(V), "VEC4")
v_idx = add_view(np.asarray(F, np.uint32).tobytes(), 34963)
a_idx = add_acc(v_idx, 5125, len(F) * 3, "SCALAR")

# glTF MAT4 = column-major: translation อยู่ที่ index 12,13,14 (คอลัมน์สุดท้าย)
IBM = np.zeros((nj, 16), np.float32)
for i, hd in enumerate(heads):
    IBM[i] = np.array([1, 0, 0, 0,
                       0, 1, 0, 0,
                       0, 0, 1, 0,
                       -hd[0], -hd[1], -hd[2], 1], np.float32)
v_ibm = add_view(IBM.tobytes())
a_ibm = add_acc(v_ibm, 5126, nj, "MAT4")

mat = {"name": "NongMongMats", "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.75}}
images = []
textures = []
if tex is not None:
    import io
    bio = io.BytesIO()
    tex.convert("RGB").save(bio, format="PNG")
    tb = bio.getvalue()
    v_tex = add_view(tb)
    images = [{"bufferView": v_tex, "mimeType": "image/png"}]
    textures = [{"source": 0, "sampler": 0}]
    mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}

nodes = []
for i, (nm, par, hd) in enumerate(J):
    t = (heads[i] - (heads[par] if par >= 0 else np.zeros(3))).tolist()
    nodes.append({"name": nm, "translation": t})
for i, (nm, par, hd) in enumerate(J):
    kids = [k for k, (_, p2, _) in enumerate(J) if p2 == i]
    if kids:
        nodes[i]["children"] = kids
mesh_node = len(nodes)
nodes.append({"name": "NongMongMesh", "mesh": 0, "skin": 0})
roots = [i for i, (_, p, _) in enumerate(J) if p < 0]

gltf = {
    "asset": {"version": "2.0", "generator": "nongmong-v10 pipeline (python, no blender)"},
    "scene": 0,
    "scenes": [{"nodes": roots + [mesh_node]}],
    "nodes": nodes,
    "meshes": [{"name": "NongMong", "primitives": [{
        "attributes": {"POSITION": a_pos, "NORMAL": a_nrm, "TEXCOORD_0": a_uv,
                       "JOINTS_0": a_j, "WEIGHTS_0": a_w},
        "indices": a_idx, "material": 0}]}],
    "materials": [mat],
    "skins": [{"name": "NongMongSkin", "joints": list(range(nj)),
               "inverseBindMatrices": a_ibm, "skeleton": 0}],
    "accessors": acc,
    "bufferViews": views,
    "buffers": [{"byteLength": 0}],
}
if images:
    gltf["images"] = images
    gltf["textures"] = textures
    gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]

blob = b"".join(bin_parts)
gltf["buffers"][0]["byteLength"] = len(blob)
js = json.dumps(gltf, separators=(",", ":")).encode()
js += b" " * ((-len(js)) % 4)
blob += b"\x00" * ((-len(blob)) % 4)
glb = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
glb += struct.pack("<II", len(js), 0x4E4F534A) + js
glb += struct.pack("<II", len(blob), 0x004E4942) + blob
open(OUT, "wb").write(glb)
print(f"[rig] บันทึก {OUT} ({os.path.getsize(OUT)/1e6:.1f} MB)  nodes={len(nodes)} joints={nj}")

json.dump({"joints": [{"name": j[0], "parent": j[1], "head": list(j[2])} for j in J]},
          open("work/rig_joints_v10.json", "w"), indent=1)

# ตรวจอ่านกลับ
ck = trimesh.load(OUT, process=False)
n_v = sum(len(g.vertices) for g in ck.geometry.values()) if isinstance(ck, trimesh.Scene) else len(ck.vertices)
js_ck = json.loads(open(OUT, "rb").read()[20:20 + struct.unpack_from("<I", open(OUT, "rb").read(), 12)[0]])
print(f"[rig] ตรวจอ่านกลับ: V={n_v} skins={len(js_ck.get('skins', []))} "
      f"joints={len(js_ck['skins'][0]['joints'])} tex={'มี' if 'images' in js_ck else 'ไม่มี'} ✓")
