#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_report.py — สร้างรายงาน "วัดขนาด ตรงแบบ" (turnaround_spec_v2.html)
-----------------------------------------------------------------------
ทำอะไร
  รวมผลวัด 3 แหล่งที่วัดด้วยไม้บรรทัดเดียวกัน แล้วสร้างรายงาน HTML ไฟล์เดียวจบ
    spec/ref_recheck.json      ภาพอ้างอิง 3 ภาพ (วัดใหม่ ตัดลูกศร/ตัวหนังสือออก)
    spec/model_rowscan.json    โมเดล .glb เรนเดอร์ 4 มุม แล้ววัดด้วยวิธีเดียวกัน
    spec/model_measured.json   ขนาดจริงของ mesh (เมตร)
    spec/reference_measured.json  ตัวเลขชุดเดิมที่ผู้ใช้ส่งมา (เก็บไว้เทียบ ไม่ทิ้ง)

  เนื้อหารายงาน
    1) KPI: สูง / กว้างรวม / หัว / ครีบ  — แบบ vs โมเดล vs ต่าง(ซม.)
    2) "ทำไมงานก่อน ๆ ไม่ตรง" : 3 สาเหตุที่ตรวจพบจากข้อมูลจริง
    3) วิธีวัด + ภาพเงาที่ใช้จริง (ตรวจย้อนได้)
    4) แผนภูมิซ้อนทับ (SVG) เงาแบบ vs เงาโมเดล หน่วยเมตร
    5) ตาราง 21 ระดับ: เป้า / ช่วง 3 ภาพ / โมเดล / ต่าง / สถานะ / บริเวณร่างกาย
    6) สรุป 6 ช่วงตัว + รายการแก้เรียงตามความรุนแรง พร้อมตัวเลขที่ต้องขยับ
    7) ภาคผนวก: ตัวเลขชุดเดิม, ปุ่มดาวน์โหลด CSV/TSV/JSON (ทำงานออฟไลน์)

ใช้
  python3 tools/build_report.py
