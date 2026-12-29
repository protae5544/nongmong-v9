#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_silhouette.py — เรนเดอร์เงา (silhouette) + ภาพ solid 4 มุม ของโมเดล .glb
และวัด profile ด้วย "วิธีเดียวกันกับที่วัดภาพอ้างอิง" (row-scan runs)
---------------------------------------------------------------------------------
ทำอะไร
  1) อ่าน GLB (ใช้ตัวอ่านชุดเดียวกับ tools/measure_glb.py) -> จุดยอดโลก (เมตร) + สามเหลี่ยม
  2) ฉายภาพออร์โธกราฟิก 4 มุม: front (X,Y), side (Z,Y), back, top (X,Z)
     - เขียนภาพเงาขาวดำ 512px  ->  spec/silhouette_<view>.png
     - เขียนภาพ solid แบบ flat shade + z-buffer -> ใช้ทำ preview
  3) วัด profile จากภาพเงา front ด้วยวิธี row-scan (runs/left/right/cx/fill)
     เหมือนที่ใช้วัดภาพอ้างอิงทุกประการ -> เทียบเลขกันได้ตรง ๆ
  4) รวม 4 มุมเป็นภาพเดียว spec/model_solid_4views.png (ตามกฎ 재รนเดอร์ตรวจ 4 มุม)

ทำไมต้องทำแบบนี้
  ภาพอ้างอิงทั้ง 3 ภาพเป็นมุมหน้า วัดด้วย row-scan บนเงา
  ถ้าจะบอกว่า "โมเดลตรงแบบหรือไม่" ต้องวัดโมเดลด้วยไม้บรรทัดอันเดียวกัน
  ไม่ใช่เอาจุดยอดมาหา min/max แล้วเอาไปเทียบกับเลข row-scan (จะคลาดเคลื่อน)

กฎ
  - ใช้ Python มาตรฐานเท่านั้น (struct, json, zlib) ไม่ติดตั้งไลบรารีเพิ่ม
  - ไม่แตะไฟล์ต้นฉบับ, RAM ต่ำ (ภาพ 512px + จุดยอด 2 แสนจุด)

ใช้
  python3 tools/render_silhouette.py SK_NongMong_V9_fin.glb spec/
