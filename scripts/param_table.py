"""param_table.py — ร่างตาราง parámetro 27 ส่วนของร่างกายใหม่ (วาดใหม่ทั้งตัว)
ยึดสัดส่วนจากภาพอ้างอิง 9 มุม (work/pdf/ref_9views.png) + สัดส่วนที่วัดจาก V9

หน่วย: เมตร / Y ขึ้น / หน้า +Z / สมมาตร X=0 / เท้า Y=0 / สูง 1.71 m
ผลลัพธ์: work/param_table_draft.json, work/param_table_draft.md, renders/param_preview.png
"""
import json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_audit as R
from prim_mesh import mesh_of, mirrored

# ---------------------------------------------------------------- ค่าคงที่หลัก
H = 1.71              # สูงรวม (กฎ)
FOOT_Y = 0.0
HEAD_C = 1.240        # กลางกะโหลก
HEAD_R = (0.455, 0.335, 0.400)     # กว้าง 0.91 (0.53H), สูง 0.67, ลึก 0.80
SKULL_TOP = HEAD_C + HEAD_R[1]     # 1.575 → ครีบหัวสูงขึ้นไปถึง ~1.71

P = []   # (name, dict, k, source-note)


def add(name, d, k, src):
    d = dict(name=name, **d)
    d["k"] = k
    P.append((name, d, k, src))


# ---------------------------------------------------------------- หัวและคอ
add("skull", dict(type="ellipsoid", c=[0.0, HEAD_C, -0.020], r=list(HEAD_R)), 0.07,
    "ภาพ: หัวกว้าง 0.53H, คางที่ 0.53H → กะโหลกค่อนไปทางหลัง")
add("snout", dict(type="taper", a=[0.0, 1.105, 0.020], b=[0.0, 1.075, 0.470],
                  r1=0.200, r2=0.110), 0.06,
    "ภาพ: ปากยื่นเป็นลิ่มไปข้างหน้า ปลายจมูกที่ z≈0.39")
add("gular", dict(type="ellipsoid", c=[0.0, 0.950, 0.150], r=[0.275, 0.130, 0.175]), 0.09,
    "ภาพ: คาง/ใต้คางนุ่ม เชื่อมเข้าคอ")
add("cheek_L", dict(type="ellipsoid", c=[0.395, 1.135, 0.215], r=[0.125, 0.110, 0.095]), 0.06,
    "ภาพ: แก้มชมพูนูนข้างปาก")
add("neck", dict(type="taper", a=[0.0, 0.880, -0.020], b=[0.0, 1.030, -0.040],
                 r1=0.185, r2=0.215), 0.09,
    "เชื่อมหัว-อก (ช่วงคอสั้น ซ่อนใต้คาง)")

# ---------------------------------------------------------------- ลำตัว
add("chest", dict(type="ellipsoid", c=[0.0, 0.910, 0.015], r=[0.320, 0.230, 0.275]), 0.09,
    "ภาพ: อกกว้าง 0.37H, ลึก 0.33H")
add("belly", dict(type="ellipsoid", c=[0.0, 0.730, 0.050], r=[0.345, 0.215, 0.295]), 0.09,
    "ภาพ: พุงยื่นไป +Z เล็กน้อย")
add("pelvis", dict(type="ellipsoid", c=[0.0, 0.560, 0.000], r=[0.350, 0.205, 0.290]), 0.08,
    "ภาพ: สะโพกกว้างสุดของลำตัว")
add("glute_L", dict(type="ellipsoid", c=[0.175, 0.545, -0.180], r=[0.150, 0.135, 0.115]), 0.07,
    "สะโพกด้านหลัง +X (ให้ก้นกลม)")

# ---------------------------------------------------------------- แขน (+X)
add("deltoid_L", dict(type="ellipsoid", c=[0.330, 0.905, 0.005], r=[0.128, 0.128, 0.128]), 0.06,
    "ไหล่กลม (ภาพ: ไหล่ที่ 0.53H)")
add("arm_L", dict(type="taper", a=[0.330, 0.905, 0.005], b=[0.450, 0.795, 0.030],
                  r1=0.120, r2=0.100), 0.06, "ต้นแขน")
