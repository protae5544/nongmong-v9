"""make_muscle_map.py — Prompt 1 (v2): สร้าง group_assignment.json + muscle_map.json + วัด IoU

หลักการ fit (แก้จาก v1 ที่ดึงจุดข้ามฝั่ง):
  * หัว (skull/snout/gular/cheek)  : fit จาก shell ที่ระบุได้ชัด (c00+c05, c04, c06, c12)
  * ลำตัว (chest/belly/pelvis/glute): แบ่งช่วง Y ของ point cloud ลำตัว (|X|<0.30, ตัดหาง/ของถือ)
  * แขน/ขา                          : ใช้ landmark ของ ball-chain ที่อ่านจากภาพย่อเป็นจุดปลาย
                                       แล้ววัดรัศมีจากผิวจริง (p95 ระยะตั้งฉาก) ที่ปลายทั้งสอง
  * หาง                              : dijkstra บนผิว → เส้นกลาง → spline smooth → 9 node
                                       + บังคับรัศมีให้เรียว monotonically
  * ridge                           : แนวสันหลัง X=0 ฝังครึ่งรัศมี
  * mirror _L → _R ด้วยการกลับค่า X (ทำใน build_sdf.py)
ผลลัพธ์: group_assignment.json, muscle_map.json, work/muscle_map_report.txt,
         renders/muscle_map_preview.png, work/iou_report.json
"""
import json, os, sys
import numpy as np
import trimesh
import psutil
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.interpolate import splprep, splev

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_audit as R

GLB = "SK_NongMong_V9_fin.glb"
P95 = 95.0
os.makedirs("work", exist_ok=True)


def rss():
    return psutil.Process().memory_info().rss / 1e6


# ---------------------------------------------------------------- โหลด prim3
scene = trimesh.load(GLB, process=False)
G = scene.geometry["Mesh0_3"]
Tw = scene.graph.get("Node2_4", scene.graph.base_frame)[0]
V3 = np.asarray(trimesh.transform_points(np.asarray(G.vertices, np.float64), Tw), np.float32)
F3 = np.asarray(G.faces, np.int64)
m = trimesh.Trimesh(V3, F3, process=False)
m.merge_vertices()
m.update_faces(m.nondegenerate_faces())
comps = sorted(m.split(only_watertight=False), key=lambda p: -len(p.faces))
print(f"prim3 shells={len(comps)}  RSS={rss():.0f}MB")

TAIL_I = 1                     # shell ของหาง (จาก thumbnails page1)
tail_comp = comps[TAIL_I]
Vt = np.asarray(tail_comp.vertices, np.float32)

# point cloud กาย (ตัดหางออก) — ใช้ทุก shell ยกเว้นหาง
body_pts = np.vstack([np.asarray(c.vertices, np.float32) for i, c in enumerate(comps) if i != TAIL_I])


# ---------------------------------------------------------------- fit helpers
def fit_ellipsoid(Pts, nsig=2.15, shrink=0.97):
    """ellipsoid แกนขนาน XYZ แบบทน outlier: r = nsig*std ต่อแกน, ตัดจุดไกล 3 รอบ"""
    P = np.asarray(Pts, float)
    c, r = P.mean(0), nsig * P.std(0)
    for _ in range(3):
        keep = np.all(np.abs(P - c) <= 1.7 * np.maximum(r, 1e-4), axis=1)
        if keep.sum() < 30 or keep.all():
            break
        P = P[keep]
        c, r = P.mean(0), nsig * P.std(0)
    r = np.maximum(r * shrink, 0.004)
    return dict(type="ellipsoid", c=np.round(c, 4).tolist(), r=np.round(r, 4).tolist())