"""

import base64
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "spec")
H_SPEC = 1.71                 # ความสูงเป้าหมาย (เมตร) ตาม AGENTS.md
OK_CM, WARN_CM = 2.0, 5.0     # เกณฑ์ตัดสิน: ±2 ซม. ผ่าน / ±5 ซม. เฝ้าดู / เกิน = ต้องแก้
LEVELS = [round(i * 0.05, 2) for i in range(21)]

# ช่วงร่างกายตามระดับ (อ่านจากภาพอ้างอิงทั้ง 3 ภาพ)
REGION = [
    (0.00, 0.08, "ฝ่าเท้า / นิ้วเท้า"),
    (0.08, 0.16, "ข้อเท้า + ชายกระโปรง"),
    (0.16, 0.28, "สะโพก / ท้องล่าง"),
    (0.28, 0.38, "ท้องกว้างสุด + ข้อศอก"),
    (0.38, 0.50, "อก + ฝ่ามือ (ท่ายกแขนกว้างสุดช่วงนี้)"),
    (0.50, 0.58, "คาง / ไหล่"),
    (0.58, 0.86, "หัว (กว้างสุดราว 0.62-0.70)"),
    (0.86, 1.00, "ครีบหลัง / หนามบนหัว"),
]


def region_of(lv):
    for a, b, name in REGION:
        if a <= lv < b:
            return name
    return REGION[-1][2]


def load(name):
    path = os.path.join(OUT, name)
    if not os.path.exists(path):
        raise SystemExit("[ผิดพลาด] ไม่พบ %s — รัน bash tools/run_all.sh ก่อน" % path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def img_tag(path, cls="", alt=""):
    ext = "jpeg" if path.lower().endswith((".jpg", ".jpeg")) else "png"
    return '<img class="%s" alt="%s" src="data:image/%s;base64,%s">' % (
        cls, alt, ext, b64(path))


def status_of(delta_cm):
    a = abs(delta_cm)
    if a <= OK_CM:
        return "ok", "ตรง"
    if a <= WARN_CM:
        return "warn", "ใกล้"
    return "bad", "ต้องแก้"


# ------------------------------------------------------------------ คำนวณ
def build_data():
    ref_new = load("ref_recheck.json")
    if not ref_new:
        raise SystemExit("[ผิดพลาด] spec/ref_recheck.json ว่าง — วัดภาพอ้างอิงใหม่ก่อน")
    ref_old = load("reference_measured.json")
    model_rs = load("model_rowscan.json")
    model_geo = load("model_measured.json")

    refs = {k: {r["level"]: r for r in v["profile_step_0.05"]} for k, v in ref_new.items()}
    mod = {r["level"]: r for r in model_rs["front"]["profile_step_0.05"]}

    rows = []
    for lv in LEVELS:
        ws = [refs[k][lv]["width"] for k in refs]
        srt = sorted(ws)
        med = srt[len(srt) // 2]
        mn, mx = min(ws), max(ws)
        mw = mod[lv]["width"]
        tgt_m = med * H_SPEC
        mod_m = mw * (model_geo["height_m"])
        d_cm = (mod_m - tgt_m) * 100
        st, st_label = status_of(d_cm) if lv > 0.001 else ("na", "ใช้อ้างอิงไม่ได้")
        rows.append({
            "level": lv, "w1": ws[0], "w2": ws[1], "w3": ws[2],
            "tgt_frac": med, "tgt_m": tgt_m, "min_frac": mn, "max_frac": mx,
            "spread_pct": (mx - mn) / med * 100 if med else 0.0,
            "mod_frac": mw, "mod_m": mod_m, "d_cm": d_cm,
            "d_pct": (mw - med) / med * 100 if med else 0.0,
            "status": st, "status_label": st_label, "region": region_of(lv),
            "mod_left": mod[lv]["left"], "mod_right": mod[lv]["right"],
            "ref_mid": refs[list(refs)[0]][lv]["cx"],
        })
    return ref_new, ref_old, model_rs, model_geo, rows


# ------------------------------------------------------------------ SVG
def body_center(prof, lo=0.60, hi=0.86):
    """เส้นกลางลำตัว = มัธยฐาน cx ในช่วงหัว (หัวสมมาตร ไม่ถูกหางดึง)"""
    xs = sorted(v["cx"] for lv, v in prof.items() if lo <= lv <= hi)
    return xs[len(xs) // 2] if xs else 0.5


def overlay_svg(rows, geo, ref_new):
    """แผนภูมิซ้อน เงาแบบ vs เงาโมเดล
    - แกน Y = ความสูงจากพื้น (ม.) · แกน X = ครึ่งความกว้างจาก "เส้นกลางลำตัว" (ม.)
    - เส้นบางฟ้า = ภาพอ้างอิง 3 ภาพ (แยกเส้น เห็นว่าแต่ละภาพให้ค่าไม่เท่ากัน)
    - เส้นหนาฟ้า = มัธยฐานของแบบ · พื้น/เส้นส้ม = โมเดล V9
    ทุกเส้นจัดแนวด้วยเส้นกลางลำตัว (cx มัธยฐานช่วงหัว) ไม่ใช่กลาง bbox
    เพราะหางที่ม้วนออกข้างดึงกลาง bbox ให้เอียง"""
    W, Hh = 760, 640
    pad_l, pad_r, pad_t, pad_b = 58, 26, 24, 48
    iw, ih = W - pad_l - pad_r, Hh - pad_t - pad_b
    xmax = 0.95                                        # ±0.95 ม. จากกลางลำตัว
    ymax = max(H_SPEC, geo["height_m"]) * 1.01

    def X(m):
        return pad_l + (m + xmax) / (2 * xmax) * iw

    def Y(m):
        return pad_t + (1 - m / ymax) * ih

    def path(pts):
        return " ".join(("M" if i == 0 else "L") + "%.1f,%.1f" % (X(x), Y(y))
                        for i, (x, y) in enumerate(pts))

    refs = {k: {r["level"]: r for r in v["profile_step_0.05"]} for k, v in ref_new.items()}
    ref_centers = {k: body_center(refs[k]) for k in refs}
    mod_centers = body_center({r["level"]: {"cx": (r["mod_left"] + r["mod_right"]) / 2} for r in rows})

    # ตำแหน่งขอบซ้าย/ขวา (เมตร จากเส้นกลาง) ของแต่ละแหล่ง
    ref_side = {k: {"l": [], "r": []} for k in refs}
    for k in refs:
        for lv in LEVELS:
            r = refs[k][lv]
            ref_side[k]["l"].append(((r["left"] - ref_centers[k]) * H_SPEC, lv * H_SPEC))
            ref_side[k]["r"].append(((r["right"] - ref_centers[k]) * H_SPEC, lv * H_SPEC))
    med_l = [(sorted(ref_side[k]["l"][i][0] for k in refs)[1], LEVELS[i] * H_SPEC) for i in range(len(LEVELS))]
    med_r = [(sorted(ref_side[k]["r"][i][0] for k in refs)[1], LEVELS[i] * H_SPEC) for i in range(len(LEVELS))]
    mod_l = [((r["mod_left"] - mod_centers) * geo["height_m"], r["level"] * geo["height_m"]) for r in rows]
    mod_r = [((r["mod_right"] - mod_centers) * geo["height_m"], r["level"] * geo["height_m"]) for r in rows]

    g = ['<svg viewBox="0 0 %d %d" class="chart" role="img" aria-label="เทียบเงาแบบกับเงาโมเดล">' % (W, Hh)]
    g.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#fff"/>' % (pad_l, pad_t, iw, ih))
    for i in range(0, 19):
        hm = i * 0.1
        if hm > ymax:
            break
        y = Y(hm)
        g.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="grid"/>' % (pad_l, y, pad_l + iw, y))
        g.append('<text x="%.1f" y="%.1f" class="ax" text-anchor="end">%.2f</text>' % (pad_l - 8, y + 4, hm))
        g.append('<text x="%.1f" y="%.1f" class="ax2" text-anchor="start">%.2f</text>' % (pad_l + iw + 6, y + 4, hm / H_SPEC))
    g.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="mid"/>' % (X(0), pad_t, X(0), pad_t + ih))
    for m in (-0.8, -0.6, -0.4, -0.2, 0.2, 0.4, 0.6, 0.8):
        g.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="gridv"/>' % (X(m), pad_t, X(m), pad_t + ih))
        g.append('<text x="%.1f" y="%.1f" class="ax" text-anchor="middle">%+.1f</text>' % (X(m), pad_t + ih + 18, m))

    # เงาโมเดล (พื้นส้มอ่อน)
    g.append('<path d="%s" fill="rgba(194,65,12,.10)" stroke="none"/>' % (path(mod_l) + " " + path(mod_r)))
    # ภาพอ้างอิง 3 เส้นบาง
    for k in refs:
        for side in ("l", "r"):
            g.append('<path d="%s" class="refThin"/>' % path(ref_side[k][side]))
    # มัธยฐานของแบบ (เส้นหนา)
    g.append('<path d="%s" class="refLine"/>' % path(med_l))
    g.append('<path d="%s" class="refLine"/>' % path(med_r))
    # ขอบโมเดล
    g.append('<path d="%s" class="modLine"/>' % path(mod_l))
    g.append('<path d="%s" class="modLine"/>' % path(mod_r))

    worst = [r for r in sorted(rows, key=lambda r: -abs(r["d_cm"])) if r["level"] > 0.001][:3]
    for r in worst:
        y = Y(r["level"] * H_SPEC)
        g.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="mark"/>' % (pad_l, y, pad_l + iw, y))
        g.append('<text x="%.1f" y="%.1f" class="markT">Δ %+.0f ซม. · level %.2f</text>' % (pad_l + 8, y - 5, r["d_cm"], r["level"]))
    g.append('<text x="%.1f" y="%.1f" class="cap" text-anchor="end">level (สัดส่วนความสูง)</text>' % (W - pad_r, pad_t + ih + 34))
    g.append('<text x="%.1f" y="%.1f" class="cap" text-anchor="middle">ครึ่งความกว้างจากเส้นกลางลำตัว (เมตร) — ซ้าย / ขวา</text>' % (pad_l + iw / 2, Hh - 8))
    g.append('</svg>')
    return "".join(g)


def level_table(rows):
    h = ['<table class="tbl"><thead><tr>'
         '<th>level</th><th>ความสูง (ม.)</th><th>เป้า (ม.)</th><th>ช่วง 3 ภาพ (ม.)</th>'
         '<th>โมเดล (ม.)</th><th>ต่าง</th><th>ต่าง %</th><th>สถานะ</th><th>บริเวณ</th>'
         '</tr></thead><tbody>']
    for r in rows:
        na = r["status"] == "na"
        cls_d = "" if na else ("neg" if r["d_cm"] < 0 else "pos")
        h.append(
            '<tr class="st-{st}" data-lv="{lv:.2f}">'
            '<td class="num">{lv:.2f}</td>'
            '<td class="num">{hm:.3f}</td>'
            '<td class="num strong">{tgt}</td>'
            '<td class="num dim">{warn}{rng}</td>'
            '<td class="num">{mod:.3f}</td>'
            '<td class="num {cd}">{d}</td>'
            '<td class="num {cd}">{dp}</td>'
            '<td><span class="badge {st}">{stl}</span></td>'
            '<td class="dim">{reg}</td></tr>'.format(
                st=r["status"], lv=r["level"], hm=r["level"] * H_SPEC,
                tgt="—" if na else "%.3f" % r["tgt_m"],
                warn="⚠ " if r["spread_pct"] > 12 else "",
                rng="%.3f–%.3f" % (r["min_frac"] * H_SPEC, r["max_frac"] * H_SPEC),
                mod=r["mod_m"], cd=cls_d,
                d="—" if na else "%+.1f ซม." % r["d_cm"],
                dp="—" if na else "%+.1f%%" % r["d_pct"],
                stl=r["status_label"], reg=r["region"]))
    h.append("</tbody></table>")
    return "".join(h)


def main():
    ref_new, ref_old, model_rs, geo, rows = build_data()
    worst = sorted(rows, key=lambda r: -abs(r["d_cm"]))

    # KPI
    aspects = [ref_new[k]["aspect_w_h"] for k in ref_new]
    asp_med = sorted(aspects)[1]
    width_spec = asp_med * H_SPEC
    width_model = geo["width_m"]
    kpi = [
        ("ความสูงรวม", "%.3f ม." % H_SPEC, "%.3f ม." % geo["height_m"],
         (geo["height_m"] - H_SPEC) * 100, "ระดับความสูง 1.71 ม. ตามกฎโปรเจกต์"),
        ("ความกว้างรวม (bbox)", "%.3f ม." % width_spec, "%.3f ม." % width_model,
         (width_model - width_spec) * 100, "อัตราส่วนกว้าง/สูง แบบ %.4f vs โมเดล %.4f" % (asp_med, geo["aspect_w_h"])),
        ("ความกว้างหัว (level 0.65)", "%.3f ม." % (rows[13]["tgt_m"]), "%.3f ม." % rows[13]["mod_m"],
         rows[13]["d_cm"], "ช่วงหัวคือช่วงที่คลาดเคลื่อนหนักและไม่ขึ้นกับท่าทาง"),
        ("ครีบ/หนาม (level 0.90)", "%.3f ม." % rows[18]["tgt_m"], "%.3f ม." % rows[18]["mod_m"],
         rows[18]["d_cm"], "แบบเป็นแผงหนามกว้าง โมเดลเป็นหนามเข็มเดียว"),
    ]
    kpi_html = []
    for name, spec, modv, d, note in kpi:
        st, label = status_of(d)
        kpi_html.append(
            '<div class="kpi %s"><div class="kpi-h">%s</div>'
            '<div class="kpi-row"><span class="kpi-k">แบบ</span><span class="kpi-v">%s</span></div>'
            '<div class="kpi-row"><span class="kpi-k">โมเดล</span><span class="kpi-v">%s</span></div>'
            '<div class="kpi-d">%+.1f ซม. <span class="badge %s">%s</span></div>'
            '<div class="kpi-n">%s</div></div>' % (st, name, spec, modv, d, st, label, note))

    # รายการแก้ (เรียงตามขนาดความคลาดเคลื่อน พร้อมคำแนะนำ)
    ADVICE = {
        0.90: "ทำแผงหนามให้กว้างเป็นครีบหลัง (หลายหนามเรียงตามแนวสัน) ไม่ใช่หนามเข็มเดียวกลางหัว",
        0.95: "หนามยอดบนต้องกว้างขึ้นราว 5 ซม. และมีมากกว่า 1 ยอด",
        0.65: "ลดความกว้างหัว (สเกลแกน X ของหัวลง ~15%) — หัวโมเดลป่องกว่าหัวในแบบชัดเจน",
        0.60: "หัวช่วงคาง/แก้มกว้างเกิน ~14 ซม. ลดแกน X ของหัวลง ~14%",
        0.10: "ชายกระโปรง/ข้อเท้ากว้างเกิน ~13 ซม. — รัดชายกระโปรงเข้าหาตัว",
        0.15: "ช่วงเข่า/ชายกระโปรงกว้างเกิน ~12 ซม.",
        0.30: "ช่วงท้อง+ข้อศอกกว้างเกิน ~32 ซม. มาจากแขน/ตะกร้าที่ยื่นออกด้านข้าง — ท่าทางต่างจากแบบ ไม่ใช่ขนาดตัว",
        0.35: "ช่วงท้องบน+แขนกว้างเกิน ~30 ซม. (เหตุผลเดียวกับ 0.30)",
        0.50: "ช่วงคาง/ไหล่แคบกว่าแบบ ~36 ซม. เพราะแบบยกแขนขึ้น แขนจึงกว้างระดับคาง — ตรวจด้วยท่าเดียวกันก่อนแก้",
        0.55: "ช่วงไหล่แคบกว่าแบบ ~10 ซม. (ผลจากท่าทางแขน)",
        0.45: "ช่วงอกแคบกว่าแบบ ~12 ซม. (ผลจากท่าทางแขน)",
        0.70: "หัวกว้างเกิน ~11 ซม.",
        0.75: "หัวกว้างเกิน ~12 ซม.",
        0.80: "หัวช่วงบนกว้างเกิน ~9 ซม.",
        0.05: "ฝ่าเท้า/นิ้วเท้าใกล้เคียงแบบแล้ว",
        0.20: "สะโพกใกล้แบบแล้ว",
        0.25: "ท้องกว้างสุดตรงแบบแล้ว (ต่าง < 1 ซม.)",
        0.40: "ช่วงอกตรงแบบแล้ว",
        0.85: "ช่วงเริ่มครีบยังพอได้ แต่ต้องต่อด้วยแผงหนามที่กว้างขึ้น",
        0.00: "แถวล่างสุดของแต่ละภาพเป็นคนละข้างของฝ่าเท้า ใช้เป็นค่าอ้างอิงไม่ได้",
    }
    fixes = []
    for i, r in enumerate([x for x in worst if abs(x["d_cm"]) > WARN_CM and x["level"] > 0.001][:8], 1):
        st, label = status_of(r["d_cm"])
        fixes.append(
            '<li class="fix %s"><div class="fix-n">%d</div><div class="fix-b">'
            '<div class="fix-h">level %.2f · %s <span class="badge %s">%s</span></div>'
            '<div class="fix-d">เป้า <b>%.3f ม.</b> · โมเดล <b>%.3f ม.</b> · ต่าง <b>%+.1f ซม.</b> (%+.1f%%)</div>'
            '<div class="fix-a">%s</div></div></li>' % (
                st, i, r["level"], r["region"], st, label,
                r["tgt_m"], r["mod_m"], r["d_cm"], r["d_pct"],
                ADVICE.get(r["level"], "ปรับขนาดช่วงนี้ให้เข้าเป้าตามตัวเลขด้านบน")))

    # CSV / TSV สำหรับดาวน์โหลด
    csv_lines = ["level,height_m,target_m,ref_min_m,ref_max_m,model_m,delta_cm,delta_pct,status,region"]
    for r in rows:
        csv_lines.append("%.2f,%.3f,%.3f,%.3f,%.3f,%.3f,%+.1f,%+.1f,%s,%s" % (
            r["level"], r["level"] * H_SPEC, r["tgt_m"], r["min_frac"] * H_SPEC,
            r["max_frac"] * H_SPEC, r["mod_m"], r["d_cm"], r["d_pct"], r["status"], r["region"]))
    csv_text = "\n".join(csv_lines)

    # ภาพ
    masks = "".join(
        '<figure class="mask"><figcaption>%s<br><span class="dim">aspect %.4f · h %d px</span></figcaption>%s</figure>'
        % (k, v["aspect_w_h"], v["h_px"],
           img_tag(os.path.join(OUT, "ref_%d_mask.png" % (i + 1))))
        for i, (k, v) in enumerate(ref_new.items()))

    refs_original = "".join(
        '<figure class="refcard"><figcaption><b>%s</b><br><span class="dim">%s · aspect เดิม %.4f · วัดใหม่ %.4f</span></figcaption>%s</figure>'
        % (k, v["file"], v["aspect_w_h"], list(ref_new.values())[i]["aspect_w_h"],
           img_tag(os.path.join(ROOT, "assets", "reference", "ref_%d.jpeg" % (i + 1))))
        for i, (k, v) in enumerate(ref_old.items()))

    old_rows = []
    for k, v in ref_old.items():
        old_rows.append('<tr><td>%s</td><td class="num">%d</td><td class="num">%.4f</td>'
                        '<td class="num">%.4f</td><td>%s</td></tr>'
                        % (k, v["h_px"], v["aspect_w_h"], v["fill_of_bbox"], v["file"]))

    values = dict(
        kpi="".join(kpi_html),
        fixlist="".join(fixes),
        chart=overlay_svg(rows, geo, ref_new),
        table=level_table(rows),
        masks=masks,
        refs_original=refs_original,
        oldrows="".join(old_rows),
        model4=b64(os.path.join(OUT, "model_solid_4views.png")),
        modelfront=b64(os.path.join(OUT, "silhouette_front.png")),
        csv=csv_text.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${"),
        json_old=json.dumps(ref_old, ensure_ascii=False, indent=1).replace("<", "&lt;"),
        h_spec="%.2f" % H_SPEC, h_model="%.4f" % geo["height_m"],
        w_model="%.4f" % geo["width_m"], d_model="%.4f" % geo["depth_m"],
        asp_model="%.4f" % geo["aspect_w_h"], asp_spec="%.4f" % asp_med,
        verts="{:,.0f}".format(geo["vertices"]), tris="{:,.0f}".format(geo["triangles"]),
        nrows=len(rows),
        nbad=sum(1 for r in rows if r["status"] == "bad" and r["level"] > 0.001),
        nwarn=sum(1 for r in rows if r["status"] == "warn"),
        nok=sum(1 for r in rows if r["status"] == "ok"),
        ok="%.1f" % OK_CM, warn="%.1f" % WARN_CM, css=CSS,
    )
    # แทนที่แบบ {{key}} (ไม่ใช้ str.format เพราะ CSS มีปีกกาเยอะ)
    html = TEMPLATE
    for k, v in values.items():
        html = html.replace("{{%s}}" % k, str(v))
    left = __import__("re").findall(r"\{\{[a-z0-9_]+\}\}", html)
    if left:
        raise SystemExit("placeholder ค้าง: %s" % set(left))
    dst = os.path.join(ROOT, "turnaround_spec_v2.html")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(OUT, "turnaround_spec.csv"), "w", encoding="utf-8") as f:
        f.write(csv_text + "\n")
    print("wrote", dst, os.path.getsize(dst), "bytes")
    print("rows", len(rows), "bad", sum(1 for r in rows if r["status"] == "bad"),
          "warn", sum(1 for r in rows if r["status"] == "warn"),
          "ok", sum(1 for r in rows if r["status"] == "ok"))
    for r in worst[:8]:
        print("  level %.2f %-42s %+6.1f cm (%+5.1f%%)" % (r["level"], r["region"], r["d_cm"], r["d_pct"]))


TEMPLATE = open(os.path.join(ROOT, "tools", "report_template.html"), encoding="utf-8").read()
CSS = open(os.path.join(ROOT, "tools", "report.css"), encoding="utf-8").read()

if __name__ == "__main__":
    main()