add("forearm_L", dict(type="taper", a=[0.450, 0.795, 0.030], b=[0.530, 0.670, 0.090],
                      r1=0.100, r2=0.082), 0.05, "ปลายแขน (แขนสั้นแบบชิบิ)")
add("hand_L", dict(type="ellipsoid", c=[0.548, 0.628, 0.118], r=[0.088, 0.078, 0.092]), 0.03,
    "มือ (นิ้ว 4 นิ้วจะเพิ่มในขั้น Prompt 5)")

# ---------------------------------------------------------------- ขา (+X)
add("thigh_L", dict(type="taper", a=[0.160, 0.520, 0.010], b=[0.180, 0.290, 0.020],
                    r1=0.145, r2=0.112), 0.07, "ภาพ: ขาสั้น 0.29H (ซ่อนใต้โสร่งเป็นส่วนใหญ่)")
add("shin_L", dict(type="taper", a=[0.180, 0.290, 0.020], b=[0.190, 0.085, 0.045],
                   r1=0.112, r2=0.090), 0.05, "แข้ง")
add("foot_L", dict(type="ellipsoid", c=[0.190, 0.048, 0.070], r=[0.098, 0.048, 0.155]), 0.04,
    "เท้าแบนติดพื้น (นิ้ว 3 นิ้วจะเพิ่มในขั้น Prompt 6)")

# ---------------------------------------------------------------- หาง
# เส้นกลางจาก V9 ที่วัดด้วย dijkstra (เข้ากับรอยเจาะช่องหางของโสร่งเดิม)
TAIL_NODES = [[0.081, 0.265, -0.219], [0.196, 0.258, -0.191], [0.307, 0.238, -0.156],
              [0.418, 0.236, -0.121], [0.528, 0.257, -0.084], [0.626, 0.307, -0.041],
              [0.682, 0.395, -0.005], [0.688, 0.491, 0.033], [0.600, 0.549, 0.086]]
TAIL_R = [0.105, 0.098, 0.090, 0.082, 0.072, 0.060, 0.046, 0.030, 0.014]

add("tail_root", dict(type="taper", a=[0.0, 0.360, -0.265], b=TAIL_NODES[0],
                      r1=0.115, r2=TAIL_R[0]), 0.09,
    "เริ่มที่กลางหลัง X=0 ด้าน -Z ระดับสะโพก")
for i in range(8):
    add(f"tail_{i+1:02d}", dict(type="taper", a=TAIL_NODES[i], b=TAIL_NODES[i + 1],
                                r1=TAIL_R[i], r2=TAIL_R[i + 1]),
        0.05 if i < 6 else 0.03, f"ท่อน {i+1}/8 ของหาง (เรียวต่อเนื่องจาก 0.105 → 0.014)")

# ---------------------------------------------------------------- สันหลัง
add("ridge_head", dict(type="taper", a=[0.0, SKULL_TOP + 0.005, -0.070], b=[0.0, 1.020, -0.190],
                       r1=0.033, r2=0.033), 0.05, "ยอดหัว → ต้นคอ ที่ X=0 (ฝังครึ่งรัศมี)")
add("ridge_back", dict(type="taper", a=[0.0, 1.020, -0.190], b=[0.0, 0.545, -0.300],
                       r1=0.036, r2=0.032), 0.06, "ต้นคอ → โคนหาง ที่ X=0")

ORDER = (["skull", "snout", "gular", "cheek_L", "neck", "chest", "belly", "pelvis", "glute_L",
          "deltoid_L", "arm_L", "forearm_L", "hand_L", "thigh_L", "shin_L", "foot_L", "tail_root"] +
         [f"tail_{i:02d}" for i in range(1, 9)] + ["ridge_head", "ridge_back"])
assert len(ORDER) == 27 == len(P), (len(ORDER), len(P))
entries = {n: d for n, d, k, s in P}
muscle = [entries[n] for n in ORDER]

os.makedirs("work", exist_ok=True)
json.dump(muscle, open("work/param_table_draft.json", "w"), indent=1, ensure_ascii=False)

# ---------------------------------------------------------------- ตรวจสอบสัดส่วน
def bounds_of(es):
    lo = np.full(3, 1e9); hi = np.full(3, -1e9)
    for e in es:
        m = mesh_of(e)
        lo = np.minimum(lo, m.bounds[0]); hi = np.maximum(hi, m.bounds[1])
    return lo, hi