def fit_band(Pts, ylo, yhi, pad=1.05):
    """ellipsoid สำหรับช่วง Y ของลำตัว: r_y = ครึ่งช่วง (ให้ต่อกันสนิท), r_x/r_z = p85"""
    sel = Pts[(Pts[:, 1] >= ylo) & (Pts[:, 1] < yhi)]
    cx = float(np.median(sel[:, 0])); cz = float(np.median(sel[:, 2]))
    rx = float(np.percentile(np.abs(sel[:, 0] - cx), 88))
    rz = float(np.percentile(np.abs(sel[:, 2] - cz), 88))
    return dict(type="ellipsoid",
                c=[round(cx, 4), round((ylo + yhi) / 2, 4), round(cz, 4)],
                r=[round(max(rx, 0.02), 4), round((yhi - ylo) / 2 * pad, 4), round(max(rz, 0.02), 4)])


def local_radius(Pts, a, b, frac=0.40):
    """p85 ระยะตั้งฉากกับแกน a→b ที่ปลายสองข้าง (trim จุดที่ไกลผิดปกติออกก่อน)"""
    a = np.asarray(a, float); b = np.asarray(b, float)
    u = b - a
    L = float(np.linalg.norm(u))
    u = u / L
    rel = Pts - a
    t = rel @ u
    perp = np.linalg.norm(rel - np.outer(t, u), axis=1)

    def rad(mask):
        v = perp[mask]
        if v.size < 10:
            v = perp
        if v.size < 10:
            return 0.02
        for _ in range(2):
            lim = 1.6 * np.median(v)
            vv = v[v <= lim]
            if vv.size < 10:
                break
            v = vv
        return float(np.percentile(v, 85))

    sa = (t >= -0.03) & (t <= frac * L)
    sb = (t >= (1 - frac) * L) & (t <= L + 0.03)
    return max(rad(sa), 0.005), max(rad(sb), 0.005), L


def taper_from_ends(a, b, Pts, k=0.06):
    r1, r2, L = local_radius(Pts, a, b)
    return dict(type="taper", a=np.round(a, 4).tolist(), b=np.round(b, 4).tolist(),
                r1=round(r1, 4), r2=round(r2, 4)), k


entries, report = {}, []


def add(name, params, k, src):
    e = dict(name=name); e.update(params); e["k"] = float(k)
    entries[name] = e
    report.append((name, params.get("type"), src, json.dumps(
        {kk: vv for kk, vv in params.items() if kk != "type"}, ensure_ascii=False)))


# ------------------------------------------------------- sphere ของ ball-chain
def sphere_of(i):
    """คืน (center, radius) ของ shell ที่เป็นทรงกลม (ball-chain ของโมเดลเดิม)"""
    P = np.asarray(comps[i].vertices, np.float32)
    c = P.mean(0)
    d = np.linalg.norm(P - c, axis=1)
    return c, float(np.percentile(d, 96))


SPHERE = {i: sphere_of(i) for i in (34, 35, 20, 18, 40, 48, 14, 13)}
print("ball-chain spheres:", {k: (np.round(v[0], 3).tolist(), round(v[1], 3)) for k, v in SPHERE.items()})

# ------------------------------------------------------------------- หัว/คอ
skull_pts = np.vstack([np.asarray(comps[0].vertices, np.float32),
                       np.asarray(comps[5].vertices, np.float32)])
add("skull", fit_ellipsoid(skull_pts, 2.05), 0.07, "c00+c05 กะโหลก")
snout_pts = body_pts[(body_pts[:, 1] > 0.88) & (body_pts[:, 1] < 1.08) & (body_pts[:, 2] > 0.10)
                     & (np.abs(body_pts[:, 0]) < 0.36)]
add("snout", fit_ellipsoid(snout_pts, 1.95), 0.06, "ส่วนหน้ายื่น z>0.10")
gular_pts = body_pts[(body_pts[:, 1] > 0.84) & (body_pts[:, 1] < 1.00) & (body_pts[:, 2] > 0.02)
                     & (body_pts[:, 2] < 0.28) & (np.abs(body_pts[:, 0]) < 0.28)]
