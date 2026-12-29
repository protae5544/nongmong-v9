#!/usr/bin/env python3
"""render_audit.py v2 — ตัวเรนเดอร์ตรวจงานมาตรฐาน (ใช้ "ตัวเดิม" ทุกขั้นตามกฎ G ข้อ 5)

  * orthographic 4 มุมคงที่: front(+Z), side(+X), back(-Z), top(+Y)
  * 512 px/ช่อง รวมเป็น 2x2 = *_4views.png
  * โหมด solid (เทา) / full (สี texture) / mask (ขาว-ดำ) / id (สีตาม shell)
  * --hide prim4 / --only prim3  เลือก primitive ได้
  * --diff A B  เทียบภาพ 2 ไฟล์

หลักการ: numpy + skimage.draw.polygon (C-speed) + z-buffer, ไม่พึ่ง GPU
"""
import argparse, json, os, sys, time
import numpy as np
import trimesh
import psutil
from skimage.draw import polygon as skpoly

VIEWS = [
    ("front", np.array([0.0, 0.0, 1.0])),
    ("side",  np.array([1.0, 0.0, 0.0])),
    ("back",  np.array([0.0, 0.0, -1.0])),
    ("top",   np.array([0.0, 1.0, 0.0])),
]
SIZE = 512
SSAA = 2
BG = np.array([238, 238, 238], np.uint8)
PRIM_ORDER = ["Mesh0", "Mesh0_1", "Mesh0_2", "Mesh0_3", "Mesh0_4", "Mesh0_5", "Mesh0_6", "TailSpikes"]
PRIM_ALIAS = {f"prim{i}": n for i, n in enumerate(PRIM_ORDER)}


def rss_mb():
    return psutil.Process().memory_info().rss / 1e6


def guard(limit_gb=2.5):
    r = psutil.Process().memory_info().rss
    if r > limit_gb * 1e9:
        sys.exit(f"STOP: RAM {r/1e9:.2f} GB > {limit_gb} GB")


# ---------- โหลด ----------
def face_colors(g):
    n = len(g.faces)
    vis = g.visual
    mat = getattr(vis, "material", None)
    col = np.full((n, 3), 190, np.uint8)
    if mat is not None:
        f = getattr(mat, "baseColorFactor", None)
        if f is not None:
            f = np.asarray(f, np.float32)
            if f.max() > 1.001:
                f = f / 255.0
            col[:] = np.clip(f[:3] * 255, 0, 255).astype(np.uint8)
    tex = getattr(mat, "baseColorTexture", None) if mat is not None else None
    uv = getattr(vis, "uv", None)
    if tex is not None and uv is not None:
        img = np.asarray(tex.convert("RGB"))
        h, w, _ = img.shape
        fu = np.asarray(uv)[g.faces].mean(1) % 1.0
        px = np.clip((fu[:, 0] * (w - 1)).astype(int), 0, w - 1)
        py = np.clip(((1 - fu[:, 1]) * (h - 1)).astype(int), 0, h - 1)
        col = img[py, px]
    return np.asarray(col, np.uint8)


def load_parts(glb, use_texture=True):
    scene = trimesh.load(glb, process=False)
    if not isinstance(scene, trimesh.Scene):
        scene = trimesh.Scene({"only": scene})
    parts = {}
    for node in scene.graph.nodes_geometry:
        T, gname = scene.graph.get(node)
        g = scene.geometry[gname]
        Tw = scene.graph.get(node, scene.graph.base_frame)[0]
        V = np.asarray(trimesh.transform_points(np.asarray(g.vertices, np.float64), Tw), np.float32)
        F = np.asarray(g.faces, np.int32)
        if not len(F):
            continue
        C = face_colors(g) if use_texture else np.full((len(F), 3), 190, np.uint8)
        if gname in parts:
            Vp, Fp, Cp = parts[gname]
            parts[gname] = (np.vstack([Vp, V]), np.vstack([Fp, F + len(Vp)]).astype(np.int32),
                            np.vstack([Cp, C]))
        else:
            parts[gname] = (V, F, C)
    return parts


# ---------- กล้อง ----------
def basis_for(view_dir):
    fwd = -view_dir / np.linalg.norm(view_dir)
    up_hint = np.array([0.0, 1.0, 0.0])
    if abs(fwd @ up_hint) > 0.99:
        up_hint = np.array([0.0, 0.0, -1.0])
    right = np.cross(up_hint, -fwd)
    right /= np.linalg.norm(right)
    up = np.cross(-fwd, right)
    return right, up, fwd


