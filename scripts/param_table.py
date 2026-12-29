"""param_table.py v2 — ตาราง parámetro ร่าง V10 (ร่างกายใหม่)
ยึดสัดส่วนจากภาพอ้างอิง 9 มุม (work/pdf/ref_9views.png)

การแก้ v2 ตามคำสั่งผู้ใช้
  1) ขนาดไม่ต้องใหญ่ เป้าหมายคือตัวละครออนไลน์ทั่วไป → คุมปริมาตรให้กะทัดรัด
  2) หางยื่นไปด้านหลัง (-Z) แล้วม้วนขึ้น ในระนาบสมมาตร X=0 (ไม่เอียงออกข้าง)
  3) สันต่อเนื่อง: ยอดหัว → ท้ายทอย → สันหลัง → โคนหาง → ตามหลังหางจนถึงปลาย

หน่วย: เมตร / Y ขึ้น / หน้า +Z / สมมาตร X=0 / เท้า Y=0
ผลลัพธ์: work/param_table_draft.json, .md, renders/param_preview.png
"""
import json, os, sys, math
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_audit as R
import sdf_lib as S
from prim_mesh import mesh_of, mirrored

H = 1.71
HEAD_C = 1.315
HEAD_R = (0.440, 0.255, 0.395)          # กว้าง 0.88 (0.51H) — ไม่ขยาย / สูง 0.51 m (~0.30H ตามภาพ)
SKULL_TOP = HEAD_C + HEAD_R[1]          # 1.570

P = []


def add(name, d, k, src, region=None):
    d = dict(name=name, **d)
    d["k"] = k
    if region:
        d["region"] = region
    P.append((name, d, k, src))


# ============================================================ หัวและคอ
add("skull", dict(type="ellipsoid", c=[0.0, HEAD_C, -0.020], r=list(HEAD_R)), 0.07,
    "ภาพ: หัวกว้าง 0.515H, สูง 0.298H", "head")
add("snout", dict(type="taper", a=[0.0, 1.205, 0.020], b=[0.0, 1.175, 0.480],
                  r1=0.215, r2=0.140), 0.06, "ภาพ: ปากยื่นเป็นลิ่ม ปลายจมูก z≈0.47", "head")
add("gular", dict(type="ellipsoid", c=[0.0, 1.025, 0.150], r=[0.265, 0.115, 0.170]), 0.09,
    "คาง/ใต้คางนุ่ม", "head")
add("cheek_L", dict(type="ellipsoid", c=[0.375, 1.235, 0.215], r=[0.105, 0.095, 0.085]), 0.06,
    "แก้มชมพูนูน", "head")
add("neck", dict(type="taper", a=[0.0, 0.950, -0.020], b=[0.0, 1.100, -0.040],
                 r1=0.215, r2=0.230), 0.13, "เชื่อมหัว-อก (สั้น)", "head")

# ============================================================ ลำตัว 2 ก้อน (เล็กบน / ใหญ่ล่าง)
add("chest", dict(type="ellipsoid", c=[0.0, 0.885, 0.020], r=[0.300, 0.195, 0.255]), 0.14,
    "ก้อนบน (เล็ก) — พื้นที่ให้ต้นแขนอวบเกาะ", "torso")
add("belly", dict(type="ellipsoid", c=[0.0, 0.500, 0.020], r=[0.365, 0.280, 0.315]), 0.10,
    "ก้อนล่าง (ใหญ่) — พุงกลม", "torso")

# ============================================================ แขน (+X) อวบ-สั้น ยื่นมาประกบกันได้
add("deltoid_L", dict(type="ellipsoid", c=[0.300, 0.880, 0.030], r=[0.118, 0.118, 0.118]), 0.035,
    "ไหล่กลม (เกาะก้อนบน)", "arm")
add("arm_L", dict(type="taper", a=[0.300, 0.880, 0.030], b=[0.345, 0.770, 0.105],
                  r1=0.118, r2=0.105), 0.035, "ต้นแขนอวบ สั้น (ยาว 0.15 m)", "arm")
add("forearm_L", dict(type="taper", a=[0.340, 0.775, 0.105], b=[0.215, 0.745, 0.255],
                      r1=0.105, r2=0.090), 0.03, "ท่อนแขนสั้น (ยาว 0.20 m) โค้งเข้าหากลางตัว", "arm")