add("gular", fit_ellipsoid(gular_pts, 1.95), 0.09, "ใต้คาง (y 0.84-1.00, z 0.02-0.28)")
add("cheek_L", fit_ellipsoid(np.asarray(comps[12].vertices, np.float32), 2.0), 0.06, "c12 แก้ม +X")
add("neck", dict(type="taper", a=[0.0, 0.80, -0.03], b=[0.0, 1.00, -0.02], r1=0.14, r2=0.16),
    0.09, "ช่วงคอ (กำหนดจากสัดส่วนจริง: ใต้กะโหลก y0.80 → อกบน y1.00)")

# ------------------------------------------------------------------- ลำตัว
trunk = body_pts[(np.abs(body_pts[:, 0]) < 0.30) & (body_pts[:, 1] > 0.34) & (body_pts[:, 1] < 1.02)
                 & (body_pts[:, 2] > -0.34) & (body_pts[:, 2] < 0.34)]
for name, lo, hi, k in [("chest", 0.80, 1.02, 0.09), ("belly", 0.58, 0.80, 0.09),
                        ("pelvis", 0.34, 0.58, 0.08)]:
    add(name, fit_band(trunk, lo, hi), k, f"ลำตัวช่วง Y {lo}-{hi}")
add("glute_L", fit_band(trunk[(trunk[:, 0] > 0.05) & (trunk[:, 2] < 0.0)], 0.34, 0.58), 0.07,
    "สะโพกหลัง +X")

# --------------------------------------------------------- แขน (+X) จาก ball-chain
(dc, dr) = SPHERE[34]
(ec, er) = SPHERE[35]
(hc, hr) = SPHERE[20]
add("deltoid_L", dict(type="ellipsoid", c=np.round(dc, 4).tolist(), r=[round(dr, 4)] * 3), 0.06,
    "sphere c34 (ไหล่ +X)")
add("arm_L", dict(type="taper", a=np.round(dc, 4).tolist(), b=np.round(ec, 4).tolist(),
                  r1=round(dr, 4), r2=round(er, 4)), 0.06, "ไหล่ c34 → ศอก c35")
add("forearm_L", dict(type="taper", a=np.round(ec, 4).tolist(), b=np.round(hc, 4).tolist(),
                      r1=round(er, 4), r2=round(hr, 4)), 0.05, "ศอก c35 → มือ c20")
add("hand_L", dict(type="ellipsoid", c=np.round(hc, 4).tolist(), r=[round(hr, 4)] * 3), 0.03,
    "sphere c20 (มือ +X)")

# ---------------------------------------------------------- ขา (+X) จาก ball-chain
(kc, kr) = SPHERE[18]
(ac, ar) = SPHERE[48]
(fc14, fr14) = SPHERE[14]
hip = np.array([0.170, 0.375, 0.020])
add("thigh_L", dict(type="taper", a=np.round(hip, 4).tolist(), b=np.round(kc, 4).tolist(),
                    r1=0.115, r2=round(kr, 4)), 0.07, "สะโพก → เข่า c18")
add("shin_L", dict(type="taper", a=np.round(kc, 4).tolist(), b=np.round(ac, 4).tolist(),
                   r1=round(kr, 4), r2=round(ar, 4)), 0.05, "เข่า c18 → ข้อเท้า c48")
add("foot_L", dict(type="ellipsoid", c=[round(float(fc14[0]), 4), 0.055, round(float(fc14[2]), 4)],
                   r=[round(fr14 * 0.95, 4), 0.055, round(fr14 * 1.10, 4)]), 0.04,
    "เท้า c14 (แบนติดพื้น Y=0)")

# -------------------------------------------------------------------- หาง
E = np.vstack([np.asarray(tail_comp.faces)[:, [0, 1]], np.asarray(tail_comp.faces)[:, [1, 2]],
               np.asarray(tail_comp.faces)[:, [2, 0]]])