"""

import json
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure_glb import read_glb, accessor_data, mat_mul, node_matrix, apply  # ใช้ตัวอ่านชุดเดิม
from lib_silhouette import write_png, rowscan  # ไม้บรรทัดเดียวกันกับที่วัดภาพอ้างอิง

RES = 512          # ความละเอียดภาพเรนเดอร์ (ตามกฎ: 512)


# ---------------------------------------------------------------- GLB -> โลก
def load_geometry(path):
    """คืน (verts_world, faces) โดย faces เป็น list ของ (i,j,k)"""
    js, bins, _ = read_glb(path)
    verts, faces = [], []
    roots = js["scenes"][js.get("scene", 0)]["nodes"]

    def walk(ni, parent):
        node = js["nodes"][ni]
        m = mat_mul(parent, node_matrix(node))
        if "mesh" in node:
            for prim in js["meshes"][node["mesh"]]["primitives"]:
                base = len(verts)
                pos = accessor_data(js, bins, prim["attributes"]["POSITION"])
                verts.extend(apply(m, p) for p in pos)
                if "indices" in prim:
                    idx = [t[0] for t in accessor_data(js, bins, prim["indices"])]
                    faces.extend((base + idx[i], base + idx[i + 1], base + idx[i + 2])
                                 for i in range(0, len(idx) - 2, 3))
                else:
                    faces.extend((base + i, base + i + 1, base + i + 2)
                                 for i in range(0, len(pos) - 2, 3))
        for c in node.get("children", []):
            walk(c, m)

    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    for r in roots:
        walk(r, ident)
    return verts, faces


# ------------------------------------------------------------------ เรนเดอร์
def project(view, p):
    """เลือกแกนตามมุมมอง (คีย์บอร์ดภาพ: u=แนวนอน, v=แนวตั้ง, d=ความลึกเข้าจอ)"""
    x, y, z = p
    if view == "front":          # มองจาก +Z เข้าไป: เห็นหน้า
        return x, y, z
    if view == "back":
        return -x, y, -z
    if view == "left":           # มองจาก -X
        return z, y, -x
    if view == "right":
        return -z, y, x
    if view == "top":
        return x, z, y
    raise ValueError(view)


def render(verts, faces, view, res=RES):
    """เรนเดอร์เงา + solid หนึ่งมุม; คืน (mask, rgb, scale, ox, oy)"""
    pv = [project(view, v) for v in verts]
    us = [p[0] for p in pv]
    vs = [p[1] for p in pv]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    span = max(u1 - u0, v1 - v0)
    scale = (res - 24) / span                       # เผื่อขอบ 12px รอบภาพ
    ox = (res - (u1 - u0) * scale) / 2 - u0 * scale
    oy = (res - (v1 - v0) * scale) / 2 - v0 * scale

    mask = bytearray(res * res)
    rgb = bytearray(b"\xf7\xf7\xf2" * (res * res))
    zbuf = [-1e9] * (res * res)                     # เก็บ d มากสุด = ใกล้กล้องสุด

    # แสงจากด้านบนซ้ายหน้าฉาก
    light = (-0.45, 0.55, 0.78)

    for (a, b, c) in faces:
        A, B, C = pv[a], pv[b], pv[c]
        ax, ay = A[0] * scale + ox, res - (A[1] * scale + oy)
        bx, by = B[0] * scale + ox, res - (B[1] * scale + oy)
        cx_, cy_ = C[0] * scale + ox, res - (C[1] * scale + oy)
        # normal ในพื้นที่ 3 มิติของมุมมอง
        e1 = (B[0] - A[0], B[1] - A[1], B[2] - A[2])
        e2 = (C[0] - A[0], C[1] - A[1], C[2] - A[2])
        nx = e1[1] * e2[2] - e1[2] * e2[1]
        ny = e1[2] * e2[0] - e1[0] * e2[2]
        nz = e1[0] * e2[1] - e1[1] * e2[0]
        nl = (nx * nx + ny * ny + nz * nz) ** 0.5
        if nl == 0:
            continue
        nx, ny, nz = nx / nl, ny / nl, nz / nl
        if nz < 0:                                   # หันหลังให้กล้อง ไม่ต้องวาด (ประหยัดเวลา)
            continue
        shade = 0.30 + 0.70 * max(0.0, nx * light[0] + ny * light[1] + nz * light[2])
        g = int(60 + 175 * min(1.0, shade))
        colr, colg, colb = g, g, int(g * 0.94)

        ymin = max(0, int(min(ay, by, cy_)))
        ymax = min(res - 1, int(max(ay, by, cy_)) + 1)
        for py in range(ymin, ymax + 1):
            yc = py + 0.5
            xs = []
            for (x1, y1, x2, y2) in ((ax, ay, bx, by), (bx, by, cx_, cy_), (cx_, cy_, ax, ay)):
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    t = (yc - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            if len(xs) < 2:
                continue
            x_start, x_end = min(xs), max(xs)
            pxs = max(0, int(round(x_start - 0.5)))
            pxe = min(res - 1, int(round(x_end - 0.5)))
            row = py * res
            for px in range(pxs, pxe + 1):
                i = row + px
                mask[i] = 1
                # depth interpolate แบบ barycentric อย่างง่าย (ใช้ค่า z เฉลี่ยของสามเหลี่ยม)
                d = (A[2] + B[2] + C[2]) / 3.0
                if d > zbuf[i]:
                    zbuf[i] = d
                    j = i * 3
                    rgb[j] = colr
                    rgb[j + 1] = colg
                    rgb[j + 2] = colb
    return mask, rgb, scale, ox, oy


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "SK_NongMong_V9_fin.glb"
    outdir = sys.argv[2] if len(sys.argv) > 2 else "spec"
    prefix = sys.argv[3] if len(sys.argv) > 3 else ""   # เติมหน้าชื่อไฟล์ เช่น v10_ (กันทับผลเวอร์ชันก่อน)
    os.makedirs(outdir, exist_ok=True)
    verts, faces = load_geometry(src)
    print("verts", len(verts), "faces", len(faces))

    views = ["front", "left", "back", "right"]
    tiles, report = [], {}
    for v in views:
        mask, rgb, scale, ox, oy = render(verts, faces, v)
        write_png(os.path.join(outdir, "%ssilhouette_%s.png" % (prefix, v)), RES, RES, rgb)
        rs = rowscan(mask, RES, RES)
        report[v] = rs
        tiles.append(rgb)
        print(v, "h_px", rs["h_px"], "w_px", rs["w_px"], "aspect", rs["aspect_w_h"])

    # รวม 4 มุมเป็นภาพเดียว
    gap = 8
    W = RES * 4 + gap * 3
    combined = bytearray(b"\x20\x20\x20" * (W * RES))
    for k, t in enumerate(tiles):
        x0 = k * (RES + gap)
        for y in range(RES):
            s = y * RES * 3
            d = (y * W + x0) * 3
            combined[d:d + RES * 3] = t[s:s + RES * 3]
    write_png(os.path.join(outdir, "%smodel_solid_4views.png" % prefix), W, RES, combined)

    with open(os.path.join(outdir, "%smodel_rowscan.json" % prefix), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print("saved", os.path.join(outdir, "%smodel_solid_4views.png" % prefix))


if __name__ == "__main__":
    main()
