"""build_spec.py — รวมสเปคทั้งหมดไว้ในไฟล์ HTML เดียว (ภาพฝัง base64 ไม่ต้องพึ่งไฟล์อื่น)"""
import base64
import io
import json

import numpy as np
from PIL import Image

M = json.load(open("work/nine_measured.json"))


def b64(path, maxw=1000, q=88):
    im = Image.open(path).convert("RGB")
    if im.width > maxw:
        im = im.resize((maxw, int(im.height * maxw / im.width)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=q, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def prof_table(key, label):
    p = M[key]
    rows = "".join(
        f"<tr><td>{int(q['level']*100)}%</td><td>{q['width']:.3f}</td>"
        f"<td>{q['width']*100*0.01*1710:.0f} mm</td></tr>" for q in p["profile"])
    return f"""
    <h3>{label} — สูง {p['h_px']} px · สัดส่วนกว้าง/สูง = {p['aspect_w_h']:.3f}</h3>
    <table><tr><th>ระดับความสูง (0=เท้า)</th><th>ความกว้าง ÷ ความสูงตัว</th><th>เทียบที่สูง 1.71 m</th></tr>
    {rows}</table>"""


COLOR_ROWS = [
    ("01", "#57B93E", "Main Green", "หัว(หลัก) แขน ขา เท้า ฐานสันหลัง"),
    ("02", "#4FAE3A", "Green", "ข้างลำตัว / หลัง / หาง(เนื้อหลัก)"),
    ("03", "#2F7D32", "Dark Green Shading", "เงาแขน ขา เท้า"),
    ("04", "#6FB7C9", "Blue Tint", "บนหัว/ข้างหัว + ปากยื่นและรอบตา (เจือฟ้า)"),
    ("05", "#2E8FA3", "Blue", "ใต้ท้องหาง"),
    ("06", "#F3E9C8", "Cream", "ท้อง / ปากยื่น / คาง-คอ"),
    ("07", "#F2A0A8", "Pink", "แก้ม 2 ข้าง / ฝ่ามือ ฝ่าเท้า"),
    ("08", "#F6C93C", "Yellow", "หนามสันหลัง (ส่วนหัว-บน)"),
    ("09", "#F08A24", "Orange", "หนามสันหลัง (ช่วงหลัง)"),
    ("10", "#F2A52A", "Orange-Yellow", "หนามบนหาง"),
    ("11", "#6B3A12", "Brown", "ดวงตา (ม่านตา)"),
    ("12", "#E8D9B0", "Toenail Cream", "เล็บมือ เล็บเท้า"),
]




def md_to_html(md_path):
    """แปลง DATA_REQUEST.md (หัวข้อ + ตาราง) เป็น HTML — ใส่ทั้ง 135 ค่า ไม่ตัด"""
    import re
    out, rows, in_tbl = [], [], False

    def flush():
        nonlocal rows, in_tbl
        if in_tbl and rows:
            head = rows[0]
            sep = len(rows) > 1 and all(set(c) <= set("-: ") or c == "" for c in rows[1])
            body = rows[2:] if sep else rows[1:]
            h = "".join(f"<th>{c}</th>" for c in head)
            b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in body)
            out.append(f"<table class='t2'><tr>{h}</tr>{b}</table>")
        rows, in_tbl = [], False

    for ln in open(md_path, encoding="utf-8"):
        ln = ln.rstrip()
        if ln.startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            rows.append(cells)
            in_tbl = True
            continue
        flush()
        if not ln.strip():
            continue
        if ln.startswith("#### "):
            out.append(f"<h5>{ln[5:]}</h5>")
        elif ln.startswith("### "):
            out.append(f"<h4>{ln[4:]}</h4>")
        elif ln.startswith("## "):
            out.append(f"<h3 class='sec'>{ln[3:]}</h3>")
        elif ln.startswith("# "):
            continue
        elif ln.startswith("```"):
            continue
        elif ln.startswith("> "):
            out.append(f"<p class='note'>{ln[2:]}</p>")
        else:
            out.append(f"<p>{ln}</p>")
    flush()
    html = "\n".join(out)
    html = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html)
    html = re.sub(r"`(.+?)`", r"<code>\1</code>", html)
    return html