el = np.linalg.norm(Vt[E[:, 0]] - Vt[E[:, 1]], axis=1)
nv = len(Vt)
Wg = coo_matrix((el, (E[:, 0], E[:, 1])), shape=(nv, nv)).tocsr()
root = int(np.argmin(np.abs(Vt[:, 0]) * 4 + np.abs(Vt[:, 1] - 0.30)))
dist = dijkstra(Wg, directed=False, indices=root)
dist = np.nan_to_num(dist, posinf=0.0)
dmax = dist.max()
nb = 60
bins = np.linspace(0.0, dmax, nb)
idx = np.clip(np.digitize(dist, bins) - 1, 0, nb - 1)
pts, rad = [], []
for b in range(nb):
    sel = idx == b
    if sel.sum() < 8:
        continue
    Q = Vt[sel]
    c = Q.mean(0)
    if len(Q) > 30:
        w, vec = np.linalg.eigh(np.cov((Q - c).T))
        ax = vec[:, np.argmax(w)]
        proj = (Q - c) @ ax
        perp = np.linalg.norm((Q - c) - np.outer(proj, ax), axis=1)
        rr = float(np.percentile(perp, 90))
    else:
        rr = float(np.percentile(np.linalg.norm(Q - c, axis=1), P95))
    pts.append(c)
    rad.append(rr)
pts = np.array(pts); rad = np.array(rad)

# spline smooth เส้นกลาง (ลด noise ปลายหาง)
k = 3
tck, _ = splprep([pts[:, 0], pts[:, 1], pts[:, 2]], s=0.02, k=k)
uu = np.linspace(0, 1, 400)
sm = np.stack(splev(uu, tck), 1)
# arc length ของเส้นที่ smooth แล้ว
d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(sm, axis=0), axis=1))]
# รัศมีจาก bin เดิม map ตามสัดส่วนความยาว
uu_pts = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
uu_pts = uu_pts / uu_pts[-1] * uu[-1]
rad_s = np.interp(uu, uu_pts, rad)
# บังคับให้เรียว monotonically จากโคน → ปลาย (กันการพองตัวตอนหางขดชนกัน)
rad_s = np.minimum.accumulate(rad_s)[::-1][::-1]
rad_s = np.minimum.accumulate(rad_s)
ker = np.ones(9) / 9
rad_s = np.convolve(rad_s, ker, mode="same")
rad_s[:9] = rad_s[9]; rad_s[-9:] = rad_s[-10]
rad_s = np.clip(rad_s, 0.008, 0.095)

from scipy.spatial import cKDTree
_tree = cKDTree(sm)
_dv, _iv = _tree.query(Vt)
_n = len(sm)
_rb = []
for i in range(_n):
    sel = np.abs(_iv - i) <= max(3, _n // 60)
    _rb.append(float(np.percentile(_dv[sel], 80)) if sel.sum() >= 8 else np.nan)
_rb = np.array(_rb)
good = np.isfinite(_rb)
_rb = np.interp(np.arange(_n), np.nonzero(good)[0], _rb[good])
_rb = np.convolve(_rb, np.ones(15) / 15, mode="same")
_rb[:15] = _rb[15]; _rb[-15:] = _rb[-16]
rad_s = np.clip(_rb, 0.008, 0.11)

ts = np.linspace(d[0], d[-1] * 0.985, 9)
nodes = np.stack([np.interp(ts, d, sm[:, i]) for i in range(3)], 1)
rads = np.interp(ts, d, rad_s)


def _fix_kink(nodes, rads):
    """ตัดโหนดปลายที่ทำมุมหักกลับ (>100°) ออก แล้วเชื่อมใหม่ให้เรียบ"""
    nodes, rads = nodes.copy(), rads.copy()
    for _ in range(4):
        v1 = nodes[-2] - nodes[-3]
        v2 = nodes[-1] - nodes[-2]
        c = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-9)
        if np.degrees(np.arccos(np.clip(c, -1, 1))) < 100:
            break
        nodes = np.vstack([nodes[:-2], (nodes[-2] + nodes[-1]) / 2])
        rads = np.r_[rads[:-2], (rads[-2] + rads[-1]) / 2]
    return nodes, rads


nodes, rads = _fix_kink(nodes, rads)
if len(nodes) != 9:      # resample ให้เหลือ 9 node ตามความยาวจริง
    dd = np.r_[0, np.cumsum(np.linalg.norm(np.diff(nodes, axis=0), axis=1))]
    tn = np.linspace(0, dd[-1], 9)
    nodes = np.stack([np.interp(tn, dd, nodes[:, i]) for i in range(3)], 1)
    rads = np.interp(tn, dd, rads)
    rads = np.minimum.accumulate(rads)
