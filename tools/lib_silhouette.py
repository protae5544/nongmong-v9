#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lib_silhouette.py — เครื่องมือกลาง: อ่านภาพ/เขียน PNG/วัดเงาแบบ row-scan
------------------------------------------------------------------------
ทำไมต้องมีไฟล์นี้
  ก่อนหน้านี้แต่ละภาพถูกวัดด้วยคนละไม้บรรทัด (ภาพอ้างอิงวัดจากเงาแบบ row-scan
  แต่โมเดล 3D เอาจุดยอดไปหา min/max) ตัวเลขจึงเอามาเทียบกันตรง ๆ ไม่ได้
  ไฟล์นี้รวม "ไม้บรรทัดอันเดียว" ที่ทุกฝ่ายเรียกใช้:
     img_to_rgb()    อ่าน JPEG/PNG -> พิกเซลดิบ (ผ่าน ImageMagick ที่มีอยู่แล้ว)
     build_mask()    แปลงพิกเซล -> เงา (ตัดสีกำกับ/ลูกศร/ตัวหนังสือออกได้)
     largest_parts() เก็บเฉพาะก้อนใหญ่ (ตัดจุดรบกวน/ลายน้ำ)
     rowscan()       วัด profile ต่อ level แบบเดียวกับที่ใช้กับภาพอ้างอิง
     write_png()     เขียน PNG (ไม่ใช้ไลบรารีภายนอก)

ข้อตกลงของ rowscan (ต้องตรงกันทุกฝ่าย)
  level 0.00 = แถวล่างสุดของเงา (เท้า), level 1.00 = แถวบนสุด (ปลายหนาม)
  width/left/right/cx เป็นสัดส่วนต่อ "ความสูงของเงา" (h_px) ไม่ใช่ต่อความกว้างภาพ
  runs = จำนวนช่วงที่ ink ต่อเนื่องในแถวนั้น (ใช้ดูว่าแขนแยกจากตัวหรือไม่)
