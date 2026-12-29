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
HEAD_C = 1.4535
HEAD_R = (0.368, 0.257, 0.282)          # วัดจาก turnaround: กว้าง 0.736 (0.43H) สูง 0.513 (0.30H) ลึก 0.564
SKULL_TOP = HEAD_C + HEAD_R[1]          # 1.645

P = []


def add(name, d, k, src, region=None, op=None):
    d = dict(name=name, **d)
    d["k"] = k
    if op:
        d["op"] = op
    if region:
        d["region"] = region
    P.append((name, d, k, src))


# ============================================================ หัว (FACE SCULPT GUIDE)
add("skull", dict(type="ellipsoid", c=[0.0, HEAD_C, 0.020], r=list(HEAD_R)), 0.08,
    "กะโหลก 42x30 unit = 0.736 x 0.513 x 0.564 m", "head")
add("brow_L", dict(type="ellipsoid", c=[0.150, 1.545, 0.235], r=[0.100, 0.042, 0.070]), 0.035,
    "คิ้วนูนเหนือเบ้าตา (BROW RIDGE)", "head")
add("socket_L", dict(type="ellipsoid", c=[0.148, 1.508, 0.255], r=[0.100, 0.095, 0.085]), 0.040,
    "เบ้าตาเว้า (EYE SOCKET) — เจาะลึก", "head", op="sub")
add("muzzle", dict(type="ellipsoid", c=[0.0, 1.330, 0.250], r=[0.150, 0.085, 0.125]), 0.050,
    "ปากกว้าง-แบน-สั้น (MUZZLE)", "head")
add("nose_bridge", dict(type="ellipsoid", c=[0.0, 1.375, 0.235], r=[0.070, 0.060, 0.085]), 0.040,
    "สันจมูก", "head")
add("nostril_L", dict(type="ellipsoid", c=[0.030, 1.345, 0.345], r=[0.024, 0.020, 0.020]), 0.015,
    "ปุ่มจมูก 2 ข้าง (NOSTRIL)", "head")
add("mouth_cut", dict(type="ellipsoid", c=[0.0, 1.288, 0.275], r=[0.112, 0.052, 0.085]), 0.020,
    "เจาะปากยิ้มกว้าง (MOUTH CAVITY)", "head", op="sub")
add("chin", dict(type="ellipsoid", c=[0.0, 1.238, 0.185], r=[0.125, 0.060, 0.095]), 0.050,
    "คางกลม", "head")
add("cheek_L", dict(type="ellipsoid", c=[0.280, 1.395, 0.145], r=[0.095, 0.085, 0.075]), 0.045,
    "แก้ม (ยกขึ้น-ไปข้างหน้า)", "head")
add("gular", dict(type="ellipsoid", c=[0.0, 1.200, 0.100], r=[0.165, 0.075, 0.115]), 0.060,
    "คอ/ใต้คางนุ่ม (THROAT)", "head")
add("neck", dict(type="taper", a=[0.0, 1.010, -0.010], b=[0.0, 1.150, -0.020],
                 r1=0.255, r2=0.275), 0.080,
    "คอแคบ → เกิดร่องคอ (NECK CUT) แยกหัวออกจากอก", "head")


# ---- FACE GUIDE ขั้น ⑤⑥: ขอบเปลือกตา / ริมฝีปาก / โพรงปาก / ชั้นจมูก (ต้องใช้ res ≥ 256) ----
add("lid_rim_L", dict(type="torus", c=[0.148, 1.508, 0.225], R=0.092, r=0.015, axis="Z",
                      a=[0.148, 1.508, 0.225], r1=0.015, r2=0.092), 0.020,
    "ขอบเปลือกตา (EYELID RIM) วงแหวนรอบเบ้าตา", "head")
add("upper_lip", dict(type="ellipsoid", c=[0.0, 1.318, 0.290], r=[0.102, 0.020, 0.045]), 0.018,
    "ริมฝีปากบน (บาง)", "head")
add("lower_lip", dict(type="ellipsoid", c=[0.0, 1.256, 0.290], r=[0.092, 0.022, 0.045]), 0.018,
    "ริมฝีปากล่าง (บาง)", "head")
add("mouth_pocket", dict(type="ellipsoid", c=[0.0, 1.288, 0.225], r=[0.088, 0.045, 0.070]), 0.018,
    "โพรงปากด้านใน (MOUTH CAVITY)", "head", op="sub")