rads = np.minimum.accumulate(rads)
print("tail nodes:", np.round(nodes, 3).tolist())
print("tail radii:", np.round(rads, 3).tolist())

root_a = np.array([0.0, 0.46, -0.26])
add("tail_root", dict(type="taper", a=np.round(root_a, 4).tolist(), b=np.round(nodes[0], 4).tolist(),
                      r1=0.085, r2=round(float(rads[0]), 4)), 0.09, "กลางหลังส่วนล่าง → โคนหาง")
for i in range(8):
    add(f"tail_{i+1:02d}", dict(type="taper", a=np.round(nodes[i], 4).tolist(),
                                b=np.round(nodes[i + 1], 4).tolist(),
                                r1=round(float(rads[i]), 4), r2=round(float(rads[i + 1]), 4)),
        0.05 if i < 6 else 0.03, f"หางท่อน {i+1}/8")

# ------------------------------------------------------------------ สันหลัง
sk = entries["skull"]
sk_top = np.array([0.0, sk["c"][1] + sk["r"][1] * 0.97, sk["c"][2] - 0.06])
neck_pt = np.array([0.0, 1.00, -0.13])
tailbase = np.array([0.0, 0.50, -0.27])
add("ridge_head", dict(type="taper", a=np.round(sk_top, 4).tolist(), b=np.round(neck_pt, 4).tolist(),
                       r1=0.035, r2=0.035), 0.05, "ยอดหัว → ต้นคอ X=0")
add("ridge_back", dict(type="taper", a=np.round(neck_pt, 4).tolist(), b=np.round(tailbase, 4).tolist(),
                       r1=0.038, r2=0.032), 0.06, "ต้นคอ → โคนหาง X=0")

ORDER = (["skull", "snout", "gular", "cheek_L", "neck", "chest", "belly", "pelvis", "glute_L",
          "deltoid_L", "arm_L", "forearm_L", "hand_L", "thigh_L", "shin_L", "foot_L", "tail_root"] +
         [f"tail_{i:02d}" for i in range(1, 9)] + ["ridge_head", "ridge_back"])
assert len(ORDER) == 27 and all(n in entries for n in ORDER)
muscle_map = [entries[n] for n in ORDER]
json.dump(muscle_map, open("muscle_map.json", "w"), indent=1, ensure_ascii=False)

# ------------------------------------------------------- group_assignment.json
GROUPS = {
    "skull": [0, 5], "snout": [4], "gular": [6], "cheek_L": [12], "cheek_R": [11],
    "deltoid_L": [34], "deltoid_R": [32], "arm_L": [35], "arm_R": [33],
    "forearm_L": [43, 44, 40], "forearm_R": [41, 42, 45], "hand_L": [20], "hand_R": [19],
    "shin_L": [18, 48, 37, 38], "shin_R": [17, 46, 47, 39], "foot_L": [14, 62, 66], "foot_R": [13, 63, 67],
    "tail": [1], "torso_upper": [2], "torso_lower": [3],
    "longyi_hem": [15], "waistband": [51, 52, 55], "sleeve": [54, 53],
    "collar": [24, 25, 36, 58, 59], "straps": [60, 61],
    "eye_L": [9], "eye_R": [8], "mouth": [16],
    "fin_head": [21, 23, 28], "ridge_old": [50, 49],
    "props": [10, 22, 29, 30, 31, 7], "bits": [56, 57, 64, 65, 68],
}
GROUP_OF = {}
for key, cl in GROUPS.items():
    grp = ("BODY" if key.split("_")[0] in
           ("skull", "snout", "gular", "cheek", "deltoid", "arm", "forearm", "hand", "shin",
            "foot", "tail", "torso", "eye_L") else
           "CLOTHES" if key.split("_")[0] in ("longyi", "waistband", "sleeve", "collar", "straps") else
           "FACE" if key in ("eye_L", "eye_R", "mouth") else
           "FINS" if key.startswith(("fin", "ridge_old")) else
           "PROPS" if key in ("props",) else "BODY")
    for c in cl:
        GROUP_OF[c] = (grp, key)