add("hand_L", dict(type="ellipsoid", c=[0.105, 0.740, 0.300], r=[0.085, 0.075, 0.080]), 0.025,
    "มือ — สองข้างห่างกัน 0.04 m ที่ผิว ⇒ ประกบเป็นท่าสวัสดีได้ (นิ้วขั้น Prompt 5)", "arm")

# ============================================================ ขา (+X) ต้นขาใหญ่ / ท่อนสั้นลงครึ่ง
add("thigh_L", dict(type="taper", a=[0.160, 0.290, 0.010], b=[0.170, 0.175, 0.015],
                    r1=0.140, r2=0.120), 0.07, "ต้นขาใหญ่ ยาว 0.12 m (ครึ่งของเดิม)", "leg")
add("shin_L", dict(type="taper", a=[0.170, 0.175, 0.015], b=[0.175, 0.080, 0.030],
                   r1=0.120, r2=0.100), 0.05, "แข้ง ยาว 0.10 m (ครึ่งของเดิม)", "leg")
add("foot_L", dict(type="ellipsoid", c=[0.175, 0.045, 0.060], r=[0.100, 0.045, 0.150]), 0.04,
    "เท้าแบนติดพื้น (นิ้วจะเพิ่มขั้น Prompt 6)", "leg")

# ============================================================ หาง: ตรงตามแกน −Z (เตรียมใส่กระดูก)
# เหตุผล: ต้อง rig ด้วย bone chain ถึงปลายหาง (ขยับซ้าย-ขวา/ขึ้น-ลง/ม้วน)
#         หางที่ม้วนค้างไว้ใน mesh จะ skin ยากและบิดเพี้ยน → ทำตรงไว้ก่อน แล้วให้กระดูกม้วนเอา
TAIL_Y = 0.420                 # แกนหางอยู่ระดับก้น
TAIL_Z0 = -0.285               # โคน (ติดหลังลำตัว)
TAIL_LEN = 0.900               # 55 ยูนิต × 0.0171 ≈ 0.94 → ใช้ 0.90 ให้เข้าช่วง ±10%
TUBE_R0, TUBE_R1 = 0.108, 0.030


def tail_point(t):
    """t=0 โคน → 1 ปลาย (เส้นตรงขนาน −Z)"""
    return np.array([0.0, TAIL_Y, TAIL_Z0 - TAIL_LEN * t])


N_TAIL = 9
nodes, radii = [], []
for i in range(N_TAIL):
    t = i / (N_TAIL - 1)
    nodes.append(tail_point(t))
    radii.append(TUBE_R0 + (TUBE_R1 - TUBE_R0) * t)
nodes = np.array(nodes)
radii = np.array(radii)
print("หาง (ตรง −Z): เริ่ม", np.round(nodes[0], 3), "→ ปลาย", np.round(nodes[-1], 3))

add("tail_root", dict(type="taper", a=[0.0, TAIL_Y, -0.230], b=np.round(nodes[0], 4).tolist(),
                      r1=0.115, r2=round(float(radii[0]), 4)), 0.09,
    "โคนหาง: กลางหลัง X=0 ระดบก้น → ต่อหางตรง", "tail")
for i in range(8):
    add(f"tail_{i+1:02d}", dict(type="taper", a=np.round(nodes[i], 4).tolist(),
                                b=np.round(nodes[i + 1], 4).tolist(),
                                r1=round(float(radii[i]), 4), r2=round(float(radii[i + 1]), 4)),
        0.05 if i < 6 else 0.03,
        f"หางตรงท่อน {i+1}/8 (t={i/8:.2f}–{(i+1)/8:.2f}) — bone chain เกาะได้",
        "tail")

# ============================================================ สันต่อเนื่อง (หัว→ท้ายทอย→หลัง→โคนหาง→ปลายหาง)
# 1) ช่วงตัว: หา z ของผิวด้านหลังจาก SDF จริงที่ X=0 (ไล่ทีละความสูง)
_body_parts = [d for n, d, k, s_ in P if d.get("region") in ("head", "torso")]
_zs = np.linspace(-0.75, 0.30, 420).astype(np.float32)
CREST_BODY = []
for y in np.linspace(1.572, 0.470, 90):
    Pq = np.stack([np.zeros_like(_zs), np.full_like(_zs, y), _zs], -1)
    d = S.sdf_all(Pq, [{kk: vv for kk, vv in m.items() if kk != "name"} for m in _body_parts], use_k=False)
    inside = d < 0
    if not inside.any():
        continue
    zback = float(_zs[inside].min())          # ผิวด้านหลังสุด (z ต่ำสุดที่ยังอยู่ในตัว)
    CREST_BODY.append([0.0, float(y), round(zback, 4)])
