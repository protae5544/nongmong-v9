#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deform_mesh.py — ปรับสัดส่วน mesh ตามตัวเลขที่วัดได้ แล้วเขียนเป็นไฟล์เวอร์ชันใหม่
--------------------------------------------------------------------------------
หลักการ
  ไม่แก้ต้นฉบับเด็ดขาด: อ่าน SK_NongMong_V9_fin.glb -> เขียน SK_NongMong_V10_fix.glb
  การแก้ทำใน "พิกัดโลก" (เมตร) แล้วแปลงกลับเป็นพิกัด local ของแต่ละ node
  ตัวคูณถูกกำหนดเป็นช่วงตามระดับความสูง (level 0 = เท้า, 1 = ปลายหนาม)
  โดย interpolate ระหว่างจุดควบคุม -> ผิวไม่ขาดเป็นขั้นบันได

สิ่งที่แก้ (มาจากตารางวัด ไม่ได้เดา)
  1) ความสูง: ย่อทั้งตัวให้สูง 1.710 ม. (จาก 1.7253) และยกขึ้นให้ฝ่าเท้าอยู่ที่ Y = 0
  2) ช่วงข้อเท้า/ชายกระโปรง (level 0.10-0.20): รัดแกน X ราว 12-14%
  3) ช่วงหัว (level 0.60-0.80): ลดแกน X ราว 14-15% (หัวป่องกว่าแบบ)
  4) ช่วงครีบ/หนาม (level 0.87-0.97): ขยายแกน X 1.3-2.0 เท่า ให้เป็นแผงครีบกว้าง
  ไม่แตะ: ช่วงอก/ไหล่ (0.28-0.58) เพราะความกว้างช่วงนั้นมาจาก "ท่าทางแขน" ไม่ใช่ขนาดตัว
  ไม่แตะ: แกน Z (ความลึก) เพราะตัวอย่างที่ใช้เป็นมุมหน้าทั้งหมด ยังไม่มีภาพด้านข้างมายืนยัน

อาร์กิวเมนต์ที่ 4 (ไม่ใส่ก็ได้) = อัตราส่วนกว้าง/สูงที่ต้องการแบบเป๊ะ
  ใส่ 0.85 = ยึดตัวเลขที่พิมพ์ในภาพอ้างอิง (HEIGHT 100 / WIDTH 85)
  ไม่ใส่   = ยึดเงาจริงที่วาดในภาพ (วัดได้ 0.812) — สองค่านี้ต่างกัน ~4.5% และมีอยู่ในภาพเดียวกันจริง ๆ

ใช้
  python3 tools/deform_mesh.py SK_NongMong_V9_fin.glb SK_NongMong_V10_fix.glb
  python3 tools/deform_mesh.py SK_NongMong_V9_fin.glb SK_NongMong_V11_w085.glb 0.85
