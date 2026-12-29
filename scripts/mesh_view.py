"""mesh_view.py — ดู mesh จริง: wireframe hidden-line (ทดสอบความลึกกับ z-buffer) + สถิติ topology
ออกมาเป็น renders/NONGMONG_v10_mesh.png (4 ช่อง) และ work/NONGMONG_v10_mesh.obj
"""
import sys, time
import numpy as np
import trimesh
from PIL import Image as I2
sys.path.insert(0, "scripts")
import render_audit as R

GLB = "work/NONGMONG_v10_rigged.glb"
BG = np.array([247, 247, 249], np.uint8)
LINE = np.array([38, 38, 92], np.uint8)
SIZE = 760


def load(glb):
    sc = trimesh.load(glb, process=False)
    if not isinstance(sc, trimesh.Scene):
        return np.asarray(sc.vertices, float), np.asarray(sc.faces, np.int64)
    Vs, Fs, off = [], [], 0
    for g in sc.geometry.values():
        v = np.asarray(g.vertices, float); f = np.asarray(g.faces, np.int64)
        Vs.append(v); Fs.append(f + off); off += len(v)
    return np.vstack(Vs), np.vstack(Fs)


def edges_of(F):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e.sort(1)
    return np.unique(e, axis=0)


def stats(V, F):
    E = edges_of(F)
    # นับการใช้งานของแต่ละขอบ: ขอบที่ดีต้องถูกใช้ 2 หน้า
    e3 = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e3.sort(1)
    uniq, cnt = np.unique(e3, axis=0, return_counts=True)
    a = V[F[:, 0]]; b = V[F[:, 1]]; c = V[F[:, 2]]
    ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    lo, hi = V.min(0), V.max(0)
    s = {
        "V (vertices)": len(V), "F (faces)": len(F), "E (unique edges)": len(E),
        "edges ใช้ 1 หน้า (รู)": int((cnt == 1).sum()),
        "edges ใช้ >2 หน้า (non-manifold)": int((cnt > 2).sum()),
        "faces พื้นที่ ~0 (degenerate)": int((ar < 1e-10).sum()),
        "พื้นที่ผิวรวม (m²)": f"{ar.sum():.3f}",
        "สามเหลี่ยมเล็กสุด/ใหญ่สุด (mm²)": f"{ar.min()*1e6:.2f} / {ar.max()*1e6:.1f}",
        "ขนาด X×Y×Z (m)": f"{hi[0]-lo[0]:.3f} × {hi[1]-lo[1]:.3f} × {hi[2]-lo[2]:.3f}",
        "ขอบเขต Y (เท้า→หัว)": f"{lo[1]:.4f} → {hi[1]:.4f}",
    }
    return s, E, ar


def project(V, view_dir, center, half, W, H):
    right, up, fwd = R.basis_for(np.asarray(view_dir, float))
    rel = V - center
    sx = ((rel @ right) / half * 0.5 + 0.5) * (W - 1)
    sy = (0.5 - (rel @ up) / half * 0.5) * (H - 1)
    return sx, sy, rel @ fwd


def wire(V, F, E, view_dir, center, half, W, H, nsamp=9, tol=0.010, col=None, zbuf_in=None, shade_img=None):
    sx, sy, sz = project(V, view_dir, center, half, W, H)
    if zbuf_in is not None:
        img = zbuf_in[1].copy(); zbuf = zbuf_in[0]
    elif shade_img is None:
        img = np.zeros((H, W, 3), np.uint8); img[:] = BG
        zbuf = np.full((H, W), np.inf, np.float32)
        R.rasterize(np.stack([sx[F], sy[F], sz[F]], -1)[:, :, :2].astype(np.float32),
                    np.stack([sx[F], sy[F], sz[F]], -1)[:, :, 2].astype(np.float32),
                    np.full((len(F), 3), 235, np.uint8), W, H, img, zbuf)
    else:
        img = shade_img.copy()
        _, _, _ = None, None, None
        zbuf = np.full((H, W), np.inf, np.float32)
        R.rasterize(np.stack([sx[F], sy[F], sz[F]], -1)[:, :, :2].astype(np.float32),
                    np.stack([sx[F], sy[F], sz[F]], -1)[:, :, 2].astype(np.float32),
                    np.full((len(F), 3), 235, np.uint8), W, H, img, zbuf)
    t = np.linspace(0.0, 1.0, nsamp, dtype=np.float32)[None, :]
    flat = img.reshape(-1, 3)
    CH = 120_000
    for s in range(0, len(E), CH):
        e = E[s:s + CH]
        a = e[:, 0]; b = e[:, 1]
        X = sx[a][:, None] * (1 - t) + sx[b][:, None] * t
        Y = sy[a][:, None] * (1 - t) + sy[b][:, None] * t
        Z = sz[a][:, None] * (1 - t) + sz[b][:, None] * t
        xi = np.rint(X).astype(np.int32); yi = np.rint(Y).astype(np.int32)
        ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
        xi = xi[ok]; yi = yi[ok]; Z = Z[ok]
        idx = yi * W + xi
        vis = Z <= zbuf.reshape(-1)[idx] + tol
        flat[idx[vis]] = LINE if col is None else col
    return img.reshape(H, W, 3)