ga = dict(
    source=GLB,
    coordinate_system=dict(unit="m", up="+Y", front="+Z", back="-Z", symmetry="X=0",
                           height_m=1.712, feet_Y=0.0, node_scale="0.001 (Node0/Node1)"),
    prims={
        "prim0": dict(geom="Mesh0", role="DECAL_UNUSED", faces=1242),
        "prim1": dict(geom="Mesh0_1", role="DECAL_UNUSED", faces=370),
        "prim2": dict(geom="Mesh0_2", role="DECAL_UNUSED", faces=763),
        "prim3": dict(geom="Mesh0_3", role="BODY+CLOTHES+FACE+FINS+PROPS", shells=len(comps),
                      faces=38575),
        "prim4": dict(geom="Mesh0_4", role="PLATE_WAIST_UNUSED", faces=112),
        "prim5": dict(geom="Mesh0_5", role="DEGENERATE_UNUSED", faces=78),
        "prim6": dict(geom="Mesh0_6", role="FACE_EYES", faces=2688),
        "TailSpikes": dict(geom="TailSpikes", role="FINS_OLD", faces=48),
    },
    shells=[dict(comp=i, faces=int(len(comps[i].faces)), group=GROUP_OF.get(i, ("UNASSIGNED", "?"))[0],
                 part=GROUP_OF.get(i, ("UNASSIGNED", "?"))[1],
                 centroid=[round(float(x), 4) for x in comps[i].centroid]) for i in range(len(comps))],
)
json.dump(ga, open("group_assignment.json", "w"), indent=1, ensure_ascii=False)

with open("work/muscle_map_report.txt", "w") as f:
    f.write(f"{'entry':12s} {'type':9s} {'k':>5s}  source | params\n")
    for name, typ, src, par in report:
        f.write(f"{name:12s} {str(typ):9s} {entries[name]['k']:5.2f}  {src} | {par}\n")
print(f"เขียน muscle_map.json ({len(muscle_map)}), group_assignment.json, report  RSS={rss():.0f}MB")

# ------------------------------------------------------------ mesh พรีวิว + IoU
def ellipsoid_mesh(c, r, n=24, m_=16):
    u = np.linspace(0, np.pi, m_ + 1)
    v = np.linspace(0, 2 * np.pi, n, endpoint=False)
    U, Vv = np.meshgrid(u, v, indexing="ij")
    X = np.cos(U) * np.ones_like(Vv) * r[0]
    Y = np.sin(U) * np.cos(Vv) * r[1]
    Z = np.sin(U) * np.sin(Vv) * r[2]
    pts = np.stack([X, Y, Z], -1).reshape(-1, 3) + np.asarray(c)
    idx = np.arange((m_ + 1) * n).reshape(m_ + 1, n)
    faces = []
    for i in range(m_):
        for j in range(n):
            j2 = (j + 1) % n
            faces += [[idx[i, j], idx[i, j2], idx[i + 1, j2]], [idx[i, j], idx[i + 1, j2], idx[i + 1, j]]]
    return trimesh.Trimesh(pts, np.array(faces))


