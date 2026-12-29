#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
measure_glb.py — วัดขนาดจริงของโมเดล .glb (อ่านอย่างเดียว ไม่แตะไฟล์ต้นฉบับ)
--------------------------------------------------------------------
ทำอะไร
  อ่าน GLB -> ประกอบ transform ของ node ทุกชั้น (รวม scale 0.001) ->
  แปลงจุดยอดทั้งหมดเป็นพิกัดโลกหน่วยเมตร -> วัด
    1) ความสูงรวม / ความกว้างรวม / ความลึก รวม (bbox โลก)
    2) profile ความกว้าง (X) และความลึก (Z) ทุกช่วง level 0.05
       level 0 = เท้า (Y ต่ำสุด), level 1 = ยอดสูงสุด
       ค่าที่รายงานเป็น "สัดส่วนต่อความสูง" เพื่อเทียบกับภาพ turnaround ได้ตรง ๆ
    3) ความสมมาตรซ้าย/ขวา (X=0 เป็นแกน)
    4) นับจุดยอด/สามเหลี่ยม เพื่อตรวจว่าข้อมูลครบ

กฎที่ทำตาม (AGENTS.md)
  - ไม่ติดตั้งไลบรารีเพิ่ม: ใช้ struct + json + zlib ของ Python มาตรฐานเท่านั้น
  - หน่วยเมตร, Y ขึ้น, หน้า +Z, หลัง -Z, เท้าที่ Y≈0, สูง 1.71 ม., สมมาตร X=0
  - อ่านไฟล์ต้นฉบับอย่างเดียว ไม่เขียนทับ

วิธีใช้
  python3 tools/measure_glb.py SK_NongMong_V9_fin.glb spec/model_measured.json