def cluster_decimate(V, F, cell=0.012):
    key = np.floor((V - V.min(0)) / cell).astype(np.int64)
    uk, inv = np.unique(key, axis=0, return_inverse=True)
    Vc = np.zeros((len(uk), 3), float)
    for a in range(3):
        Vc[:, a] = np.bincount(inv, weights=V[:, a], minlength=len(uk))
    Vc /= np.bincount(inv, minlength=len(uk))[:, None]
    Fc = inv[F]
    Fc = Fc[(Fc[:, 0] != Fc[:, 1]) & (Fc[:, 1] != Fc[:, 2]) & (Fc[:, 2] != Fc[:, 0])]
    Fc = np.unique(np.sort(Fc, 1), axis=0)
    return Vc, Fc


def main():
    t0 = time.time()
    V, F = load(GLB)
    s, E, ar = stats(V, F)
    print(f"[mesh] V={len(V)} F={len(F)} E={len(E)}")
    for k, v in s.items():
        print(f"   {k:34s}: {v}")

    centre = (V.min(0) + V.max(0)) / 2.0
    half = 1.02
    W = H = SIZE

    def clay(vd, c, h, W=W, H=H, col=(203, 208, 218)):
        sx, sy, sz = project(V, vd, c, h, W, H)
        img = np.zeros((H, W, 3), np.uint8); img[:] = np.array([250, 250, 252], np.uint8)
        zbuf = np.full((H, W), np.inf, np.float32)
        tri = np.stack([sx[F], sy[F], sz[F]], -1).astype(np.float32)
        R.rasterize(tri[:, :, :2], tri[:, :, 2], np.full((len(F), 3), col, np.uint8), W, H, img, zbuf)
        return img, zbuf

    # 1) เต็มตัว — wireframe ลดรูป (เห็นโครงชัด)
    tiles = []
    Vc, Fc = cluster_decimate(V, F, 0.014)
    Ec = edges_of(Fc)
    print(f"[mesh] decimate: F {len(F)} → {len(Fc)}  E={len(Ec)}")
    sx, sy, sz = project(Vc, [0.15, 0.12, 1], centre, half, W, H)
    img = np.zeros((H, W, 3), np.uint8); img[:] = np.array([252, 252, 253], np.uint8)
    zbuf = np.full((H, W), np.inf, np.float32)
    tri = np.stack([sx[Fc], sy[Fc], sz[Fc]], -1).astype(np.float32)
    R.rasterize(tri[:, :, :2], tri[:, :, 2], np.full((len(Fc), 3), 240, np.uint8), W, H, img, zbuf)
    tiles.append(wire(Vc, Fc, Ec, [0.15, 0.12, 1], centre, half, W, H, nsamp=7, tol=0.010))

    # 2) เต็มตัว heatmap ความหนาแน่น mesh (面積สามเหลี่ยม)
    sx, sy, sz = project(V, [0.15, 0.12, 1], centre, half, W, H)
    la = np.log(np.maximum(ar, 1e-9))
    t = (la - np.percentile(la, 2)) / (np.percentile(la, 98) - np.percentile(la, 2) + 1e-9)
    t = np.clip(t, 0, 1)[:, None]
    # น้ำเงิน = สามเหลี่ยมใหญ่ (หยาบ) → แดง = เล็ก (ละเอียด)
    C = (np.stack([255 - 200 * t[:, 0], 90 + 120 * (1 - np.abs(t[:, 0] - 0.5) * 2), 40 + 200 * t[:, 0]], 1))
    img = np.zeros((H, W, 3), np.uint8); img[:] = np.array([250, 250, 252], np.uint8)
    zbuf = np.full((H, W), np.inf, np.float32)
    tri = np.stack([sx[F], sy[F], sz[F]], -1).astype(np.float32)
    R.rasterize(tri[:, :, :2], tri[:, :, 2], np.clip(C, 0, 255).astype(np.uint8), W, H, img, zbuf)
    tiles.append(img)

    # 3-4) close-up หน้า ที่ความละเอียดจริง
    _e3 = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); _e3.sort(1)
    _u, _c = np.unique(_e3, axis=0, return_counts=True)
    BND_ALL = _u[_c == 1]
    patches = [("ดวงตา (มองจากด้านข้าง +X) — ขอบแดง = ขอบเปิด 72 เส้น", np.array([0.185, 1.398, 0.372]),
                0.150, [1.0, 0.10, 0.15], 0.270),
               ("มือ/นิ้ว (บริเวณ mesh ละเอียดสุด)", np.array([0.395, 0.715, 0.055]),
                0.105, [0.35, 0.20, 1.0], 0.150)]
    for _nm, hc, hs, vd, rmax in patches:
        d = np.linalg.norm(V - hc, axis=1) < rmax
        Fh = F[np.all(d[F], axis=1)]
        used, Fh2 = np.unique(Fh, return_inverse=True)
        Vh = V[used]
        Eh = edges_of(Fh2)
        sx, sy, sz = project(Vh, vd, hc, hs, W, H)
        img = np.zeros((H, W, 3), np.uint8); img[:] = np.array([250, 250, 252], np.uint8)
        zbuf = np.full((H, W), np.inf, np.float32)
        tri = np.stack([sx[Fh2], sy[Fh2], sz[Fh2]], -1).astype(np.float32)
        R.rasterize(tri[:, :, :2], tri[:, :, 2], np.full((len(Fh2), 3), 252, np.uint8), W, H, img, zbuf)
        img = wire(Vh, Fh2, Eh, vd, hc, hs, W, H, nsamp=20, tol=0.004)
        gset = np.zeros(len(V), bool); gset[used] = True
        bnd = BND_ALL[gset[BND_ALL[:, 0]] & gset[BND_ALL[:, 1]]]
        remap = -np.ones(len(V), np.int64); remap[used] = np.arange(len(used))
        bnd = remap[bnd] if len(bnd) else bnd
        if len(bnd):
            zb = np.full((W, H), np.inf, np.float32)
            sx2, sy2, sz2 = project(Vh, vd, hc, hs, W, H)
            R.rasterize(np.stack([sx2[Fh2], sy2[Fh2], sz2[Fh2]], -1)[:, :, :2].astype(np.float32),
                        np.stack([sx2[Fh2], sy2[Fh2], sz2[Fh2]], -1)[:, :, 2].astype(np.float32),
                        np.full((len(Fh2), 3), 252, np.uint8), W, H, img, zb)
            img = wire(Vh, Fh2, bnd, vd, hc, hs, W, H, nsamp=20, tol=0.004,
                       col=np.array([220, 30, 40], np.uint8), zbuf_in=(zb, img))
            print(f"   [{_nm}] ขอบเปิดในภาพ = {len(bnd)}")
        tiles.append(img)
        print(f"[mesh] close-up {_nm}: tris={len(Fh2)}")
    sheet = np.vstack([np.hstack(tiles[0:2]), np.hstack(tiles[2:4])])
    I2.fromarray(sheet).save("renders/NONGMONG_v10_mesh.png")
    print(f"[mesh] renders/NONGMONG_v10_mesh.png {sheet.shape}  {time.time()-t0:.1f}s")

    # แยกดูว่า "รู" อยู่ที่ไหน: body vs eyes
    sc = trimesh.load(GLB, process=False)
    if isinstance(sc, trimesh.Scene):
        for nm, g in sc.geometry.items():
            f = np.asarray(g.faces); v = np.asarray(g.vertices)
            e3 = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); e3.sort(1)
            _, cnt = np.unique(e3, axis=0, return_counts=True)
            print(f"   [part] {nm:12s} V={len(v):6d} F={len(f):6d} ขอบเปิด={(cnt==1).sum():5d} ของ={len(g.split(only_watertight=False)) if len(f)<20000 else '-'}")
    e3 = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e3.sort(1)
    u, cnt = np.unique(e3, axis=0, return_counts=True)
    bnd = u[cnt == 1]
    if len(bnd):
        bp = (V[bnd[:, 0]] + V[bnd[:, 1]]) / 2.0
        print(f"   [ขอบเปิด {len(bnd)}] อยู่ที่ bbox "
              f"x {bp[:,0].min():+.3f}..{bp[:,0].max():+.3f}  y {bp[:,1].min():.3f}..{bp[:,1].max():.3f}  "
              f"z {bp[:,2].min():+.3f}..{bp[:,2].max():+.3f}")
        print(f"   ตัวอย่างจุด: {np.round(bp[:6], 3).tolist()}")
    trimesh.Trimesh(V, F, process=False).export("work/NONGMONG_v10_mesh.obj")
    print("[mesh] work/NONGMONG_v10_mesh.obj")


if __name__ == "__main__":
    main()