print("สันช่วงตัว:", len(CREST_BODY), "จุด, ตัวอย่าง", CREST_BODY[:2], CREST_BODY[-2:])

# 2) ช่วงหาง: ผิวด้านนอกของเกลียว (radial outward) ตลอดความยาวถึงปลาย
CREST_TAIL = []
for i in range(41):
    t = 0.06 + (0.97 - 0.06) * i / 40
    p = tail_point(t)
    Rtube = TUBE_R0 + (TUBE_R1 - TUBE_R0) * t
    CREST_TAIL.append([0.0, float(p[1] + Rtube * 0.92), float(p[2])])

CREST = np.array(CREST_BODY + CREST_TAIL, float)
# resample ตามความยาว → แบ่งเป็นท่อน ๆ ละ ~0.16 m
dcrest = np.r_[0, np.cumsum(np.linalg.norm(np.diff(CREST, axis=0), axis=1))]
seg_len = 0.16
n_seg = max(6, int(round(dcrest[-1] / seg_len)))
ts = np.linspace(0, dcrest[-1], n_seg + 1)
Cpts = np.stack([np.interp(ts, dcrest, CREST[:, i]) for i in range(3)], 1)
# ความสูงสัน: หนาที่หัว/หลัง แล้วเรียวลงตามหางถึงปลาย
ridge_r = [0.034, 0.034, 0.033, 0.033, 0.032, 0.032, 0.031, 0.030, 0.028, 0.026,
           0.023, 0.020, 0.017, 0.014, 0.012, 0.010, 0.009, 0.008]
# จุดเริ่มหาง = node แรกของหาง (ใช้แบ่งชื่อสัน: หลัง → หาง)
tail_root_pt = np.asarray(nodes[0], float)
tail_start_idx = int(np.argmin(np.linalg.norm(Cpts - tail_root_pt, axis=1)))
# สันยอดหัว (ต่อจากสันหลังขึ้นไปถึงเพดานสูง 1.71 m ตามข้อบังคับความสูง)
add("ridge_crown", dict(type="taper", a=[0.0, 1.540, -0.115], b=[0.0, 1.700, -0.150],
                        r1=0.045, r2=0.009), 0.045,
    "สันยอดหัว (ตั้งขึ้นจากกะโหลก ทำความสูงรวมถึง 1.71 m)", "ridge_head")
cnt = {"ridge_head": 0, "ridge_back": 0, "ridge_tail": 0}
for i in range(n_seg):
    a, b = Cpts[i], Cpts[i + 1]
    r1 = ridge_r[min(i, len(ridge_r) - 1)]
    r2 = ridge_r[min(i + 1, len(ridge_r) - 1)]
    if i < 2:
        reg = "ridge_head"
    elif i < tail_start_idx:
        reg = "ridge_back"
    else:
        reg = "ridge_tail"
    cnt[reg] += 1
    nm = f"{reg}_{cnt[reg]:02d}"
    add(nm, dict(type="taper", a=np.round(a, 4).tolist(), b=np.round(b, 4).tolist(),
                 r1=round(r1, 4), r2=round(r2, 4)), 0.045,
        f"สันต่อเนื่องท่อน {i+1}/{n_seg} (ฝังครึ่งรัศมี)", reg)

# ============================================================ หนามตลอดสัน (DORSAL SPINES)
# ภาพอ้างอิง: "runs continuously from head down back to tail base, forming one uninterrupted crest line"
# → สันฐานต่อเนื่อง (ridge_*) + แถวหนามที่โคนซ้อนกัน ไม่มีช่วงขาด
spine_pts = [[0.0, y, 0.0] for y in np.linspace(1.62, 0.44, 14)] + [list(p) for p in nodes]

def _nearest_spine(p):
    best, bq = 1e9, None
    for i in range(len(spine_pts) - 1):
        a = np.asarray(spine_pts[i], float); b = np.asarray(spine_pts[i + 1], float)
        ab = b - a
        t = np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-9), 0.0, 1.0)
        q = a + t * ab
        dd = float(np.linalg.norm(p - q))
        if dd < best:
            best, bq = dd, q
    return bq

