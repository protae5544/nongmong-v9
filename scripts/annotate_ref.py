"""annotate_ref.py — ติดป้ายชื่อส่วนต่าง ๆ ลงบนภาพต้นแบบจริง (front/side/top/bottom)
พิกัดกำหนดจาก視線ของภาพต้นแบบ (work/nine/02_front.png = 529x530)
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FRONT = [  # (x, y, ป้าย, _, _) — ตัวเลขเรียงตาม legend
    (300, 52, "สันหลังส่วนหัว CREST", 330, 25),
    (330, 90, "หนาม CREST ต่อเนื่องลงหลัง", 360, 105),
    (238, 92, "กะโหลก CRANIUM", 300, 78),
    (196, 143, "ตา EYE (ขาว+น้ำตาล+ดำ)", 20, 120),
    (292, 143, "เปลือกตา EYELID RIM", 350, 140),
    (186, 117, "สันคิ้ว BROW RIDGE", 120, 92),
    (255, 158, "ปากยื่น MUZZLE", 130, 158),
    (240, 172, "จมูก NOSE", 300, 128),
    (255, 192, "ปาก MOUTH (เปิด+ลิ้น)", 300, 205),
    (146, 190, "แก้มชมพู CHEEK", 60, 205),
    (255, 228, "คาง CHIN", 300, 235),
    (265, 330, "ท้องครีม BELLY CREAM", 330, 320),
    (140, 300, "แขน ARM 22u", 60, 290),
    (110, 400, "มือ+เล็บ HAND", 60, 400),
    (198, 478, "ขา LEG 18u", 120, 450),
    (212, 497, "เท้า+นิ้วเท้า FOOT", 90, 500),
    (432, 330, "หาง TAIL 55u", 430, 300),
    (470, 352, "ปลายหางม้วน TIP", 440, 400),
]

SIDE = [
    (95, 120, "ปากยื่น MUZZLE (ด้าน)", 10, 95),
    (80, 155, "ปาก MOUTH", 10, 165),
    (150, 110, "ตา EYE", 150, 80),
    (200, 60, "สัน CRESt บนหัว", 215, 35),
    (250, 130, "หนามหลัง DORSAL SPIKES", 300, 120),
    (150, 300, "ท้องครีม BELLY", 90, 300),
    (300, 330, "หาง TAIL ม้วน", 330, 350),
    (120, 470, "เท้า FOOT", 90, 480),
]

TOP = [
    (265, 90, "หัว (มองจากบน)", 60, 40),
    (265, 200, "สันหลัง CREst กลางลำตัว", 60, 180),
    (265, 330, "หาง TAIL ยื่นลง", 60, 330),
    (150, 200, "ไหล่ SHOULDER", 60, 240),
    (380, 200, "แขน ARM", 400, 240),
]

BOTTOM = [
    (265, 200, "ท้อง BELLY (มองจากล่าง)", 60, 180),
    (200, 330, "ฝ่าเท้า SOLE", 60, 330),
    (330, 330, "นิ้วเท้า TOES", 360, 330),
    (265, 430, "หาง TAIL", 60, 430),
]


def draw(src, items, out, scale=2):
    im = Image.open(src).convert("RGB")
    W, H = im.size
    im = im.resize((W * scale, H * scale), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15 * scale // 2)
    except Exception:
        f = ImageFont.load_default()
    import math
    for i, (x, y, lab, _lx, _ly) in enumerate(items, 1):
        x, y = x * scale, y * scale
        ang = (i * 137.5) % 360
        r = 46 * scale
        lx = x + r * math.cos(math.radians(ang))
        ly = y + r * math.sin(math.radians(ang))
        lx = min(max(lx, 30), im.size[0] - 30)
        ly = min(max(ly, 20), im.size[1] - 24)
        d.line([(x, y), (lx, ly)], fill=(255, 0, 180), width=2)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(255, 0, 180))
        rr = 13 * scale // 2
        d.ellipse([lx - rr, ly - rr, lx + rr, ly + rr], fill=(255, 255, 255), outline=(255, 0, 180), width=2)
        tw = d.textlength(str(i), font=f)
        d.text((lx - tw / 2, ly - rr * 0.75), str(i), fill=(140, 0, 90), font=f)
    im.save(out)
    print("[annot]", out, im.size)


if __name__ == "__main__":
    draw("work/nine/02_front.png", FRONT, "renders/ref_front_labeled.png")
    draw("work/nine/03_side.png", SIDE, "renders/ref_side_labeled.png")
    draw("work/nine/05_top.png", TOP, "renders/ref_top_labeled.png")
    draw("work/nine/08_bottom.png", BOTTOM, "renders/ref_bottom_labeled.png")