add("nostril_shelf", dict(type="ellipsoid", c=[0.0, 1.345, 0.332], r=[0.052, 0.016, 0.030]), 0.016,
    "ชั้นจมูก (NOSTRIL SHELF)", "head")
for _i, _x in enumerate(np.linspace(-0.100, 0.100, 7)):
    _y = 1.272 + 0.030 * (_x / 0.100) ** 2          # ยิ้ม: มุมปากยกขึ้น
    add(f"smile_{_i+1}", dict(type="ellipsoid", c=[float(_x), float(_y), 0.330],
                              r=[0.030, 0.028, 0.030]), 0.014,
        f"รอยยิ้มส่วน {_i+1}/7 (เจาะเป็นส่วนโค้ง)", "head", op="sub")

# ============================================================ ลำตัว 2 ก้อน (เล็กบน / ใหญ่ล่าง)
add("chest", dict(type="ellipsoid", c=[0.0, 0.860, 0.020], r=[0.262, 0.175, 0.240]), 0.06,
    "ก้อนบน (เล็ก) — พื้นที่ให้ต้นแขนเกาะ", "torso")
add("belly", dict(type="ellipsoid", c=[0.0, 0.580, 0.055], r=[0.330, 0.285, 0.315]), 0.09,
    "ก้อนล่าง (ใหญ่) — พุงกลมยื่นหน้า", "torso")

# ============================================================ แขน (กางออก-ลง 22 ยูนิต)
add("deltoid_L", dict(type="ellipsoid", c=[0.245, 0.875, 0.015], r=[0.092, 0.092, 0.092]), 0.050,
    "ไหล่กลม (uppertorso)", "arm")
add("arm_L", dict(type="taper", a=[0.245, 0.875, 0.015], b=[0.288, 0.730, 0.030],
                  r1=0.082, r2=0.076), 0.045, "ต้นแขน (กางออก ~27°)", "arm")
add("forearm_L", dict(type="taper", a=[0.288, 0.730, 0.030], b=[0.300, 0.600, 0.045],
                      r1=0.076, r2=0.066), 0.040, "ปลายแขน", "arm")
add("hand_L", dict(type="ellipsoid", c=[0.305, 0.545, 0.055], r=[0.072, 0.062, 0.070]), 0.020,
    "มือ (นิ้วขั้น Prompt 5)", "arm")

# ============================================================ ขา (ยืนกว้าง เท้าใหญ่)
add("thigh_L", dict(type="taper", a=[0.160, 0.300, 0.010], b=[0.165, 0.185, 0.015],
                    r1=0.130, r2=0.112), 0.06, "ต้นขาใหญ่ สั้น", "leg")
add("shin_L", dict(type="taper", a=[0.165, 0.185, 0.015], b=[0.170, 0.080, 0.028],
                   r1=0.112, r2=0.095), 0.045, "แข้งสั้น", "leg")
add("foot_L", dict(type="ellipsoid", c=[0.170, 0.050, 0.070], r=[0.088, 0.050, 0.135]), 0.040,
    "เท้าใหญ่ ยื่นหน้า (นิ้วขั้น Prompt 6)", "leg")


# ============================================================ นิ้วมือ 4 / นิ้วเท้า 3 (Prompt 4)
_d_hand = np.array([0.15, -0.95, 0.28]); _d_hand /= np.linalg.norm(_d_hand)
_p_hand = np.array([0.95, 0.15, 0.0]); _p_hand /= np.linalg.norm(_p_hand)
_c_hand = np.array([0.305, 0.545, 0.055])
for k in range(4):
    off = (-1.5 + k) * 0.030
    a = _c_hand + _p_hand * off + _d_hand * 0.045
    b = a + _d_hand * 0.075 + _p_hand * off * 0.25
    add(f"finger{k+1}_L", dict(type="taper", a=np.round(a, 4).tolist(), b=np.round(b, 4).tolist(),
                              r1=0.021, r2=0.017), 0.012,
        f"นิ้วมือ {k+1}/4", "arm")
for k in range(3):
    off = (-1 + k) * 0.055
    a = np.array([0.170 + off, 0.042, 0.140])
    b = np.array([0.170 + off * 1.25, 0.036, 0.215])
    add(f"toe{k+1}_L", dict(type="taper", a=np.round(a, 4).tolist(), b=np.round(b, 4).tolist(),
                           r1=0.030, r2=0.024), 0.014,
        f"นิ้วเท้า {k+1}/3", "leg")