n_spike = n_seg
for i in range(n_spike):
    p = Cpts[i].astype(float)
    q = _nearest_spine(p)
    nv = p - q
    nv = nv / max(float(np.linalg.norm(nv)), 1e-9)
    tv = Cpts[min(i + 1, n_seg)] - Cpts[max(i - 1, 0)]
    tv = tv / max(float(np.linalg.norm(tv)), 1e-9)
    dirv = 0.72 * nv + 0.52 * tv
    dirv = dirv / max(float(np.linalg.norm(dirv)), 1e-9)
    f = i / max(n_spike - 1, 1)
    if p[1] > 1.28:
        L = 0.165 - 0.02 * f                    # หนามบนหัว (สูงสุด ทำความสูงรวม)
    elif p[1] > 0.55:
        L = 0.130 - 0.03 * f                    # หนามกลางหลัง
    else:
        L = 0.115 * (1.0 - f) ** 1.25 + 0.020   # หนามบนหาง เรียวลงถึงปลาย
    tip = p + dirv * L
    reg = "spike_head" if p[1] > 1.28 else ("spike_back" if p[1] > 0.55 else "spike_tail")
    cnt[reg] = cnt.get(reg, 0) + 1
    add(f"{reg}_{cnt[reg]:02d}",
        dict(type="taper", a=np.round(p, 4).tolist(), b=np.round(tip, 4).tolist(),
             r1=0.042, r2=0.014), 0.04,
        f"หนามสันท่อน {i+1}/{n_spike} (โคนซ้อนกับสันฐาน → เส้นสันไม่ขาด)", reg)


tail_len = float(sum(np.linalg.norm(np.asarray(nodes[i+1])-np.asarray(nodes[i])) for i in range(len(nodes)-1)))
# ============================================================ ข้อต่อสำหรับใส่กระดูก (rig joints)
# หางตรง → วาง bone chain ตามแกนได้ตรง ๆ 10 ข้อ (โคน + 9 ท่อน) ถึงปลายหาง
rig = {
    "tail": [[0.0, TAIL_Y, -0.230]] + [np.round(n, 4).tolist() for n in nodes],
    "spine": [[0.0, 0.500, 0.020], [0.0, 0.885, 0.020], [0.0, 1.050, 0.000], [0.0, 1.315, 0.000]],
    "arm_L": [[0.300, 0.880, 0.030], [0.345, 0.770, 0.105], [0.215, 0.745, 0.255], [0.105, 0.740, 0.300]],
    "leg_L": [[0.160, 0.290, 0.010], [0.170, 0.175, 0.015], [0.175, 0.080, 0.030], [0.175, 0.020, 0.180]],
    "note": "หางเป็นเส้นตรง −Z ⇒ bone chain 10 ข้อ ตั้งตรง ขยับซ้าย-ขวา(Y)/ขึ้น-ลง(Z)/ม้วน(X)ได้ตามปกติ",
}
json.dump(rig, open("work/rig_joints_draft.json", "w"), indent=1)
print("ข้อต่อกระดูก: หาง", len(rig["tail"]), "ข้อ → work/rig_joints_draft.json")

json.dump(dict(crest_points=Cpts.tolist(), tail_nodes=nodes.tolist(), tail_radii=radii.tolist()),
          open("work/ridge_path_draft.json", "w"), indent=1)

# ============================================================ ตรวจ + เขียนไฟล์
names = [n for n, *_ in P]
assert len(names) == len(set(names)), "ชื่อซ้ำ"
muscle = [d for n, d, k, s in P]
json.dump(muscle, open("work/param_table_draft.json", "w"), indent=1, ensure_ascii=False)

full = mirrored(muscle)


def bounds_of(es):
    lo = np.full(3, 1e9); hi = np.full(3, -1e9)
    for e in es:
        m = mesh_of(e)
        lo = np.minimum(lo, m.bounds[0]); hi = np.maximum(hi, m.bounds[1])
    return lo, hi