def rasterize(tri2d, triz, cols, W, H, img, zbuf, chunk=3_000_000):
    """z-buffer rasterizer แบบ vectorized fragments (np.repeat) — เร็วระดับวินาที"""
    T = len(tri2d)
    if T == 0:
        return
    P = tri2d.astype(np.float32)
    Z = triz.astype(np.float32)
    xmin = np.floor(P[:, :, 0].min(1)).astype(np.int64)
    xmax = np.ceil(P[:, :, 0].max(1)).astype(np.int64)
    ymin = np.floor(P[:, :, 1].min(1)).astype(np.int64)
    ymax = np.ceil(P[:, :, 1].max(1)).astype(np.int64)
    np.clip(xmin, 0, W - 1, out=xmin); np.clip(xmax, 0, W - 1, out=xmax)
    np.clip(ymin, 0, H - 1, out=ymin); np.clip(ymax, 0, H - 1, out=ymax)
    w = (xmax - xmin + 1); h = (ymax - ymin + 1)
    cnt = w * h
    vis = (w > 0) & (h > 0) & (P[:, :, 0].max(1) >= 0) & (P[:, :, 1].max(1) >= 0) \
          & (P[:, :, 0].min(1) <= W - 1) & (P[:, :, 1].min(1) <= H - 1) & (cnt < 4_000_000)
    ti = np.nonzero(vis)[0]
    if ti.size == 0:
        return
    flatimg = img.reshape(-1, 3)
    flatz = zbuf.reshape(-1)
    # แบ่งก้อนเพื่อคุม RAM
    c = cnt[ti]
    starts = np.cumsum(c) - c
    bounds = np.searchsorted(starts, np.arange(0, starts[-1] + c[-1], chunk))
    bounds = list(bounds) + [len(ti)]
    for bi in range(len(bounds) - 1):
        sel = ti[bounds[bi]:bounds[bi + 1]]
        if sel.size == 0:
            continue
        cc = cnt[sel]
        tot = int(cc.sum())
        tidx = np.repeat(sel, cc)
        loc = np.arange(tot, dtype=np.int64) - np.repeat(np.cumsum(cc) - cc, cc)
        xx = xmin[tidx] + (loc % w[tidx])
        yy = ymin[tidx] + (loc // w[tidx])
        p0 = P[tidx, 0]; p1 = P[tidx, 1]; p2 = P[tidx, 2]
        d = (p1[:, 1] - p2[:, 1]) * (p0[:, 0] - p2[:, 0]) + (p2[:, 0] - p1[:, 0]) * (p0[:, 1] - p2[:, 1])
        d = np.where(np.abs(d) < 1e-12, 1e-12, d)
        fx = xx + 0.5; fy = yy + 0.5
        # barycentric จริง (ไม่คูณ sgn) เพื่อให้ w0+w1+w2 = 1 และ interpolate z ได้ถูก
        w0 = ((p1[:, 1] - p2[:, 1]) * (fx - p2[:, 0]) + (p2[:, 0] - p1[:, 0]) * (fy - p2[:, 1])) / d
        w1 = ((p2[:, 1] - p0[:, 1]) * (fx - p2[:, 0]) + (p0[:, 0] - p2[:, 0]) * (fy - p2[:, 1])) / d
        w2 = 1.0 - w0 - w1
        # w หารด้วย d แล้ว >0 เสมอเมื่ออยู่ในการเหลี่ยม (ใช้ได้ทั้งสองทิศ winding) — ไม่ต้องคูณ sgn
        ins = (w0 >= -2e-3) & (w1 >= -2e-3) & (w2 >= -2e-3)
        if not ins.any():
            continue
        z = w0[ins] * Z[tidx[ins], 0] + w1[ins] * Z[tidx[ins], 1] + w2[ins] * Z[tidx[ins], 2]
        flat = yy[ins] * W + xx[ins]
        cols_f = cols[tidx[ins]]
        order = np.lexsort((z, flat))     # เรียงตามพิกเซลก่อน แล้วตามความลึก (ใกล้สุดก่อน)
        flat = flat[order]; z = z[order]; cols_f = cols_f[order]
        first = np.ones(len(flat), bool)
        first[1:] = flat[1:] != flat[:-1]
        flat = flat[first]; z = z[first]; cols_f = cols_f[first]
        closer = z < flatz[flat]
        flat = flat[closer]; z = z[closer]; cols_f = cols_f[closer]
        if flat.size:
            flatz[flat] = z
            flatimg[flat] = cols_f


def render_view(V, F, C, view_dir, center, half, W, H, shade=True, solid=None, ids=None):
    right, up, fwd = basis_for(view_dir)
    rel = V - center
    sx = (rel @ right) / half
    sy = (rel @ up) / half
    sx = (sx * 0.5 + 0.5) * (W - 1)
    sy = (0.5 - sy * 0.5) * (H - 1)
    sz = rel @ fwd
    tri = np.stack([sx[F], sy[F], sz[F]], -1)   # (T, vertex, xyz)
    a, b, c = tri[:, 0, :2], tri[:, 1, :2], tri[:, 2, :2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    keep = np.abs(area) > 1e-9
    tri = tri[keep]
    col = C[keep].astype(np.float32)
    sh = np.ones((len(tri), 1), np.float32)
    if solid is not None:
        col = np.repeat(np.asarray(solid, np.float32)[None, :], len(tri), 0)
    if shade:
        v0, v1, v2 = V[F[keep, 0]], V[F[keep, 1]], V[F[keep, 2]]
        nrm = np.cross(v1 - v0, v2 - v0)
        ln = np.linalg.norm(nrm, axis=1, keepdims=True)
        ln[ln == 0] = 1
        nrm = nrm / ln
        l1 = np.array([0.35, 0.62, 0.70]); l1 /= np.linalg.norm(l1)
        l2 = np.array([-0.55, 0.20, -0.62]); l2 /= np.linalg.norm(l2)
        sh = 0.40 + 0.44 * np.clip(nrm @ l1, 0, 1) + 0.18 * np.clip(nrm @ l2, 0, 1)
        sh = np.clip(sh, 0, 1.15)[:, None]
    cols = np.clip(col * sh, 0, 255).astype(np.uint8)
    img = np.zeros((H, W, 3), np.uint8)
    img[:] = BG
    zbuf = np.full((H, W), np.inf, np.float32)
    rasterize(tri[:, :, :2], tri[:, :, 2], cols, W, H, img, zbuf)
    return img, zbuf


def render_4views(parts, mode="solid", size=SIZE, ssaa=SSAA, hide=(), only=(), verbose=True):
    W = H = size * ssaa
    allV = np.vstack([p[0] for p in parts.values()])
    lo, hi = allV.min(0), allV.max(0)
    ctr = (lo + hi) / 2.0
    half = float((hi - lo).max()) / 2.0 * 1.06
    Vlist, Flist, Clist, off = [], [], [], 0
    for gname, (V, F, C) in parts.items():
        if hide and gname in hide:
            continue
        if only and gname not in only:
            continue
        Vlist.append(V); Flist.append(F + off); Clist.append(C); off += len(V)
    if not Vlist:
        raise SystemExit("ไม่มี geometry ที่เลือก")
    V = np.vstack(Vlist); F = np.vstack(Flist).astype(np.int32); C = np.vstack(Clist)
    tiles = []
    for name, vd in VIEWS:
        t0 = time.time()
        if mode == "solid":
            img, _ = render_view(V, F, C, vd, ctr, half, W, H, shade=True, solid=(200, 200, 200))
        elif mode == "full":
            img, _ = render_view(V, F, C, vd, ctr, half, W, H, shade=True)
        elif mode == "mask":
            img, _ = render_view(V, F, C, vd, ctr, half, W, H, shade=False, solid=(30, 30, 30))
        else:
            img, _ = render_view(V, F, C, vd, ctr, half, W, H, shade=True)
        img = img.reshape(size, ssaa, size, ssaa, 3).mean((1, 3)).astype(np.uint8)
        tiles.append((name, img))
        if verbose:
            print(f"   view {name}: {time.time()-t0:.2f}s  RSS={rss_mb():.0f}MB", flush=True)
    sheet = np.full((size * 2 + 8, size * 2 + 8, 3), 255, np.uint8)
    for i, (name, img) in enumerate(tiles):
        r, c = divmod(i, 2)
        y0 = r * (size + 8); x0 = c * (size + 8)
        sheet[y0:y0 + size, x0:x0 + size] = img
    return sheet, tiles, (lo, hi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("glb", nargs="?", default="SK_NongMong_V9_fin.glb")
    ap.add_argument("--out", default="renders/audit_solid_4views.png")
    ap.add_argument("--mode", choices=["solid", "full", "mask"], default="solid")
    ap.add_argument("--size", type=int, default=SIZE)
    ap.add_argument("--ssaa", type=int, default=SSAA)
    ap.add_argument("--hide", action="append", default=[])
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--diff", nargs=2, metavar=("A", "B"))
    args = ap.parse_args()

    if args.diff:
        from PIL import Image
        A = np.asarray(Image.open(args.diff[0]).convert("RGB"), np.int16)
        B = np.asarray(Image.open(args.diff[1]).convert("RGB"), np.int16)
        if A.shape != B.shape:
            print("SIZE MISMATCH", A.shape, B.shape); return
        d = np.abs(A - B).max(2)
        print(json.dumps(dict(mean_diff=round(float(d.mean()), 4), max_diff=int(d.max()),
                              px_gt8=int((d > 8).sum()), px_gt32=int((d > 32).sum()),
                              total_px=int(d.size)), indent=1))
        return

    hide = {PRIM_ALIAS.get(h, h) for h in args.hide}
    only = {PRIM_ALIAS.get(o, o) for o in args.only}
    t0 = time.time()
    parts = load_parts(args.glb)
    print("parts:", {k: len(v[1]) for k, v in parts.items()}, f"RSS={rss_mb():.0f}MB", flush=True)
    guard()
    sheet, tiles, (lo, hi) = render_4views(parts, args.mode, args.size, args.ssaa, hide, only)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    from PIL import Image
    Image.fromarray(sheet).save(args.out)
    print("saved", args.out, sheet.shape, f"total {time.time()-t0:.1f}s RSS={rss_mb():.0f}MB")
    print("bounds", np.round(lo, 4), np.round(hi, 4))


if __name__ == "__main__":
    main()