"""

import array
import json
import os
import struct
import subprocess
import zlib

MAGICK = "convert"


# ------------------------------------------------------------------ ภาพเข้า
def img_size(path):
    out = subprocess.check_output([MAGICK, path, "-format", "%w %h", "info:-"]).decode()
    w, h = out.split()
    return int(w), int(h)


def img_to_rgb(path):
    """อ่านภาพ -> (w, h, bytearray RGB) ; ใช้ ImageMagick ที่ติดตั้งอยู่แล้ว"""
    w, h = img_size(path)
    raw = subprocess.check_output([MAGICK, path, "-depth", "8", "-colorspace", "sRGB",
                                   "-alpha", "off", "rgb:-"])
    return w, h, bytearray(raw)


# ------------------------------------------------------------------ เงา
def build_mask(w, h, rgb, mode="ink"):
    """
    สร้างเงาจากภาพ 3 แบบ
      "ink"       : ทุกพิกเซลที่ไม่ใช่พื้นขาว (ภาพลายเส้นขาวดำ)
      "warm_gray" : เทา ๆ ที่ออกโทนอุ่น (r-b 4..22) — ภาพเรนเดอร์ที่มีฉากหลังเทา
                    ตัวละครถูกเรนเดอร์โทนอุ่นอ่อน ๆ ฉากหลังเป็นเทากลาง (r=g=b)
      "no_color"  : เทาทุกโทน ตัดสีสด (ลูกศร/จุด/กรอบ) และดำจัด (ตัวหนังสือ/แกน)
    """
    n = w * h
    mask = bytearray(n)
    for i in range(n):
        j = i * 3
        r, g, b = rgb[j], rgb[j + 1], rgb[j + 2]
        mx = max(r, g, b)
        mn = min(r, g, b)
        sat = mx - mn
        lum = (r * 299 + g * 587 + b * 114) // 1000
        if mode == "ink":
            if lum < 246 or sat > 40:
                mask[i] = 1
        elif mode == "warm_gray":
            if 4 <= (r - b) <= 22:
                mask[i] = 1
        elif mode == "no_color":
            if sat > 34 or lum < 88 or lum > 250:
                continue
            mask[i] = 1
    return mask


def saturated_mask(w, h, rgb, thr=34):
    """พิกเซลสีสด = สีของ "คำอธิบาย" (ลูกศรน้ำเงิน/เส้นกรอบ/จุดแดง) ไม่ใช่ตัวละคร"""
    n = w * h
    m = bytearray(n)
    for i in range(n):
        j = i * 3
        r, g, b = rgb[j], rgb[j + 1], rgb[j + 2]
        if max(r, g, b) - min(r, g, b) > thr:
            m[i] = 1
    return m


def dilate(mask, w, h, r=4):
    """ขยาย mask ออก r พิกเซล (ใช้ขยาย mask ของคำอธิบายเพื่อกันขอบ anti-alias)"""
    out = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            if not mask[y * w + x]:
                continue
            for dy in range(-r, r + 1):
                yy = y + dy
                if 0 <= yy < h:
                    row = yy * w
                    for dx in range(-r, r + 1):
                        xx = x + dx
                        if 0 <= xx < w:
                            out[row + xx] = 1
    return out


def subtract(mask, kill):
    """mask - kill"""
    return bytearray(1 if (a and not b) else 0 for a, b in zip(mask, kill))


def largest_parts(mask, w, h, min_frac=0.004, keep=1):
    """เก็บ k ก้อนที่ใหญ่สุด (ตัดเศษจุดรอบ ๆ ที่ทำให้ bbox ยืดผิด)"""
    n = w * h
    lab = 0
    sizes = []
    out = array.array("I", bytes(4 * n))   # label ต่อพิกเซล (32-bit กัน label ล้น)
    for start in range(n):
        if not mask[start] or out[start]:
            continue
        lab += 1
        stack = [start]
        out[start] = lab
        cnt = 0
        while stack:
            i = stack.pop()
            cnt += 1
            y, x = divmod(i, w)
            if x > 0 and mask[i - 1] and not out[i - 1]:
                out[i - 1] = lab
                stack.append(i - 1)
            if x < w - 1 and mask[i + 1] and not out[i + 1]:
                out[i + 1] = lab
                stack.append(i + 1)
            if y > 0 and mask[i - w] and not out[i - w]:
                out[i - w] = lab
                stack.append(i - w)
            if y < h - 1 and mask[i + w] and not out[i + w]:
                out[i + w] = lab
                stack.append(i + w)
        sizes.append((cnt, lab))
    if not sizes:
        return bytearray(n), []
    sizes.sort(reverse=True)
    keep_labs = {lab_ for cnt, lab_ in sizes[:keep] if cnt >= min_frac * n}
    if not keep_labs:                            # กันกรณีเล็กเกินไป: เอาก้อนใหญ่สุดไว้ก่อน
        keep_labs = {sizes[0][1]}
    clean = bytearray(n)
    for i in range(n):
        if out[i] in keep_labs:
            clean[i] = 1
    return clean, sizes


def open_mask(mask, w, h, radius=1):
    """Morphological opening (erode -> dilate) เพื่อตัดเส้นบาง 1-2 px
    เช่น เส้นกรอบประ/แกนสเกล/กรอบแดง ที่ไปยืด bbox ให้ผิด"""
    r = radius
    er = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if not mask[i]:
                continue
            ok = True
            for dy in range(-r, r + 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    ok = False
                    break
                for dx in range(-r, r + 1):
                    xx = x + dx
                    if xx < 0 or xx >= w or not mask[yy * w + xx]:
                        ok = False
                        break
                if not ok:
                    break
            if ok:
                er[i] = 1
    di = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            if not er[y * w + x]:
                continue
            for dy in range(-r, r + 1):
                yy = y + dy
                if 0 <= yy < h:
                    for dx in range(-r, r + 1):
                        xx = x + dx
                        if 0 <= xx < w:
                            di[yy * w + xx] = 1
    return di


def close_mask(mask, w, h, r=3):
    """Morphological closing (dilate -> erode) เพื่ออุดรูที่เกิดจาการลบลูกศร/เส้นขีด
    ก่อนวัด profile (ไม่ให้ขอบเงากลายเป็นหวี)"""
    d = dilate(mask, w, h, r)
    out = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if not d[i]:
                continue
            ok = True
            for dy in range(-r, r + 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    ok = False
                    break
                for dx in range(-r, r + 1):
                    xx = x + dx
                    if xx < 0 or xx >= w or not d[yy * w + xx]:
                        ok = False
                        break
                if not ok:
                    break
            if ok:
                out[i] = 1
    return out


# ------------------------------------------------------------------ วัด
def rowscan(mask, w, h, step=0.05, trim_frac=0.005):
    """วัดเงาแบบ row-scan (นิยามเดียวกับที่ใช้กับภาพอ้างอิง)
    trim_frac: ตัดแถวปลายบน/ล่างที่เป็นเศษ 2-3 px (เศษ JPEG/เงา) ออก
    เพื่อให้ level 0.00 = ฝ่าเท้าจริง ไม่ใช่เศษพิกเซลที่ทำให้ความสูงเพี้ยน"""
    cnt = [sum(mask[y * w:(y + 1) * w]) for y in range(h)]
    mx = max(cnt) if cnt else 0
    if mx == 0:
        return None
    thr = max(3.0, trim_frac * mx)
    rows = [y for y in range(h) if cnt[y] > 0]
    top, bot = rows[0], rows[-1]
    while top < bot and cnt[top] < thr:
        top += 1
    while bot > top and cnt[bot] < thr:
        bot -= 1
    cols = [x for x in range(w) if any(mask[y * w + x] for y in range(top, bot + 1))]
    left, right = cols[0], cols[-1]
    hh = bot - top + 1
    ww = right - left + 1
    area = 0
    for y in range(top, bot + 1):
        base = y * w
        for x in range(left, right + 1):
            if mask[base + x]:
                area += 1
    prof = []
    nlev = int(round(1 / step))
    for i in range(nlev + 1):
        lv = round(i * step, 2)
        py = int(round(bot - lv * (hh - 1)))
        runs, prev, start = [], False, left
        for x in range(left, right + 1):
            on = mask[py * w + x] == 1
            if on and not prev:
                start = x
            if (not on) and prev:
                runs.append([round((start - left) / hh, 4), round((x - 1 - left) / hh, 4)])
            prev = on
        if prev:
            runs.append([round((start - left) / hh, 4), round((right - left) / hh, 4)])
        if runs:
            lo, hi = runs[0][0], runs[-1][1]
            ink = sum(r[1] - r[0] for r in runs)
            prof.append({"level": lv, "width": round(hi - lo, 4),
                         "cx": round((lo + hi) / 2, 4), "left": lo, "right": hi,
                         "runs": len(runs),
                         "fill": round(ink / (hi - lo), 4) if hi > lo else 0.0})
        else:
            prof.append({"level": lv, "width": 0.0, "cx": 0.0, "left": 0.0,
                         "right": 0.0, "runs": 0, "fill": 0.0})
    return {"w": w, "h": h, "h_px": hh, "w_px": ww,
            "aspect_w_h": round(ww / hh, 4), "area": area,
            "fill_of_bbox": round(area / (ww * hh), 4),
            "bbox_px": [left, top, right, bot],
            "profile_step_0.05": prof}


# ------------------------------------------------------------------ PNG ออก
def write_png(path, w, h, rgb):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgb[y * w * 3:(y + 1) * w * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
                + chunk(b"IEND", b""))


def mask_png(path, mask, w, h, scale=1):
    """เขียนภาพเงา (ดำบนขาว) ; scale>1 = ย่อแบบ nearest"""
    if scale > 1:
        ow, oh = w // scale, h // scale
        out = bytearray(b"\xff" * (ow * oh * 3))
        for y in range(oh):
            for x in range(ow):
                if mask[(y * scale) * w + x * scale]:
                    j = (y * ow + x) * 3
                    out[j] = out[j + 1] = out[j + 2] = 30
        write_png(path, ow, oh, out)
    else:
        out = bytearray(w * h * 3)
        for i in range(w * h):
            v = 30 if mask[i] else 255
            out[i * 3] = out[i * 3 + 1] = out[i * 3 + 2] = v
        write_png(path, w, h, out)
