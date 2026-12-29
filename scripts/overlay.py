"""overlay.py — เครื่องมือวัดทิศทาง: เงาอ้างอิง vs เงาของผม → IoU + ภาพทับ
ใช้: python scripts/overlay.py --ref ref.png --mine mine.png --out renders/overlay.png
     python scripts/overlay.py --selftest
หลักการ: ตัด silhouette จากพื้นหลังเรียบ → จัดให้เท้าตรงเส้นเดียวกัน + สูงเท่ากัน
          → IoU = พื้นที่ทับ / พื้นที่รวม  (แดง=อ้างอิงเท่านั้น, น้ำเงิน=ผมเท่านั้น, ดำ=ทับกัน)
"""
import argparse
import sys

import numpy as np
from PIL import Image


def mask_of(path, thr=28):
    a = np.asarray(Image.open(path).convert("RGB"), np.int16)
    bg = np.median(np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3),
                                   a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)]), 0)
    d = np.linalg.norm(a - bg, axis=2)
    m = d > thr
    # เอาเฉพาะก้อนใหญ่สุด (กันจุดเงา/ลายน้ำ)
    if m.any():
        from scipy import ndimage
        lab, n = ndimage.label(m)
        if n > 1:
            sizes = ndimage.sum(m, lab, range(1, n + 1))
            m = lab == (np.argmax(sizes) + 1)
    return m


def norm(m, H=512):
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return None
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    c = m[y0:y1 + 1, x0:x1 + 1]
    h, w = c.shape
    nw = max(1, int(round(w * H / h)))
    im = Image.fromarray((c * 255).astype(np.uint8)).resize((nw, H), Image.NEAREST)
    return np.asarray(im) > 127


def pad_to(a, b):
    W = max(a.shape[1], b.shape[1])
    H = max(a.shape[0], b.shape[0])
    out = []
    for m in (a, b):
        p = np.zeros((H, W), bool)
        cx = (W - m.shape[1]) // 2
        p[H - m.shape[0]:, cx:cx + m.shape[1]] = m   # ชิดล่าง (เท้าตรงกัน) + กลางแนวนอน
        out.append(p)
    return out


def iou(m1, m2):
    p, q = pad_to(m1, m2)
    inter = (p & q).sum()
    uni = (p | q).sum()
    return inter / uni if uni else 0.0, p, q


def save_overlay(p, q, out, title):
    H, W = p.shape
    img = np.full((H, W, 3), 255, np.uint8)
    img[p & ~q] = [214, 40, 40]     # แดง = อ้างอิงเท่านั้น
    img[q & ~p] = [40, 70, 214]     # น้ำเงิน = เราเท่านั้น
    img[p & q] = [60, 60, 60]       # ดำ = ทับกัน
    Image.fromarray(img).save(out)
    print(f"[overlay] {out}  {title}")


def measure(ref, mine, out=None):
    r, m = mask_of(ref), mask_of(mine)
    if r is None or m is None:
        print("[overlay] อ่าน silhouette ไม่ได้ (พื้นหลังไม่เรียบ?)")
        return None
    r, m = norm(r), norm(m)
    best = max([(iou(r, m), False), (iou(r, m[:, ::-1]), True)], key=lambda t: t[0][0])
    (val, p, q), flipped = best
    if out:
        save_overlay(p, q, out, f"IoU={val:.4f}" + ("  (กลับด้านซ้าย-ขวา)" if flipped else ""))
    return val, flipped


def selftest():
    """calibrate ด้วย "รูปร่างที่ต่างกันจริง" (การเลื่อนไม่นับ เพราะเราจัดแนวให้ตรงก่อนวัดอยู่แล้ว)
       เทียบตัวเอง → 1.0000 · กว้างขึ้น 4% → ต้องลดลง · ทรงต่างกัน → ต้องต่ำชัด
    """
    H = W = 400
    yy, xx = np.mgrid[0:H, 0:W]

    def save(m, path):
        Image.fromarray(np.where(m, 0, 255).astype(np.uint8)).convert("RGB").save(path)

    ell = (((xx - 200) / 90.0) ** 2 + ((yy - 260) / 150.0) ** 2) < 1
    wide = (((xx - 200) / 93.6) ** 2 + ((yy - 260) / 150.0) ** 2) < 1      # กว้างขึ้น 4%
    box = (abs(xx - 200) < 80) & (abs(yy - 260) < 140)
    save(ell, "/tmp/st_a.png"); save(ell, "/tmp/st_b.png")
    save(wide, "/tmp/st_c.png"); save(box, "/tmp/st_d.png")
    v1, _ = measure("/tmp/st_a.png", "/tmp/st_b.png", "renders/_calib_same.png")
    v2, _ = measure("/tmp/st_a.png", "/tmp/st_c.png", "renders/_calib_wide4pct.png")
    v3, _ = measure("/tmp/st_a.png", "/tmp/st_d.png", "renders/_calib_diffshape.png")
    print(f"[calibrate] ตัวเอง        = {v1:.4f}  (ต้อง 1.0000)")
    print(f"[calibrate] กว้างขึ้น 4%   = {v2:.4f}  (ต้อง 0.95-0.99)")
    print(f"[calibrate] ทรงต่างกัน     = {v3:.4f}  (ต้อง < 0.90)")
    ok = abs(v1 - 1) < 1e-6 and 0.94 < v2 < 0.995 and v3 < 0.90
    print("[calibrate] " + ("ผ่าน — ใช้ตัวเลขนี้ได้" if ok else "ไม่ผ่าน — ห้ามใช้"))
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref")
    ap.add_argument("--mine")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    v = measure(a.ref, a.mine, a.out)
    print(f"IoU = {v[0]:.4f}" if v else "วัดไม่ได้")