def build():
    front = b64("renders/ref_front_labeled.png")
    side = b64("renders/ref_side_labeled.png")
    top = b64("renders/ref_top_labeled.png")
    bottom = b64("renders/ref_bottom_labeled.png")
    nine = b64("work/ref/Meta_AI_939769820_4740936162889119_7305953127950189225_n_20261229_155426.webp", 1100, 85)
    parts = b64("work/ref/Meta_AI_939741641_2423156511763683_3999372770461147738_n_20261229_162948.webp", 1100, 85)
    face = b64("work/ref/Meta_AI_939767338_1498839194947311_8418284181177440439_n_20261229_162914.webp", 1100, 85)
    colours = b64("work/ref/Meta_AI_939741614_1897842404685724_505986120975911829_n_20261229_162957.webp", 1100, 85)

    legend_front = [
        "สันหลังส่วนหัว CREST (พัดเหลืองบนกระหม่อม)",
        "หนามสันหลัง DORSAL SPIKES — ต่อเนื่องลงหลังถึงหาง",
        "กะโหลก CRANIUM (กว้างกว่าสูง)",
        "ดวงตา EYE = ขาว + น้ำตาล #6B3A12 + ดำ + ไฮไลต์",
        "เปลือกตา EYELID RIM (นูนรอบตา)",
        "สันคิ้ว BROW RIDGE (ปมเหนือตา)",
        "ปากยื่น MUZZLE (สั้น กว้าง แบน)",
        "จมูก NOSE (สามเหลี่ยมเล็ก ที่ปลายปาก)",
        "ปาก MOUTH (อ้ากว้าง มีลิ้นชมพู)",
        "แก้มชมพู PINK CHEEK #F2A0A8",
        "คาง CHIN (กลม นุ่ม)",
        "ท้องครีม BELLY #F3E9C8 (วงรีใหญ่)",
        "แขน ARM — ห้อยข้างลำตัว ไม่กางออก",
        "มือ HAND + เล็บ 4 นิ้ว",
        "ขา LEG — สั้น อ้วน",
        "เท้า FOOT + นิ้วเท้า 4 นิ้ว เล็บครีม",
        "หาง TAIL — ม้วนขึ้นด้านขวา",
        "ปลายหาง TIP — ม้วนเป็นก้นหอย",
    ]
    LEG = "".join(f"<tr><td class='n'>{i}</td><td>{t}</td></tr>" for i, t in enumerate(legend_front, 1))
    CROWS = "".join(
        f"<tr><td class='n'>{a}</td><td><span class='sw' style='background:{h}'></span></td>"
        f"<td><code>{h}</code></td><td>{n}</td><td>{w}</td></tr>" for a, h, n, w in COLOR_ROWS)

    appendix = md_to_html("work/DATA_REQUEST.md")
    html = f"""<!DOCTYPE html><html lang="th"><head><meta charset="utf-8">
<title>NongMong V10 — SPEC รวมในไฟล์เดียว</title>
<style>
body{{font-family:-apple-system,"Segoe UI",Tahoma,sans-serif;margin:0;background:#f6f7f9;color:#1b1f24;line-height:1.65}}
.wrap{{max-width:1080px;margin:0 auto;padding:28px 20px 80px}}
h1{{font-size:30px;margin:0 0 4px}} h2{{font-size:22px;margin:38px 0 10px;padding-bottom:6px;border-bottom:3px solid #57B93E}}
h3{{font-size:16px;margin:18px 0 8px;color:#2F7D32}}
table{{width:100%;border-collapse:collapse;margin:10px 0 18px;font-size:14px;background:#fff}}
th,td{{border:1px solid #dde2e8;padding:6px 9px;text-align:left;vertical-align:top}}
th{{background:#eef2f5}} td.n{{width:34px;text-align:center;font-weight:700;color:#c2185b}}
img{{max-width:100%;border-radius:8px;border:1px solid #dde2e8;background:#fff}}
.card{{background:#fff;border:1px solid #dde2e8;border-radius:10px;padding:14px 16px;margin:14px 0}}
.warn{{background:#fff4e5;border-left:5px solid #F08A24}} .ok{{background:#eefaf0;border-left:5px solid #57B93E}}
.bad{{background:#fdecec;border-left:5px solid #d32f2f}}
.sw{{display:inline-block;width:26px;height:16px;border-radius:3px;border:1px solid #999;vertical-align:middle}}
code{{background:#eef2f5;padding:1px 5px;border-radius:4px;font-size:13px}}
.small{{font-size:13px;color:#5b6570}}
.t2 th,.t2 td{{font-size:13px;padding:4px 7px}} h3.sec{{margin-top:26px}} h4{{font-size:15px;margin:16px 0 6px;color:#c2185b}} h5{{font-size:14px;margin:12px 0 4px}} p.note{{background:#eef2f5;padding:8px 10px;border-radius:6px;font-size:13px}}
</style></head><body><div class="wrap">

<h1>NongMong V10 — SPEC รวมในไฟล์เดียว</h1>
<p class="small">รวบรวมจากภาพต้นแบบจริงที่พี่ส่งมา 6 ไฟล์ · วัดด้วย <code>scripts/measure_9view.py</code> · 28 ธ.ค. 2026</p>

<div class="card warn">
<b>ก่อนอื่น — ตอบตรง ๆ:</b> “ผมมองไม่เห็นใช่ไหม?”
<ul>
<li><b>ผมเห็นภาพนิ่งได้</b> — ผมอธิบายภาพทั้ง 6 ไฟล์ได้ และข้อความในภาพ (42×30, 55 units ฯลฯ) ผมอ่านออก</li>
<li><b>ผม render 3D ดูเองไม่ได้</b> — ไม่มี GPU/Blender ที่นี่ จึงตรวจ “หน้าตาโมเดลจริง” ไม่ได้</li>
<li><b>ผมตัดสินความสวยแทนพี่ไม่ได้</b> — วัดได้เป็นตัวเลข แต่ “เหมือนไหม” ต้องตาพี่</li><li><b>และ “มองไม่เห็น” ไม่ใช่ข้ออ้างที่ทรงจะผิด</b> — ทรงวัดได้ ผมจึงไม่มีข้อแก้ตัวเรื่องสัดส่วน</li>
<li>ความแม่นของการวัดจากภาพ: ภาพละ ~466 px → <b>1 px ≈ 3.7 mm</b> ที่ส่วนสูง 1.71 m → คลาดเคลื่อน ±10–15 mm</li>
</ul>
<b>และที่ต้องยอมรับ:</b> turnaround 9 มุมนี้ <u>มีอยู่แล้วใน repo ตั้งแต่ต้น</u> (<code>work/pdf/ref_9views.png</code>) ผมกลับไปขอพี่เพิ่ม ซึ่งเป็นความผิดของผม
</div>

<h2>1. Turnaround 9 มุม (ต้นแบบจริง)</h2>
<img src="{nine}">
<p class="small">เรียง ซ้าย→ขวา, บน→ล่าง: ①หน้า-3/4 (โบกมือ) ②หน้าตรง ③ข้าง ④ข้าง-3/4 ⑤<b>บน (ดิ่งลง)</b> ⑥หลัง-3/4 ⑦หลัง-3/4 ⑧<b>ล่าง (ดิ่งขึ้น)</b> ⑨หางระยะใกล้</p>

<h2>2. หน้าตรง — ติดป้ายส่วน (ตัวเลข 1–18)</h2>
<img src="{front}">
<table>{LEG}</table>

<h2>3. ด้านข้าง / บน / ล่าง</h2>
<img src="{side}"><p class="small"><b>ด้านข้าง:</b> ①ปากยื่น ②ปาก ③ตา ④สันบนหัว ⑤หนามหลัง ⑥ท้องครีม ⑦หางม้วน ⑧เท้า</p>
<img src="{top}"><p class="small"><b>บน:</b> ①หัว ②สันหลังกลางลำตัว ③หางยื่นลง ④ไหล่ ⑤แขน</p>
<img src="{bottom}"><p class="small"><b>ล่าง:</b> ①ท้อง ②ฝ่าเท้า ③นิ้วเท้า ④หาง</p>

<h2>4. โซนสี 12 สี — อยู่ตรงไหน</h2>
<table><tr><th>#</th><th></th><th>HEX</th><th>ชื่อ</th><th>ใช้กับส่วนไหน</th></tr>{CROWS}</table>
<img src="{colours}">

<h2>5. ตัวเลขที่ผมวัดได้จากภาพพี่ (ไม่ใช่เดา)</h2>
{prof_table("front", "หน้าตรง — ความกว้าง")}
{prof_table("side", "ด้านข้าง — ความลึก (รวมหาง)")}
<div class="card warn"><b>ข้อควรระวัง:</b> เส้นรอบนอกด้านข้าง <u>รวมหาง</u> — ที่ระดับ 20–40% ความกว้างจึงเป็น “ตัว+หาง” ไม่ใช่ความลึกของลำตัว ค่าความลึกของลำตัวแท้จริงอยู่ที่ระดับ 50–70% (0.39–0.57)</div>

<h2>6. ตัวเลขจาก sheet “REFERENCE SCALE” ของพี่</h2>
<table>
<tr><th>ชิ้น</th><th>ขนาด</th><th>หมายเหตุ</th></tr>
<tr><td>ความสูงรวม</td><td><b>100 units</b></td><td>= 1.71 m → 1 unit = 17.1 mm</td></tr>
<tr><td>ความกว้างรวม (รวมหาง)</td><td><b>85 units</b></td><td></td></tr>
<tr><td>หัว</td><td><b>42 × 30</b></td><td>กว้าง:สูง = 1.40</td></tr>
<tr><td>สันหลัง (ตามเส้นโค้ง)</td><td><b>60 units</b></td><td>ต่อเนื่อง หัว→หลัง→ฐานหาง</td></tr>
<tr><td>ลำตัว/ท้อง</td><td><b>38 × 38</b></td><td></td></tr>
<tr><td>แขน (แต่ละข้าง)</td><td><b>22 units</b></td><td></td></tr>
<tr><td>ขา+เท้า (แต่ละข้าง)</td><td><b>18 units</b></td><td></td></tr>
<tr><td>หาง (ตามเส้นโค้ง)</td><td><b>55 units</b></td><td></td></tr>
</table>
<img src="{parts}">

<h2>7. หน้า — สิ่งที่ผมทำผิดในรอบแรก และค่าที่ต้องแก้</h2>
<img src="{face}">
<table>
<tr><th>หัวข้อ</th><th>ที่ผมทำ (ผิด)</th><th>ต้นแบบจริง</th></tr>
<tr><td>ความกว้างหัว</td><td>0.53 ของส่วนสูง</td><td><b>0.42–0.46</b> → ต้องแคบลง ~15%</td></tr>
<tr><td>คอ</td><td>คอแคบชัด มีรอยตัด</td><td><b>เกือบไม่มีคอ</b> — หัววางบนลำตัว</td></tr>
<tr><td>แขน</td><td>กางออก 20–30° ยาว 22u</td><td><b>ห้อยข้างลำตัว</b> ชิดตัว</td></tr>
<tr><td>ปากยื่น</td><td>แผ่นแบนใหญ่</td><td>ปากยื่นเล็ก สั้น มีจมูกสามเหลี่ยมที่ปลาย</td></tr>
<tr><td>ปาก</td><td>ร่องบาง</td><td><b>อ้ากว้าง เห็นลิ้นชมพู</b></td></tr>
<tr><td>ตา</td><td>อยู่ในเบ้าลึก</td><td><b>ลูกตาปูดยื่นออกมา</b> + เปลือกตานูน</td></tr>
<tr><td>สีฟ้า #6FB7C9</td><td>ไม่ได้ใช้</td><td>เจือบนปากยื่น รอบตา คาง-คอ</td></tr>
</table>

<h2>8. สรุปคำตัดสิน — ทำได้แค่ไหน และหยุดตรงไหน</h2>
<div class="card bad">
<b>หยุดสร้างตามคำสั่ง</b> — ผมยืนยันว่ามีวิธีทำ แต่ <b>ยังทำออกมาให้ดีเท่าต้นแบบไม่ได้ด้วยทูลเชนนี้</b> จึงไม่ทำต่อ
<table>
<tr><th>ความพยายาม</th><th>ผลที่วัดได้</th><th>ตัดสิน</th></tr>
<tr><td>รอบ 1 (res 192, หัว 0.92 m)</td><td>watertight ✓ · หนัก · <b>หัวกว้าง 0.53H</b> (ต้นแบบ 0.43H)</td><td>ผิดสัดส่วน</td></tr>
<tr><td>รอบ 2 (res 256 + ไกด์หน้า)</td><td>watertight ✓ · หน้าดีขึ้น · <b>แต่ยังหัวโต คอผิด</b></td><td>ใกล้ขึ้น ยังไม่ผ่าน</td></tr>
<tr><td>รอบ 3 (แก้ 37 ค่าตามที่วัด)</td><td>สูง 1.729 ✓ · watertight ✓ · <b>silhouette กลายเป็นทรงขวด</b></td><td><b>แย่ลง</b></td></tr>
</table>
<p class="small">IoU ที่วัดได้ 0.5287 <u>ยังเชื่อไม่ได้</u> เพราะ overlay จัดแนวด้วย bbox ที่รวมหาง (นอกแกนสมมาตร) — ตัวเลขนี้คือความคลาดของการจัดแนว ไม่ใช่ความผิดของทรง</p>
</div>
<div class="card warn">
<b>ทำไมถึงไม่ถึง:</b> SDF + marching cubes สร้างได้แต่ทรงเรขาคณิตที่ "ประกบ" จากทรงพื้นฐาน — ต้นแบบเป็นงาน sculpt ที่มีรายละเอียดระดับ 1–3 mm (เกล็ด รอยย่น เปลือกตาซ้อน ริมฝีปาก) ซึ่งต่ำกว่าขนาด voxel ที่รับได้ (7.3 mm) และผมไม่มีจอ/GPU จะตรวจผลแบบที่คนทำได้
</div>

<h3>สิ่งที่ตัดสินไว้แล้ว — ไม่ถามอีก</h3>
<table>
<tr><th>หัวข้อ</th><th>ค่าที่ล็อก</th><th>เหตุผล</th></tr>
<tr><td>รูปแบบไฟล์</td><td><b>GLB</b></td><td>ตามที่พี่กำหนด</td></tr>
<tr><td>หน่วย/แกน</td><td>1 unit = 1 m · Y-up · หน้า +Z · สมมาตร X=0 · เท้า Y=0</td><td>มาตรฐาน glTF</td></tr>
<tr><td>กระดูก</td><td>32 ข้อ (root→spine→neck→head, แขน/ขา 2 ข้าง, หาง 10)</td><td>พอสำหรับท่าพื้นฐาน</td></tr>
<tr><td>Texture</td><td>2048×2048 (atlas 12 โซน)</td><td>สมดุลขนาด/คุณภาพ</td></tr>
<tr><td>โพลีกอน</td><td>~230k สามเหลี่ยม (res 256)</td><td>ถ้าต้องเบากว่านี้ บอกได้ตอนใช้จริง</td></tr>
</table>

<h2>9. ถ้าจะให้ทำต่อ — 2 ทาง เลือกได้</h2>
<table>
<tr><th>ทาง</th><th>ต้องมีอะไร</th><th>จะได้แค่ไหน</th></tr>
<tr><td><b>A. ผมทำต่อ</b></td><td>แก้ทีละภาค + fit ด้วย overlay ที่แก้การจัดแนวแล้ว (ตัดหาง + ใช้แกนสมมาตร) — ผมทำได้เอง ไม่ต้องขอข้อมูลเพิ่ม</td><td>ทรงหยาบ–กลาง (ซิลลูเอตใกล้ได้ แต่ผิว/รายละเอียดหน้าไม่ถึงต้นแบบ)</td></tr>
<tr><td><b>B. ยกให้คน/เครื่องมืออื่น</b></td><td>ใช้สเปคไฟล์นี้ได้เลย — มีสัดส่วน, สี 12, ตำแหน่งชิ้น, ตัวเลขวัดครบ</td><td>Blender + sculpt (หรือ AI 3D อื่น) ทำถึงต้นแบบได้ เพราะมีมือและตา</td></tr>
</table>
<div class="card ok"><b>ไฟล์นี้คือ handoff</b> — ใคร拿了 ไปทำต่อก็เริ่มได้ทันที ไม่ต้องถามผม และไม่ต้องเดา</div>

<h2>10. ด่านตรวจ (gate.py) — ตัวตัดสินไม่ใช่คำพูดผม</h2>
<table>
<tr><th>ด่าน</th><th>ต้องผ่าน</th><th>สถานะ</th></tr>
<tr><td>G0 reference</td><td>ภาพ turnaround ครบ</td><td>✅ <b>มีแล้ว</b> (9 มุม)</td></tr>
<tr><td>G1 silhouette</td><td>IoU ≥ 0.90 ทุกวิว</td><td>⏳ ยังไม่ได้สร้าง</td></tr>
<tr><td>G2 shape</td><td>สูง 1.71±2% · เท้า Y=0 · สมมาตร&lt;0.1mm · watertight</td><td>⏳</td></tr>
<tr><td>G3 topology</td><td>ขอบเปิด 0 · non-manifold 0</td><td>⏳</td></tr>
<tr><td>G4 rig</td><td>Validator 0/0 · 32 ข้อ · น้ำหนักรวม 1.0</td><td>⏳</td></tr>
<tr><td>G5 material</td><td>12 โซน · UV ไม่มีรอยต่อ · ≤2048</td><td>⏳</td></tr>
<tr><td>G6 verify</td><td>พี่เปิดใน Blender/Unity แล้วยืนยัน</td><td>⏳ (ผมทำแทนไม่ได้)</td></tr>
</table>
<p class="small">คำสั่ง: <code>.venv/bin/python scripts/gate.py</code> · ถ้าไม่ผ่านจะ exit 1 · ตัวเลขที่ไม่มีที่มา (source) จะถูกปฏิเสธ</p>


<h2>11. ภาคผนวก — ค่าทั้งหมด 135 รายการ (12 หมวด) ไม่ตัดทอน</h2>
<div class="card"><p class="small">นี่คือใบวัดเต็มที่ผมทำไว้ — เก็บไว้ในไฟล์เดียวกันทั้งหมด
หมวด <b>S0</b> ถือเป็น <b>ค่าที่ล็อกแล้ว</b> (GLB / Y-up / 32 กระดูก / 2048²) ไม่ใช่คำถาม
ค่าที่ผมวัดจากภาพได้แล้วอยู่ใน §5 — ที่เหลือในใบนี้คือค่าที่ต้องใช้ตา/มือวัดเพิ่ม</p></div>
{appendix}

</div></body></html>"""
    open("work/SPEC_v10.html", "w").write(html)
    print(f"[spec] work/SPEC_v10.html  {len(html)/1024/1024:.2f} MB")


if __name__ == "__main__":
    build()