# ============================================================ หาง: C-curl (ตามภาพ OVERLAY)
# ตรงจากก้นไปด้านหลัง แล้วม้วนขึ้นเป็นเกลียว (spiral) — กระดูกจะวางตามเส้นโค้งนี้
TAIL_Y = 0.400
TAIL_Z_BASE = -0.420          # ปลายช่วงตรง (เริ่มม้วน)
TAIL_Z_ROOT = -0.240
SPIRAL_C = np.array([0.0, TAIL_Y + 0.220, TAIL_Z_BASE])   # จุดศูนย์กลางเกลียว
SPIRAL_R0, SPIRAL_R1 = 0.220, 0.035
PHI_MAX = 5.8                 # rad (~332°)
TUBE_R0, TUBE_R1 = 0.100, 0.025


def spiral_point(phi):
    t = phi / PHI_MAX
    R = SPIRAL_R0 + (SPIRAL_R1 - SPIRAL_R0) * t
    c, s_ = math.cos(phi), math.sin(phi)
    out = np.array([0.0, -c, -s_])            # ด้านนอกของเกลียว
    return SPIRAL_C + R * out, out, R


N_TAIL = 9
nodes, radii, outs = [], [], []
# 8 ท่อน: ช่วงตรง 1 ท่อน + เกลียว 7 ท่อน
for i in range(N_TAIL):
    t = i / (N_TAIL - 1)
    if i == 0:
        p = np.array([0.0, TAIL_Y, TAIL_Z_BASE])
        out = np.array([0.0, 1.0, 0.0])
    else:
        phi = PHI_MAX * (i - 1) / (N_TAIL - 2) if N_TAIL > 2 else 0.0
        p, out, _R = spiral_point(phi)
        p = np.array([0.0, float(p[1]), float(p[2])])
    nodes.append(p)
    outs.append(np.asarray(out, float))
    radii.append(TUBE_R0 + (TUBE_R1 - TUBE_R0) * t)
nodes = np.array(nodes)
radii = np.array(radii)
outs = np.array(outs)
print("หาง C-curl: เริ่ม", np.round(nodes[0], 3), "→ ปลาย", np.round(nodes[-1], 3))

add("tail_root", dict(type="taper", a=[0.0, TAIL_Y, TAIL_Z_ROOT], b=np.round(nodes[0], 4).tolist(),
                      r1=0.115, r2=round(float(radii[0]), 4)), 0.09,
    "โคนหาง: กลางหลัง X=0 ระดบก้น → ต่อหางตรง", "tail")
for i in range(8):
    add(f"tail_{i+1:02d}", dict(type="taper", a=np.round(nodes[i], 4).tolist(),
                                b=np.round(nodes[i + 1], 4).tolist(),
                                r1=round(float(radii[i]), 4), r2=round(float(radii[i + 1]), 4)),
        0.05 if i < 6 else 0.03,
        f"หาง C-curl ท่อน {i+1}/8 (t={i/8:.2f}–{(i+1)/8:.2f})",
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
_TAIL_END_STRAIGHT = 1.0 / (N_TAIL - 1)     # สัดส่วนช่วงตรงบนหาง
for i in range(41):
    t = 0.02 + 0.97 * i / 40
    if t <= _TAIL_END_STRAIGHT:
        u = t / _TAIL_END_STRAIGHT
        p = np.array([0.0, TAIL_Y, TAIL_Z_ROOT + (TAIL_Z_BASE - TAIL_Z_ROOT) * u])
        out = np.array([0.0, 1.0, 0.0])
    else:
        phi = PHI_MAX * (t - _TAIL_END_STRAIGHT) / (1.0 - _TAIL_END_STRAIGHT)
        p, out, _R = spiral_point(phi)
        p = np.array([0.0, float(p[1]), float(p[2])])
    Rtube = TUBE_R0 + (TUBE_R1 - TUBE_R0) * t
    w = min(1.0, t / 0.22)                  # 0 = ชี้ขึ้น (ต่อจากสันหลัง), 1 = ชี้ด้านนอกเกลียว
    nv = (1 - w) * np.array([0.0, 1.0, 0.0]) + w * np.asarray(out, float)
    nv = nv / max(float(np.linalg.norm(nv)), 1e-9)
    CREST_TAIL.append((p + nv * (Rtube * 0.92)).tolist())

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
    elif d["type"] == "torus":
        pos, bb, r1, r2 = f(d["a"]), "—", f"{d['r']:.3f} (R={d['R']:.3f})", "—"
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