"""

import json
import struct
import sys
from array import array

COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2),
        5125: ("I", 4), 5126: ("f", 4)}          # ชนิดข้อมูลใน accessor -> (struct code, ขนาดไบต์)
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    """แยก GLB เป็น (json, bin_chunk, ขนาดไฟล์)
    ถ้าอ่านไม่ได้จะโยน ValueError พร้อมข้อความภาษาไทยที่บอกว่าผิดตรงไหน (ไม่ปล่อย traceback งง ๆ)"""
    try:
        raw = open(path, "rb").read()
    except FileNotFoundError:
        raise ValueError("ไม่พบไฟล์: %s" % path)
    if len(raw) < 20:
        raise ValueError("ไฟล์สั้นเกินกว่าจะเป็น glb (%d ไบต์)" % len(raw))
    magic, ver, total = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF":
        raise ValueError("ไม่ใช่ไฟล์ glb: magic=%r" % magic)
    off, js, bins = 12, None, b""
    while off < len(raw):
        clen, ctype = struct.unpack_from("<II", raw, off)
        body = raw[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A:      # 'JSON'
            try:
                js = json.loads(body.decode("utf-8"))
            except Exception as e:
                raise ValueError("ส่วน JSON ของ glb เสีย/ถูกตัด: %s" % e)
        elif ctype == 0x004E4942:    # 'BIN'
            bins = body
        off += 8 + clen                                # GLB chunk ถูก pad มาแล้วใน clen
    if js is None:
        raise ValueError("ไม่พบ chunk JSON ในไฟล์ glb")
    return js, bins, len(raw)


def accessor_data(js, bins, idx):
    """อ่าน accessor -> list ของ tuple float"""
    acc = js["accessors"][idx]
    n = NCOMP[acc["type"]]
    code, size = COMP[acc["componentType"]]
    count = acc["count"]
    if "bufferView" not in acc:                      # accessor ที่ไม่มีข้อมูล (sparse-only)
        return [tuple([0.0] * n) for _ in range(count)]
    bv = js["bufferViews"][acc["bufferView"]]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or (n * size)
    out = []
    for i in range(count):
        o = base + i * stride
        out.append(struct.unpack_from("<" + code * n, bins, o))
    return out


def mat_mul(a, b):
    """คูณเมทริกซ์ 4x4 แบบ column-major (แบบที่ glTF ใช้)"""
    r = [0.0] * 16
    for c in range(4):
        for row in range(4):
            r[c * 4 + row] = sum(a[k * 4 + row] * b[c * 4 + k] for k in range(4))
    return r


def node_matrix(node):
    """เมทริกซ์ของ node: ใช้ matrix ถ้ามี ไม่งั้นประกอบจาก T*R*S"""
    if "matrix" in node:
        return [float(v) for v in node["matrix"]]
    t = node.get("translation", [0, 0, 0])
    q = node.get("rotation", [0, 0, 0, 1])            # x,y,z,w
    s = node.get("scale", [1, 1, 1])
    x, y, z, w = q
    rot = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 0,
           2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 0,
           2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y), 0,
           0, 0, 0, 1]
    for c in range(3):
        for r in range(3):
            rot[c * 4 + r] *= s[c]
    rot[12], rot[13], rot[14] = t
    return rot


def apply(m, p):
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12],
            m[1] * x + m[5] * y + m[9] * z + m[13],
            m[2] * x + m[6] * y + m[10] * z + m[14])


def collect_vertices(js, bins):
    """เดินต้นไม้ node และคืนจุดยอดโลก (เมตร) พร้อมชื่อ mesh"""
    verts, per_mesh = [], []
    tris = [0]                                   # ใช้ list เพื่อแก้ค่าใน nested function
    roots = js["scenes"][js.get("scene", 0)]["nodes"]

    def walk(ni, parent):
        node = js["nodes"][ni]
        m = mat_mul(parent, node_matrix(node))
        if "mesh" in node:
            mesh = js["meshes"][node["mesh"]]
            v0 = len(verts)
            for prim in mesh["primitives"]:
                pos = accessor_data(js, bins, prim["attributes"]["POSITION"])
                verts.extend(apply(m, p) for p in pos)
                if "indices" in prim:
                    tris[0] += js["accessors"][prim["indices"]]["count"] // 3
                else:
                    tris[0] += len(pos) // 3
            per_mesh.append({"node": node.get("name", ""),
                             "mesh": mesh.get("name", ""),
                             "vertices": len(verts) - v0})
        for c in node.get("children", []):
            walk(c, m)

    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    for r in roots:
        walk(r, ident)
    return verts, tris[0], per_mesh


def profile(verts, y0, y1, step=0.05):
    """profile ความกว้าง/ลึกต่อช่วง level; คืน dict ต่อ level"""
    h = y1 - y0
    nb = int(round(1 / step))
    buckets = [[[], []] for _ in range(nb)]      # (X[], Z[])
    for x, y, z in verts:
        lv = (y - y0) / h if h else 0.0
        i = min(nb - 1, max(0, int(lv / step)))
        buckets[i][0].append(x)
        buckets[i][1].append(z)
    rows = []
    for i in range(nb):
        xs, zs = buckets[i]
        lv = round((i + 0.5) * step, 3)
        if not xs:
            rows.append({"level": round(i * step, 3), "empty": True})
            continue
        xmin, xmax = min(xs), max(xs)
        zmin, zmax = min(zs), max(zs)
        rows.append({
            "level": round(i * step, 3),
            "width_frac": round((xmax - xmin) / h, 4),          # กว้าง / สูง
            "width_m": round(xmax - xmin, 4),
            "left_frac": round((xmin) / h, 4),                  # ตำแหน่งขอบซ้าย (X ลบ) เทียบสูง
            "right_frac": round((xmax) / h, 4),
            "depth_frac": round((zmax - zmin) / h, 4),
            "depth_m": round(zmax - zmin, 4),
            "z_front": round(zmax, 4), "z_back": round(zmin, 4),
            "n": len(xs),
        })
    return rows


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "SK_NongMong_V9_fin.glb"
    dst = sys.argv[2] if len(sys.argv) > 2 else "spec/model_measured.json"
    try:
        js, bins, nbytes = read_glb(src)
    except ValueError as e:
        print("[ผิดพลาด] %s" % e)
        sys.exit(2)
    verts, tris, per_mesh = collect_vertices(js, bins)
    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    y0, y1 = min(ys), max(ys)
    res = {
        "source": src, "file_bytes": nbytes,
        "vertices": len(verts), "triangles": tris, "meshes": per_mesh,
        "bbox_world_m": {"x": [round(min(xs), 4), round(max(xs), 4)],
                         "y": [round(y0, 4), round(y1, 4)],
                         "z": [round(min(zs), 4), round(max(zs), 4)]},
        "height_m": round(y1 - y0, 4),
        "width_m": round(max(xs) - min(xs), 4),
        "depth_m": round(max(zs) - min(zs), 4),
        "aspect_w_h": round((max(xs) - min(xs)) / (y1 - y0), 4),
        "symmetry": {"x_center": round((max(xs) + min(xs)) / 2, 4),
                     "left_extent_m": round(-min(xs), 4), "right_extent_m": round(max(xs), 4)},
        "profile_step_0.05": profile(verts, y0, y1, 0.05),
    }
    import os
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("height_m", res["height_m"], "width_m", res["width_m"], "depth_m", res["depth_m"],
          "aspect", res["aspect_w_h"], "verts", len(verts), "tris", tris)
    print("bbox", res["bbox_world_m"])
    for r in res["profile_step_0.05"]:
        if r.get("empty"):
            print("level", r["level"], "empty")
        else:
            print("level %.2f width %.4f (%.3f m) depth %.4f" %
                  (r["level"], r["width_frac"], r["width_m"], r["depth_frac"]))


if __name__ == "__main__":
    main()
