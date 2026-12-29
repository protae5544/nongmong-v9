#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
overlay_proof.py — ทาบเงาโมเดลทับภาพอ้างอิงจริง (ภาพพิสูจน์ ไม่ใช่คำอธิบาย)
---------------------------------------------------------------------------
ทำอะไร
  เรนเดอร์เงาหน้าของโมเดล -> ย่อ/ขยายให้ความสูงเท่ากับเงาในภาพอ้างอิง
  -> เลื่อนให้เส้นกลางลำตัว (cx ช่วงหัว) ตรงกัน -> วาดเส้นขอบเงาโมเดลทับเป็นสีแดง
  ผลคือเห็นกับตาว่า "ตรงไหนทับกันพอดี ตรงไหนเกิน/ขาด" ไม่ต้องเชื่อตัวเลขในตาราง

ทำไมต้องทาบแบบนี้
  ภาพอ้างอิงเป็นภาพวาด/เรนเดอร์คนละขนาดกับโมเดล (1600px vs 512px)
  การเทียบที่ถูกคือ normalize ด้วยความสูงของเงาและจัดแนวด้วยเส้นกลางลำตัว
  (ไม่ใช้กลาง bbox เพราะหางที่ม้วนออกข้างทำให้กลาง bbox เอียง)

ใช้
  python3 tools/overlay_proof.py SK_NongMong_V11_w085.glb v11
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_silhouette import (img_to_rgb, build_mask, saturated_mask, dilate, subtract,
                           close_mask, open_mask, largest_parts, rowscan, write_png)
from measure_reference_images import RECIPE, measure
import render_silhouette as rsmod
from measure_glb import read_glb  # noqa: F401  (ให้ path ถูก)
from render_silhouette import load_geometry, render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = os.path.join(ROOT, "spec")
REFS = [os.path.join(ROOT, "assets", "reference", "ref_%d.jpeg" % i) for i in (1, 2, 3)]
RES = 1024          # ความละเอียดเรนเดอร์เงาโมเดล (สูงกว่าปกติเพื่อทาบกับภาพใหญ่)
DOWN = 2            # ย่อภาพผลลัพธ์


def body_center(prof, lo=0.60, hi=0.86):
    xs = sorted(r["cx"] for r in prof if lo <= r["level"] <= hi)
    return xs[len(xs) // 2] if xs else 0.5


def main():
    glb = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "SK_NongMong_V11_w085.glb")
    tag = sys.argv[2] if len(sys.argv) > 2 else "v11"
    verts, faces = load_geometry(glb)
    mask_m, rgb_m, scale, ox, oy = render(verts, faces, "front", res=RES)
    info_m = rowscan(mask_m, RES, RES)
    cm = body_center(info_m["profile_step_0.05"])
    lmx, tmx, rmx, bmx = info_m["bbox_px"]      # bbox ของเงาใน canvas เรนเดอร์ (มีขอบเผื่อ)
    print("โมเดล: h_px %d w_px %d center %.4f" % (info_m["h_px"], info_m["w_px"], cm))

    # ขอบเงาโมเดล (พิกเซลที่มีเพื่อนบ้านว่าง)
    edge = []
    for y in range(RES):
        for x in range(RES):
            i = y * RES + x
            if not mask_m[i]:
                continue
            if (x == 0 or not mask_m[i - 1] or x == RES - 1 or not mask_m[i + 1]
                    or y == 0 or not mask_m[i - RES] or y == RES - 1 or not mask_m[i + RES]):
                edge.append((x, y))
    print("ขอบเงา %d พิกเซล" % len(edge))

    for k, path in enumerate(REFS, 1):
        mode, kill_annot, close_r, note = RECIPE[k - 1]
        m_ref, info_r = measure(path, mode, kill_annot, close_r)
        cr = body_center(info_r["profile_step_0.05"])
        left, top, right, bot = info_r["bbox_px"]
        h_ref = info_r["h_px"]
        w, h, rgb = img_to_rgb(path)

        # ทาปีกเซลขอบโมเดลลงบนภาพอ้างอิง
        for (mx, my) in edge:
            nx = (mx - lmx) / info_m["h_px"]          # อิงขอบซ้ายของเงา ไม่ใช่ขอบ canvas
            ny = (bmx - my) / info_m["h_px"]          # level 0 = เท้า (ขอบล่างของเงา)
            rx = left + (nx - cm + cr) * h_ref
            ry = bot - ny * h_ref
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    px, py = int(rx) + dx, int(ry) + dy
                    if 0 <= px < w and 0 <= py < h:
                        j = (py * w + px) * 3
                        rgb[j], rgb[j + 1], rgb[j + 2] = 220, 30, 30

        # ย่อภาพเพื่อลดขนาดไฟล์ (nearest, เขียนเอง)
        ow, oh = w // DOWN, h // DOWN
        out = bytearray(ow * oh * 3)
        for y in range(oh):
            sy = y * DOWN * w
            for x in range(ow):
                j = (sy + x * DOWN) * 3
                o = (y * ow + x) * 3
                out[o], out[o + 1], out[o + 2] = rgb[j], rgb[j + 1], rgb[j + 2]
        dst = os.path.join(SPEC, "%s_overlay_ref%d.png" % (tag, k))
        write_png(dst, ow, oh, out)
        print("เขียน", dst, "(ภาพ %d: center %.4f, ขอบแดง = เงาโมเดล)" % (k, cr))


if __name__ == "__main__":
    main()