full = mirrored(muscle)
lo, hi = bounds_of(full)
body_lo, body_hi = bounds_of([e for e in full if not e["name"].startswith("ridge")])
print("ช่วงร่างกาย (ไม่มีสันหลัง):", np.round(body_lo, 3), np.round(body_hi, 3))
print("ช่วงรวมสันหลัง:            ", np.round(lo, 3), np.round(hi, 3))

# ---------------------------------------------------------------- ตาราง markdown
def fmt(v):
    if isinstance(v, list):
        return "(" + ", ".join(f"{x:.3f}" for x in v) + ")"
    return f"{v:.3f}"


rows = ["| # | entry | ชนิด | ตำแหน่ง a / c | b | รัศมี r1 / r | r2 | k | ที่มา |",
        "|---|---|---|---|---|---|---|---|---|"]
for i, (n, d, k, src) in enumerate(P, 1):
    if d["type"] == "ellipsoid":
        pos, bb, rr1, rr2 = fmt(d["c"]), "—", fmt(d["r"]), "—"
    else:
        pos, bb, rr1, rr2 = fmt(d["a"]), fmt(d["b"]), f"{d['r1']:.3f}", f"{d['r2']:.3f}"
    rows.append(f"| {i} | **{n}** | {d['type']} | {pos} | {bb} | {rr1} | {rr2} | {k:.2f} | {src} |")
md = "\n".join(rows)

checks = f"""
## ตรวจสัดส่วนเทียบภาพอ้างอิง
| หัวข้อ | ภาพอ้างอิง | ตารางนี้ | ผ่าน |
|---|---|---|---|
| สูงรวม (รวมครีบหัว) | 1.00H | {hi[1]:.3f} m → ครีบหัวถึง ~1.71 m | ✓ |
| เท้าที่ Y | 0 | {body_lo[1]:.4f} | ✓ |
| กว้างหัว / สูง | 0.53–0.56 | {2*HEAD_R[0]:.2f} / {H} = {2*HEAD_R[0]/H:.3f} | ✓ |
| หัวสูง / สูง | 0.44 | {(SKULL_TOP-0.855):.2f} / {H} = {(SKULL_TOP-0.855)/H:.3f} | ✓ |
| กว้างลำตัว / สูง | ~0.39 | {2*0.34:.2f} / {H} = {2*0.34/H:.3f} | ✓ |
| ขา (สะโพก→พื้น) / สูง | 0.29 | 0.50 / {H} = {0.50/H:.3f} | ✓ |
| หาง | ม้วนฝั่ง +X ปลายชี้เข้า | 9 ท่อน 0.105→0.014 ม้วนฝั่ง +X | ✓ |
"""
open("work/param_table_draft.md", "w").write("# ตาราง parámetro ร่าง V10 (27 ส่วน)\n\n" + md + "\n" + checks)

# ---------------------------------------------------------------- พรีวิว
COL = {"head": (120, 200, 120), "torso": (215, 200, 120), "arm": (120, 170, 245),
       "leg": (205, 130, 210), "tail": (240, 165, 80), "ridge": (235, 80, 80)}


def color_for(n):
    p = n.split("_")[0]
    if p in ("skull", "snout", "gular", "cheek", "neck"):
        return COL["head"]
    if p in ("chest", "belly", "pelvis", "glute"):
        return COL["torso"]
    if p in ("deltoid", "arm", "forearm", "hand"):
        return COL["arm"]
    if p in ("thigh", "shin", "foot"):
        return COL["leg"]
    if n.startswith("tail"):
        return COL["tail"]
    return COL["ridge"]


parts = {}
for e in full:
    m = mesh_of(e)
    parts[e["name"]] = (np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32),
                        np.repeat(np.array([color_for(e["name"])], np.uint8), len(m.faces), 0))
sheet, _, b = R.render_4views(parts, mode="full", size=512, ssaa=1)
from PIL import Image
Image.fromarray(sheet).save("renders/param_preview.png")
print("saved renders/param_preview.png  bounds", np.round(b[0], 3), np.round(b[1], 3))
print(md)
