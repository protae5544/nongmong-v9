#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
measure_reference_images.py — วัดภาพอ้างอิง 3 ภาพด้วย "ไม้บรรทัดอันเดียวกัน"
----------------------------------------------------------------------------
ปัญหาที่ไฟล์นี้แก้
  ชุดตัวเลขเดิม (turnaround_x5f_measured.html) วัดภาพ 3 ภาพด้วยกติกาไม่เหมือนกัน:
    ภาพ 3 มีลูกศรน้ำเงิน/จุดแดง/เส้นกรอบ/ตัวหนังสือ "STEP 7..." อยู่ในภาพ
    จึงวัดได้กว้างกว่าตัวจริง -> พอเอาไปเทียบกับภาพ 1-2 จะไม่ตรงกัน
  ไฟล์นี้กำหนดกติกาเดียวแล้วใช้กับทั้ง 3 ภาพ:
    1) ตัด "คำอธิบายภาพ" ออก (สีสด = ลูกศร/กรอบ/จุด | ดำจัด = ตัวหนังสือ/แกน)
    2) เก็บเงาก้อนใหญ่สุดก้อนเดียว
    3) opening 1 พิกเซล ตัดเส้นบางที่ไปยืด bbox (เส้นกรอบประ/สเกล)
    4) rowscan: level 0 = เท้า, level 1 = ปลายหนาม, ความกว้างเป็นสัดส่วนต่อความสูง
  ผลพลอยได้: ตัวเลขของภาพ 1/2/3 กลับมาใกล้กัน (aspect 0.812 / 0.804 / 0.812)

ผลลัพธ์ (ใน spec/)
  ref_recheck.json     profile 21 ระดับ + ขนาดกล่อง + วิธีที่ใช้ ต่อภาพ
  ref_<n>_mask.png     ภาพเงาที่ใช้วัดจริง (เปิดดูย้อนได้ว่าเอาอะไรมาวัด)

ใช้
  python3 tools/measure_reference_images.py assets/reference/ref_1.jpeg assets/reference/ref_2.jpeg assets/reference/ref_3.jpeg spec/
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_silhouette import (img_to_rgb, build_mask, saturated_mask, dilate,
                           subtract, close_mask, open_mask, largest_parts,
                           rowscan, mask_png)

# กติกาต่อภาพ: (โหมดสร้างเงา, ลบสีคำอธิบาย?, closing, ชื่อเรียก)
RECIPE = [
    ("ink",       False, 0, "ลายเส้นขาวดำ: ink ทุกสีที่เข้มกว่าพื้น"),
    ("warm_gray", True,  3, "ภาพเรนเดอร์ฉากหลังเทา: เก็บโทนอุ่นของตัว + ลบสีลูกศร/กรอบ"),
    ("no_color",  True,  4, "ภาพมีคำอธิบาย: ตัดสีสด/ดำจัด แล้ว closing อุดรูจากลูกศร"),
]


def measure(path, mode, kill_annot, close_r):
    w, h, rgb = img_to_rgb(path)
    m = build_mask(w, h, rgb, mode=mode)
    if kill_annot:
        m = subtract(m, dilate(saturated_mask(w, h, rgb), w, h, 4))
    if close_r:
        m = close_mask(m, w, h, close_r)
    m, _ = largest_parts(m, w, h, min_frac=0.004, keep=1)
    m = open_mask(m, w, h, 1)
    m, _ = largest_parts(m, w, h, min_frac=0.004, keep=1)
    return m, rowscan(m, w, h)


def main():
    imgs = [a for a in sys.argv[1:] if a.lower().endswith((".jpeg", ".jpg", ".png"))]
    outdir = sys.argv[-1] if not sys.argv[-1].lower().endswith((".jpeg", ".jpg", ".png")) else "spec"
    if not imgs:
        print("[ผิดพลาด] ไม่ได้ระบุไฟล์ภาพ เช่น: python3 tools/measure_reference_images.py "
              "assets/reference/ref_1.jpeg ... spec/")
        sys.exit(2)
    os.makedirs(outdir, exist_ok=True)
    res = {}
    for k, path in enumerate(imgs):
        mode, kill_annot, close_r, note = RECIPE[min(k, len(RECIPE) - 1)]
        m, rs = measure(path, mode, kill_annot, close_r)
        rs["file"] = os.path.basename(path)
        rs["recipe"] = {"mode": mode, "kill_annotations": kill_annot,
                        "closing": close_r, "note": note}
        res["ภาพ %d" % (k + 1)] = rs
        mask_png(os.path.join(outdir, "ref_%d_mask.png" % (k + 1)), m, rs["w"], rs["h"], scale=3)
        print("ภาพ %d %-12s h_px %4d w_px %4d aspect %.4f fill %.3f"
              % (k + 1, rs["file"], rs["h_px"], rs["w_px"], rs["aspect_w_h"], rs["fill_of_bbox"]))
    with open(os.path.join(outdir, "ref_recheck.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("saved", os.path.join(outdir, "ref_recheck.json"))


if __name__ == "__main__":
    main()