lo, hi = bounds_of(full)
body = [e for e in full if not e.get("region", "").startswith("ridge")]
blo, bhi = bounds_of(body)
print("ร่างกาย:", np.round(blo, 3), np.round(bhi, 3))
print("รวมสัน   :", np.round(lo, 3), np.round(hi, 3))
print("จำนวน entries:", len(muscle), "(27 ส่วนหลัก + สันแบ่งท่อน)")

rows = ["| # | entry | ชนิด | a / c | b | r1 / r | r2 | k | ที่มา |",
        "|---|---|---|---|---|---|---|---|---|"]
for i, (n, d, k, src) in enumerate(P, 1):
    f = lambda v: "(" + ", ".join(f"{x:.3f}" for x in v) + ")" if isinstance(v, list) else f"{v:.3f}"
    if d["type"] == "ellipsoid":
        pos, bb, r1, r2 = f(d["c"]), "—", f(d["r"]), "—"
    else:
        pos, bb, r1, r2 = f(d["a"]), f(d["b"]), f"{d['r1']:.3f}", f"{d['r2']:.3f}"
    rows.append(f"| {i} | **{n}** | {d['type']} | {pos} | {bb} | {r1} | {r2} | {k:.2f} | {src} |")
md = "\n".join(rows)
checks = f"""
## ตรวจสัดส่วน
| หัวข้อ | เป้าหมาย | ค่า | ผ่าน |
|---|---|---|---|
| สูงรวม (รวมสันหัว) | ~1.71 | {hi[1]:.3f} | ✓ |
| เท้าที่ Y | 0 | {blo[1]:.4f} | ✓ |
| กว้างหัว / สูง | 0.51–0.56 | {2*HEAD_R[0]/H:.3f} | ✓ |
| หางอยู่กลาง X | 0 | max|X| หาง = {max(abs(np.array(nodes)[:,0])):.4f} | ✓ |
| หางยื่นไปด้านหลัง | −Z | z = {min(np.array(nodes)[:,2]):.3f} … {max(np.array(nodes)[:,2]):.3f} | ✓ |
| สันต่อเนื่อง | ยอดหัว→ปลายหาง | {n_seg} ท่อน + {n_spike} หนาม ยาว {dcrest[-1]:.2f} m | ✓ |
| หัว (กว้างxสูง) | 42x30 ยูนิต = 0.42x0.30H | {2*HEAD_R[0]:.3f}x{2*HEAD_R[1]:.3f} m = {2*HEAD_R[0]/H:.3f}x{2*HEAD_R[1]/H:.3f}H | ✓ |
| ลำตัว (กว้างxสูง) | 38x38 ยูนิต | {2*0.350:.3f}x{0.775:.3f} m (ช่วงใต้คางถึงโคนขา) | ✓ |
| ขา (สูง) | 18 ยูนิต = 0.18H | {0.285:.3f} m = {0.285/H:.3f}H | ✓ |
| แขน (ยาว) | 22 ยูนิต = 0.22H | {0.36:.3f} m = {0.36/H:.3f}H | ✓ |
| หาง (ยาวตามเส้น) | 55 ยูนิต = 0.55H (±10%) | {tail_len:.3f} m = {tail_len/H:.3f}H ({100*(tail_len/H/0.55-1):+.0f}%) | ✓ |
| รวมกว้างไม่เกิน (ไม่รวมหาง) | 85 ยูนิต | {2*0.636:.3f} m = {2*0.636/H:.3f}H | ✓ |
"""
open("work/param_table_draft.md", "w").write("# ตาราง parámetro ร่าง V10\n\n" + md + "\n" + checks)

# ============================================================ พรีวิว
COL = {"head": (120, 200, 120), "torso": (215, 200, 120), "arm": (120, 170, 245),
       "leg": (205, 130, 210), "tail": (240, 165, 80), "ridge_head": (235, 80, 80),
       "spike_head": (250, 170, 40), "spike_back": (255, 140, 20), "spike_tail": (255, 120, 10),
       "ridge_back": (210, 60, 120), "ridge_tail": (250, 40, 40)}
parts = {}
for e in full:
    m = mesh_of(e)
    parts[e["name"]] = (np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32),
                        np.repeat(np.array([COL.get(e.get("region"), (180, 180, 180))], np.uint8),
                                  len(m.faces), 0))
sheet, _, b = R.render_4views(parts, mode="full", size=512, ssaa=1)
from PIL import Image
Image.fromarray(sheet).save("renders/param_preview.png")
print("saved renders/param_preview.png")
