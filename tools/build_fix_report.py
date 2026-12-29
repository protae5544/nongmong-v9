#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_fix_report.py — รายงานผลการแก้โมเดล V9 -> V10 (ก่อน/หลัง)
---------------------------------------------------------------
อ่าน
  spec/ref_recheck.json           เป้าจากภาพอ้างอิง 3 ภาพ (มัธยฐาน)
  spec/model_rowscan.json         เงาโมเดล V9
  spec/v10_model_rowscan.json     เงาโมเดล V10 (หลังแก้)
  spec/model_measured_v10.json    ขนาดจริง V10
เขียน
  turnaround_spec_v10.html        รายงานก่อน/หลัง + สิ่งที่ยังเหลือ
  spec/turnaround_spec_v10.csv    ตารางเดียวกันแบบ CSV

ใช้: python3 tools/build_fix_report.py
"""

import csv
import io
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = os.path.join(ROOT, "spec")
H = 1.71
OK_CM, WARN_CM = 2.0, 5.0
LEVELS = [round(i * 0.05, 2) for i in range(21)]

REGION = [
    (0.00, 0.08, "ฝ่าเท้า"), (0.08, 0.16, "ข้อเท้า + ชายกระโปรง"),
    (0.16, 0.28, "สะโพก/ท้องล่าง"), (0.28, 0.38, "ท้องกว้างสุด + ข้อศอก"),
    (0.38, 0.50, "อก + ฝ่ามือ"), (0.50, 0.58, "คาง / ไหล่"),
    (0.58, 0.86, "หัว"), (0.86, 1.00, "ครีบ / หนามบนหัว"),
]
# ช่วงที่ความกว้างขึ้นกับ "ท่าทางแขน" ไม่ใช่ขนาดตัว -> ไม่ตัดสินด้วยตัวเลข
POSE_ZONE = (0.28, 0.58)


def region_of(lv):
    for a, b, n in REGION:
        if a <= lv < b:
            return n
    return REGION[-1][2]


def status(d_cm, lv):
    if lv < 0.001:
        return "na", "ใช้อ้างอิงไม่ได้"
    if POSE_ZONE[0] <= lv <= POSE_ZONE[1]:
        return "pose", "ขึ้นกับท่า"
    a = abs(d_cm)
    if a <= OK_CM:
        return "ok", "ตรง"
    if a <= WARN_CM:
        return "warn", "ใกล้"
    return "bad", "ต้องแก้"


def load(name):
    p = os.path.join(SPEC, name)
    if not os.path.exists(p):
        raise SystemExit("[ผิดพลาด] ไม่พบ %s — รัน bash tools/run_fix.sh ก่อน" % p)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def chart(rows):
    """กราฟครึ่งซีก (mirror ซ้าย-ขวา) : แกน Y = ความสูง (ม.) · แกน X = ความกว้างรวม (ม.)
    วาดครึ่งเดียวแล้ว mirror เพื่อให้อ่านเป็นรูปตัวได้ (ไม่ใช่เงาจริงที่เบี้ยวเพราะหาง/แขน)"""
    W, Hh = 760, 620
    pad_l, pad_r, pad_t, pad_b = 40, 40, 24, 44
    iw, ih = W - pad_l - pad_r, Hh - pad_t - pad_b
    half = 0.85                      # ครึ่งความกว้างสูงสุดที่แสดง (ม.)
    ymax = 1.76

    def X(m):
        return pad_l + (m + half) / (2 * half) * iw

    def Y(m):
        return pad_t + (1 - m / ymax) * ih

    def series(key):
        pts = [(r[key] / 2, r["level"] * H) for r in rows]
        right = " ".join(("M" if i == 0 else "L") + "%.1f,%.1f" % (X(a), Y(b)) for i, (a, b) in enumerate(pts))
        left = " ".join(("M" if i == 0 else "L") + "%.1f,%.1f" % (X(-a), Y(b)) for i, (a, b) in enumerate(pts))
        return right + " " + left

    g = ['<svg viewBox="0 0 %d %d" class="chart">' % (W, Hh)]
    g.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#fff"/>' % (pad_l, pad_t, iw, ih))
    g.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#f0eef2" opacity="0.75"/>'
             % (pad_l, Y(POSE_ZONE[1] * H), iw, Y(POSE_ZONE[0] * H) - Y(POSE_ZONE[1] * H)))
    g.append('<text x="%.1f" y="%.1f" class="cap" text-anchor="middle">ช่วงที่ขึ้นกับท่าทางแขน — ไม่ใช้ตัดสินขนาด</text>'
             % (pad_l + iw / 2, (Y(POSE_ZONE[0] * H) + Y(POSE_ZONE[1] * H)) / 2))
    for i in range(0, 18):
        hm = i * 0.1
        if hm > ymax:
            break
        y = Y(hm)
        g.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="grid"/>' % (pad_l, y, pad_l + iw, y))
        g.append('<text x="%.1f" y="%.1f" class="ax" text-anchor="end">%.2f</text>' % (pad_l - 6, y + 4, hm))
    for m in (-0.8, -0.6, -0.4, -0.2, 0.2, 0.4, 0.6, 0.8):
        g.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="gridv"/>' % (X(m), pad_t, X(m), pad_t + ih))
        g.append('<text x="%.1f" y="%.1f" class="ax" text-anchor="middle">%+.1f</text>' % (X(m), pad_t + ih + 18, m))
    g.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" class="mid"/>' % (X(0), pad_t, X(0), pad_t + ih))
    g.append('<path d="%s" class="refLine"/>' % series("tgt_m"))
    g.append('<path d="%s" class="v9Line"/>' % series("v9_m"))
    g.append('<path d="%s" class="v10Line"/>' % series("v10_m"))
    g.append('<text x="%.1f" y="%.1f" class="cap" text-anchor="middle">ความกว้างรวม (เมตร) ซ้าย/ขวาของเส้นกลาง</text>'
             % (pad_l + iw / 2, Hh - 8))
    g.append('</svg>')
    return "".join(g)


def main():
    ref = load("ref_recheck.json")
    v9 = load("model_rowscan.json")["front"]
    v10 = load("v10_model_rowscan.json")["front"]
    geo10 = load("model_measured_v10.json")
    geo9 = load("model_measured.json")

    R = {k: {x["level"]: x["width"] for x in v["profile_step_0.05"]} for k, v in ref.items()}
    M9 = {x["level"]: x["width"] for x in v9["profile_step_0.05"]}
    M10 = {x["level"]: x["width"] for x in v10["profile_step_0.05"]}

    rows = []
    for lv in LEVELS:
        med = sorted(R[k][lv] for k in R)[1]
        tgt = med * H
        d9 = (M9[lv] - med) * H * 100
        d10 = (M10[lv] - med) * H * 100
        st, stl = status(d10, lv)
        rows.append({"level": lv, "tgt_m": tgt, "v9_m": M9[lv] * H, "v10_m": M10[lv] * H,
                     "d9": d9, "d10": d10, "status": st, "label": stl,
                     "region": region_of(lv), "fixed": abs(d9) > WARN_CM and abs(d10) <= WARN_CM})

    fixed = [r for r in rows if r["fixed"]]
    still = [r for r in rows if r["status"] == "bad"]

    # CSV
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["level", "height_m", "target_m", "v9_m", "v10_m", "delta_v9_cm", "delta_v10_cm", "status", "region"])
    for r in rows:
        w.writerow(["%.2f" % r["level"], "%.3f" % (r["level"] * H), "%.3f" % r["tgt_m"],
                    "%.3f" % r["v9_m"], "%.3f" % r["v10_m"],
                    "%+.1f" % r["d9"], "%+.1f" % r["d10"], r["status"], r["region"]])
    csv_text = buf.getvalue().rstrip("\n")

    # KPI ก่อน/หลัง
    def kpi(name, tgt, a, b, unit="ม."):
        st, stl = status((b - tgt) * 100, 0.65)
        return ('<div class="kpi %s"><div class="kpi-h">%s</div>'
                '<div class="kpi-row"><span class="kpi-k">เป้า</span><span class="kpi-v">%.3f %s</span></div>'
                '<div class="kpi-row"><span class="kpi-k">V9 (ก่อน)</span><span class="kpi-v">%.3f %s</span></div>'
                '<div class="kpi-row"><span class="kpi-k">V10 (หลัง)</span><span class="kpi-v"><b>%.3f %s</b></span></div>'
                '<div class="kpi-d">%+.1f ซม. <span class="badge %s">%s</span></div></div>'
                % (st, name, tgt, unit, a, unit, b, unit, (b - tgt) * 100, st, stl))

    kpis = "".join([
        kpi("ความสูงรวม", 1.710, geo9["height_m"], geo10["height_m"]),
        kpi("ชายกระโปรง (level 0.10)", rows[2]["tgt_m"], rows[2]["v9_m"], rows[2]["v10_m"]),
        kpi("หัว (level 0.65)", rows[13]["tgt_m"], rows[13]["v9_m"], rows[13]["v10_m"]),
        kpi("ครีบ (level 0.90)", rows[18]["tgt_m"], rows[18]["v9_m"], rows[18]["v10_m"]),
    ])

    trs = []
    for r in rows:
        cls = r["status"]
        trs.append(
            '<tr class="st-{st}"><td class="num">{lv:.2f}</td>'
            '<td class="num">{t:.3f}</td>'
            '<td class="num dim">{a:.3f}</td>'
            '<td class="num strong">{b:.3f}</td>'
            '<td class="num {c9}">{d9:+.1f}</td>'
            '<td class="num {c10}">{d10:+.1f}</td>'
            '<td><span class="badge {st}">{stl}</span></td>'
            '<td class="dim">{reg}</td></tr>'.format(
                st=cls, lv=r["level"], t=r["tgt_m"], a=r["v9_m"], b=r["v10_m"],
                c9="neg" if r["d9"] < 0 else "pos", d9=r["d9"],
                c10="neg" if r["d10"] < 0 else "pos", d10=r["d10"],
                stl=r["label"], reg=r["region"]))

    summary = [
        ("แก้แล้วตรงเป้า (ภายใน ±%.0f ซม.)" % WARN_CM, len(fixed), "ok"),
        ("ยังคลาดเคลื่อนเกิน ±%.0f ซม." % WARN_CM, len(still), "bad"),
        ("ช่วงที่ขึ้นกับท่าทาง (ไม่ตัดสิน)", sum(1 for r in rows if r["status"] == "pose"), "pose"),
    ]
    chips = "".join('<div class="stat %s"><b>%d</b><span>%s</span></div>' % (c, n, t) for t, n, c in summary)

    remaining = "".join(
        '<li class="fix bad"><div class="fix-n">!</div><div class="fix-b">'
        '<div class="fix-h">level %.2f · %s <span class="badge bad">ต้องแก้</span></div>'
        '<div class="fix-d">เป้า %.3f ม. · V10 %.3f ม. · ต่าง %+.1f ซม.</div></div></li>'
        % (r["level"], r["region"], r["tgt_m"], r["v10_m"], r["d10"]) for r in still) if still else ""

    with open(os.path.join(ROOT, "tools", "fix_template.html"), encoding="utf-8") as f:
        tpl = f.read()
    css = open(os.path.join(ROOT, "tools", "report.css"), encoding="utf-8").read()

    def b64(p):
        import base64
        with open(p, "rb") as f:
            return base64.b64encode(f.read()).decode()

    values = {
        "css": css, "kpi": kpis, "chart": chart(rows), "table": "".join(trs),
        "chips": chips, "remaining": remaining,
        "v9_4v": b64(os.path.join(SPEC, "model_solid_4views.png")),
        "v10_4v": b64(os.path.join(SPEC, "v10_model_solid_4views.png")),
        "h9": "%.4f" % geo9["height_m"], "h10": "%.4f" % geo10["height_m"],
        "w9": "%.4f" % geo9["width_m"], "w10": "%.4f" % geo10["width_m"],
        "d9": "%.4f" % geo9["depth_m"], "d10": "%.4f" % geo10["depth_m"],
        "nfix": str(len(fixed)), "nrows": str(len(rows)),
        "csv": csv_text.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${"),
    }
    html = tpl
    for k, v in values.items():
        html = html.replace("{{%s}}" % k, str(v))
    import re
    left = re.findall(r"\{\{[a-z0-9_]+\}\}", html)
    if left:
        raise SystemExit("placeholder ค้าง: %s" % set(left))
    dst = os.path.join(ROOT, "turnaround_spec_v10.html")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(SPEC, "turnaround_spec_v10.csv"), "w", encoding="utf-8") as f:
        f.write(csv_text + "\n")
    print("wrote", dst, os.path.getsize(dst), "bytes")
    print("แก้แล้วตรงเป้า %d / %d ระดับ · ยังคลาด >%.0f ซม. %d ระดับ"
          % (len(fixed), len(rows), WARN_CM, len(still)))


if __name__ == "__main__":
    main()
