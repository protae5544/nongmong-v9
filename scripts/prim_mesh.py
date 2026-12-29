"""prim_mesh.py — แปลง ellipsoid/taper (parámetro) เป็น mesh สำหรับพรีวิว
ใช้ร่วมกันระหว่าง param_table.py และ build_sdf.py (ตรวจทรงก่อนหลอม SDF)
"""
import json
import numpy as np
import trimesh


def ellipsoid_mesh(c, r, n=40, mrows=26):
    u = np.linspace(0, np.pi, mrows + 1)
    v = np.linspace(0, 2 * np.pi, n, endpoint=False)
    U, Vv = np.meshgrid(u, v, indexing="ij")
    X = (np.cos(U) * r[0]) * np.ones_like(Vv)
    Y = (np.sin(U) * np.cos(Vv)) * r[1]
    Z = (np.sin(U) * np.sin(Vv)) * r[2]
    pts = np.stack([X, Y, Z], -1).reshape(-1, 3) + np.asarray(c, float)
    idx = np.arange((mrows + 1) * n).reshape(mrows + 1, n)
    faces = []
    for i in range(mrows):
        for j in range(n):
            j2 = (j + 1) % n
            faces += [[idx[i, j], idx[i + 1, j2], idx[i, j2]],
                      [idx[i, j], idx[i + 1, j], idx[i + 1, j2]]]
    return trimesh.Trimesh(pts, np.array(faces))   # process=True จะ merge vertex ที่ขั้วเอง


def taper_mesh(a, b, r1, r2, n=36, caps=True):
    a, b = np.asarray(a, float), np.asarray(b, float)
    u = b - a
    L = np.linalg.norm(u)
    if L < 1e-9:
        return ellipsoid_mesh(a, [r1] * 3)
    u /= L
    t = np.array([0.0, 1.0, 0.0]) if abs(u[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(u, t)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
    va, vb = a + ring * r1, b + ring * r2
    verts = np.vstack([va, vb])
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces += [[i, j, n + j], [i, n + j, n + i]]
    if caps:
        ia = len(verts); ib = ia + 1
        verts = np.vstack([verts, a[None, :], b[None, :]])
        for i in range(n):
            j = (i + 1) % n
            faces += [[ia, j, i], [ib, n + i, n + j]]
    return trimesh.Trimesh(verts, np.array(faces))


def torus_mesh(c, R, r, axis="Z", n=48, m=14):
    c = np.asarray(c, float)
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ph = np.linspace(0, 2 * np.pi, m, endpoint=False)
    T, P_ = np.meshgrid(th, ph, indexing="ij")
    rr = R + r * np.cos(P_)
    x = rr * np.cos(T); y = rr * np.sin(T); z = r * np.sin(P_)
    pts = np.stack([x, y, z], -1).reshape(-1, 3)
    if axis == "X":
        pts = pts[:, [2, 0, 1]]
    elif axis == "Y":
        pts = pts[:, [0, 2, 1]]
    pts = pts + c
    idx = np.arange(n * m).reshape(n, m)
    faces = []
    for i in range(n):
        i2 = (i + 1) % n
        for j in range(m):
            j2 = (j + 1) % m
            faces += [[idx[i, j], idx[i2, j], idx[i2, j2]], [idx[i, j], idx[i2, j2], idx[i, j2]]]
    return trimesh.Trimesh(pts, np.array(faces))


def mesh_of(entry):
    if entry["type"] == "ellipsoid":
        return ellipsoid_mesh(entry["c"], entry["r"])
    if entry["type"] == "torus":
        return torus_mesh(entry["c"], entry["R"], entry["r"], entry.get("axis", "Z"))
    return taper_mesh(entry["a"], entry["b"], entry["r1"], entry["r2"])


def mirrored(entries):
    """กลับค่า X ของ entry ที่ลงท้าย _L ให้เป็น _R"""
    out = []
    for e in entries:
        out.append(e)
        if e["name"].endswith("_L"):
            r = json.loads(json.dumps(e))
            r["name"] = e["name"][:-2] + "_R"
            for key in ("c", "a", "b"):
                if key in r:
                    r[key][0] = -r[key][0]
            out.append(r)
    return out