def taper_mesh(a, b, r1, r2, n=20):
    a, b = np.asarray(a, float), np.asarray(b, float)
    u = b - a
    L = np.linalg.norm(u)
    if L < 1e-6:
        return ellipsoid_mesh(a, [r1] * 3)
    u /= L
    t = np.array([0, 1.0, 0]) if abs(u[1]) < 0.9 else np.array([1.0, 0, 0])
    e1 = np.cross(u, t); e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
    va, vb = a + ring * r1, b + ring * r2
    verts = np.vstack([va, vb, [a], [b]])
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces += [[i, j, n + j], [i, n + j, n + i], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
    return trimesh.Trimesh(verts, np.array(faces))


def mirrored(lst):
    out = []
    for e in lst:
        out.append(e)
        if e["name"].endswith("_L"):
            r = json.loads(json.dumps(e)); r["name"] = e["name"][:-2] + "_R"
            for key in ("c", "a", "b"):
                if key in r:
                    r[key][0] = -r[key][0]
            out.append(r)
    return out


COL = {"head": (120, 200, 120), "torso": (210, 195, 120), "arm": (120, 170, 240),
       "leg": (200, 130, 200), "tail": (240, 160, 80), "ridge": (240, 90, 90)}


def color_for(n):
    if n.split("_")[0] in ("skull", "snout", "gular", "cheek", "neck"):
        return COL["head"]
    if n.split("_")[0] in ("chest", "belly", "pelvis", "glute"):
        return COL["torso"]
    if n.split("_")[0] in ("deltoid", "arm", "forearm", "hand"):
        return COL["arm"]
    if n.split("_")[0] in ("thigh", "shin", "foot"):
        return COL["leg"]
    if n.startswith("tail"):
        return COL["tail"]
    return COL["ridge"]


fit_parts = {}
for e in mirrored(muscle_map):
    mesh = (ellipsoid_mesh(e["c"], e["r"]) if e["type"] == "ellipsoid"
            else taper_mesh(e["a"], e["b"], e["r1"], e["r2"]))
    fit_parts[e["name"]] = (np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.int32),
                            np.repeat(np.array([color_for(e["name"])], np.uint8), len(mesh.faces), 0))

# IoU: เทียบ mask ของทรงที่ fit กับ mask ของโมเดลเดิม (prim3+prim6 = ผิว+ตา, ไม่รวมครีบเดิม)
orig_parts = R.load_parts(GLB)
ref_parts = {k: orig_parts[k] for k in ("Mesh0_3", "Mesh0_6")}
_, tiles_fit, _ = R.render_4views(fit_parts, mode="full", size=512, ssaa=1, verbose=False)
_, tiles_ref, _ = R.render_4views(ref_parts, mode="mask", size=512, ssaa=1, verbose=False)
iou = {}
for (n1, im1), (n2, im2) in zip(tiles_fit, tiles_ref):
    a = (im1 != R.BG).any(2)
    b = (im2 != R.BG).any(2)
    inter = (a & b).sum(); uni = (a | b).sum()
    iou[n1] = dict(iou=round(float(inter / max(uni, 1)), 4), fit_px=int(a.sum()), ref_px=int(b.sum()))
json.dump(iou, open("work/iou_report.json", "w"), indent=1)
print("IoU (fit vs โมเดลเดิม):", json.dumps(iou))

from PIL import Image
sheet, _, b = R.render_4views(fit_parts, mode="full", size=512, ssaa=1, verbose=False)
Image.fromarray(sheet).save("renders/muscle_map_preview.png")
# ภาพซ้อน: ทรง fit (แดง) ทับเงาโมเดลเดิม (เทา)
over = []
for (n, tf), (_, tr) in zip(tiles_fit, tiles_ref):
    base = np.array(tr, copy=True)
    red = (tf != R.BG).any(2) & (tf.sum(2) > 0)
    cmp_ = base.copy()
    cmp_[red] = (cmp_[red].astype(np.int16) * 0.45).astype(np.uint8)
    cmp_[red, 0] = np.clip(cmp_[red, 0].astype(np.int16) + 150, 0, 255)
    over.append((n, cmp_))
sheet2 = np.full((512 * 2 + 8, 512 * 2 + 8, 3), 255, np.uint8)
for i, (n, im) in enumerate(over):
    r_, c_ = divmod(i, 2)
    sheet2[r_ * 520:r_ * 520 + 512, c_ * 520:c_ * 520 + 512] = im
Image.fromarray(sheet2).save("renders/muscle_map_overlay.png")
print("saved renders/muscle_map_preview.png, renders/muscle_map_overlay.png  bounds",
      np.round(b[0], 3), np.round(b[1], 3), f"RSS={rss():.0f}MB")
