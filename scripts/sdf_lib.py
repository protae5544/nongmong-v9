"""sdf_lib.py — ฟังก์ชัน signed distance สำหรับ ellipsoid / taper + smooth union
ใช้ float32 ตลอด (กฎ RAM) และประเมินแบบ chunk เพื่อคุมหน่วยความจำ
"""
import numpy as np

F = np.float32


def sd_ellipsoid(p, c, r):
    q = (p - np.asarray(c, F)) / np.asarray(r, F)
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / np.asarray(r, F), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def sd_taper(p, a, b, r1, r2):
    a = np.asarray(a, F); b = np.asarray(b, F)
    ba = b - a
    denom = float(ba @ ba)
    if denom < 1e-12:
        return np.linalg.norm(p - a, axis=-1) - float(r1)
    h = np.clip(((p - a) @ ba) / denom, 0.0, 1.0)
    d = np.linalg.norm(p - a - h[..., None] * ba, axis=-1)
    return d - (float(r1) + (float(r2) - float(r1)) * h)

def sd_torus(p, c, R, r, axis="Z"):
    """ระยะถึงวงแหวน (torus) แกน axis"""
    q = p - np.asarray(c, dtype=F)
    i, j, k = {"Z": (0, 1, 2), "Y": (0, 2, 1), "X": (1, 2, 0)}[axis]
    a = np.sqrt(q[..., i] ** 2 + q[..., j] ** 2) - float(R)
    return np.sqrt(a * a + q[..., k] ** 2) - float(r)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / float(k), 0.0, 1.0)
    return b * (1 - h) + a * h - float(k) * h * (1 - h)


def smax(a, b, k):
    """smooth max (ใช้ทำ smooth subtraction)"""
    k = float(k)
    if k <= 0:
        return np.maximum(a, b)
    h = np.clip(0.5 - 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h + k * h * (1 - h)


def ssub(a, b, k):
    """smooth subtraction: ลบ b ออกจาก a"""
    return smax(a, -b, k)


def sdf_part(P, m):
    t = m["type"]
    if t == "ellipsoid":
        return sd_ellipsoid(P, m["c"], m["r"])
    if t == "torus":
        return sd_torus(P, m["c"], m["R"], m["r"], m.get("axis", "Z"))
    return sd_taper(P, m["a"], m["b"], m["r1"], m["r2"])


def sdf_all(P, parts, k_default=0.06, use_k=True):
    """smooth union ของทุก part (P: (...,3) float32)"""
    ds = np.full(P.shape[:-1], 1e3, F)
    for m in parts:
        d = sdf_part(P, m).astype(F)
        if m.get("op") == "sub":
            ds = ssub(ds, d, m.get("k", k_default)) if use_k else np.maximum(ds, -d)
        else:
            ds = smin(ds, d, m.get("k", k_default)) if use_k else np.minimum(ds, d)
    return ds


def mirror_parts(parts):
    """กลับค่า X ของ entry ที่ลงท้าย _L"""
    out = []
    for m in parts:
        out.append(m)
        if m["name"].endswith("_L"):
            r = dict(m)
            r["name"] = m["name"][:-2] + "_R"
            for key in ("c", "a", "b"):
                if key in r:
                    r[key] = [-r[key][0]] + list(r[key][1:])
            out.append(r)
    return out