"""

import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure_glb import read_glb, mat_mul, node_matrix, apply   # ตัวอ่านชุดเดิม

H_TARGET = 1.710            # ความสูงเป้าหมาย (เมตร) ตามกฎโปรเจกต์

# จุดควบคุมตัวคูณแกน X ตามระดับความสูง (level 0 = เท้า, 1 = ปลายหนามสุด)
X_SCALE_CTRL = [
    (0.00, 1.000), (0.05, 1.000),      # ฝ่าเท้า: ไม่แตะ (ต่างจากแบบแค่ 4 ซม.)
    (0.10, 0.860), (0.15, 0.880),      # ข้อเท้า/ชายกระโปรง: กว้างเกิน ~13 ซม.
    (0.20, 0.960), (0.25, 1.000),      # สะโพก/ท้องล่าง: ตรงแบบอยู่แล้ว
    (0.55, 1.000),                     # อก-ไหล่: ปล่อยไว้ (ขึ้นกับท่าทางแขน)
    (0.58, 0.930), (0.60, 0.862),      # เริ่มหัว (level 0.60 ยังป่องกว่าแบบ 5.7 ซม.)
    (0.63, 0.850),
    (0.70, 0.870), (0.78, 0.860),      # หัว: กว้างเกิน ~15 ซม.
    (0.84, 1.000), (0.87, 1.300),      # ต่อจากหัวเข้าสู่ครีบ
    (0.90, 2.050), (0.95, 1.600),      # ครีบ/หนาม: แคบกว่าแบบ ~18 ซม.
    (1.00, 1.000),                     # ปลายยอด: คงความแหลม
]


def lerp_ctrl(ctrl, t):
    if t <= ctrl[0][0]:
        return ctrl[0][1]
    for (t0, v0), (t1, v1) in zip(ctrl, ctrl[1:]):
        if t0 <= t <= t1:
            k = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            k = k * k * (3 - 2 * k)                    # smoothstep: ผิวเนียน ไม่เป็นขั้น
            return v0 + (v1 - v0) * k
    return ctrl[-1][1]


def inv_affine(m):
    """อินเวอร์สของเมทริกซ์ 4x4 แบบ affine (column-major, แถวล่าง = 0,0,0,1)"""
    a, b, c = m[0], m[4], m[8]
    d, e, f = m[1], m[5], m[9]
    g, h, i = m[2], m[6], m[10]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-20:
        raise ValueError("เมทริกซ์เอกฐาน (invert ไม่ได้)")
    id_ = 1.0 / det
    r = [
        (e * i - f * h) * id_, (c * h - b * i) * id_, (b * f - c * e) * id_,
        (f * g - d * i) * id_, (a * i - c * g) * id_, (c * d - a * f) * id_,
        (d * h - e * g) * id_, (b * g - a * h) * id_, (a * e - b * d) * id_,
    ]
    tx, ty, tz = m[12], m[13], m[14]
    out = [r[0], r[3], r[6], 0.0,
           r[1], r[4], r[7], 0.0,
           r[2], r[5], r[8], 0.0,
           0.0, 0.0, 0.0, 1.0]
    out[12] = -(r[0] * tx + r[1] * ty + r[2] * tz)
    out[13] = -(r[3] * tx + r[4] * ty + r[5] * tz)
    out[14] = -(r[6] * tx + r[7] * ty + r[8] * tz)
    return out


def mesh_world_matrices(js):
    """คืน dict: node index -> เมทริกซ์โลก"""
    out = {}
    roots = js["scenes"][js.get("scene", 0)]["nodes"]

    def walk(ni, parent):
        m = mat_mul(parent, node_matrix(js["nodes"][ni]))
        out[ni] = m
        for c in js["nodes"][ni].get("children", []):
            walk(c, m)

    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    for r in roots:
        walk(r, ident)
    return out


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "SK_NongMong_V9_fin.glb"
    dst = sys.argv[2] if len(sys.argv) > 2 else "SK_NongMong_V10_fix.glb"
    aspect = float(sys.argv[3]) if len(sys.argv) > 3 else None   # เช่น 0.85 = ยึดเลขที่พิมพ์ในภาพ
    if os.path.abspath(src) == os.path.abspath(dst):
        print("[ผิดพลาด] ปลายทางห้ามเป็นไฟล์เดียวกับต้นฉบับ")
        sys.exit(2)

    js, bins, _ = read_glb(src)
    bins = bytearray(bins)
    world = mesh_world_matrices(js)

    pos_accessors = []
    for node_i, node in enumerate(js["nodes"]):
        if "mesh" in node:
            for prim in js["meshes"][node["mesh"]]["primitives"]:
                pos_accessors.append((node_i, prim["attributes"]["POSITION"]))

    # อ่านจุดยอดทั้งหมดเป็นพิกัดโลก
    parts = []
    for node_i, acc_i in pos_accessors:
        acc = js["accessors"][acc_i]
        bv = js["bufferViews"][acc["bufferView"]]
        base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride") or 12
        m = world[node_i]
        pts = [apply(m, struct.unpack_from("<3f", bins, base + k * stride)) for k in range(acc["count"])]
        parts.append((node_i, acc_i, base, stride, pts))

    allw = [p for _, _, _, _, pts in parts for p in pts]
    y0 = min(p[1] for p in allw)
    y1 = max(p[1] for p in allw)
    h0 = y1 - y0
    sy = H_TARGET / h0
    w_before = max(p[0] for p in allw) - min(p[0] for p in allw)
    print("ก่อนแก้: สูง %.4f ม. (Y %.4f..%.4f) | กว้าง %.4f | ลึก %.4f" % (
        h0, y0, y1, w_before, max(p[2] for p in allw) - min(p[2] for p in allw)))

    def deform(p):
        x, y, z = p
        t = min(1.0, max(0.0, (y - y0) / h0 if h0 else 0.0))
        return (x * lerp_ctrl(X_SCALE_CTRL, t), (y - y0) * sy, z)

    # รอบที่ 1: ปรับตามช่วงความสูง
    for _, _, _, _, pts in parts:
        for i, p in enumerate(pts):
            pts[i] = deform(p)

    # รอบที่ 2 (ถ้ากำหนด): สเกลแกน X ทั้งตัวให้ได้อัตราส่วนกว้าง/สูงเป๊ะ
    gx = 1.0
    if aspect:
        w_now = max(p[0] for pts in [q[4] for q in parts] for p in pts) - \
                min(p[0] for pts in [q[4] for q in parts] for p in pts)
        gx = (aspect * H_TARGET) / w_now
        for _, _, _, _, pts in parts:
            for i, (x, y, z) in enumerate(pts):
                pts[i] = (x * gx, y, z)
        print("สเกลรวมแกน X x%.4f เพื่อให้กว้าง/สูง = %.3f เป๊ะ" % (gx, aspect))

    # เขียนกลับเป็นพิกัด local
    edited = 0
    for node_i, acc_i, base, stride, pts in parts:
        minv = inv_affine(world[node_i])
        acc = js["accessors"][acc_i]
        for k, p in enumerate(pts):
            lp = apply(minv, p)
            struct.pack_into("<3f", bins, base + k * stride, *lp)
            edited += 1
    print("แก้จุดยอด %d จุด" % edited)

    # เขียน GLB ใหม่ (JSON เดิม + BIN ที่แก้แล้ว) พร้อมแก้ byteLength ของ buffer ให้ถูก
    js["buffers"][0]["byteLength"] = len(bins)
    js["asset"]["generator"] = (js["asset"].get("generator", "") + " | deformed by tools/deform_mesh.py").strip(" |")
    js_text = json.dumps(js, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    js_text += b" " * ((4 - len(js_text) % 4) % 4)
    bin_pad = b"\x00" * ((4 - len(bins) % 4) % 4)
    total = 12 + 8 + len(js_text) + 8 + len(bins) + len(bin_pad)
    with open(dst, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<II", len(js_text), 0x4E4F534A))
        f.write(js_text)
        f.write(struct.pack("<II", len(bins) + len(bin_pad), 0x004E4942))
        f.write(bytes(bins) + bin_pad)
    print("เขียนไฟล์ใหม่:", dst, os.path.getsize(dst), "ไบต์ (ต้นฉบับไม่ถูกแก้)")

    import subprocess
    outjson = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spec",
                           os.path.splitext(os.path.basename(dst))[0] + "_measured.json")
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "measure_glb.py"),
                    dst, outjson], check=True)


if __name__ == "__main__":
    main()
