"""measure_9view.py — วัดจาก turnaround จริง 9 มุม ของผู้ใช้ (work/ref/*.webp)
ได้: สัดส่วนจาก silhouette (11 ระดับความสูง) + ขอบเขตโซนสี 12 สี จากสีจริงในภาพ
ออก: work/nine/*.png, work/nine_measured.json, renders/nine_annot_*.png
"""
import json
import os

import numpy as np
from PIL import Image

SRC = "work/ref/Meta_AI_939769820_4740936162889119_7305953127950189225_n_20261229_155426.webp"
OUT = "work/nine"
NAMES = ["front34", "front", "side", "side34", "top", "back34", "back34b", "bottom", "tail"]
ROWS = [(0, 530), (533, 1082), (1084, 1584)]
COLS = [(0, 529), (532, 1081), (1083, 1616)]

PALETTE = {
    "main_green": (0x57, 0xB9, 0x3E), "green2": (0x4F, 0xAE, 0x3A), "dark_green": (0x2F, 0x7D, 0x32),
    "blue_tint": (0x6F, 0xB7, 0xC9), "blue": (0x2E, 0x8F, 0xA3), "cream": (0xF3, 0xE9, 0xC8),
    "pink": (0xF2, 0xA0, 0xA8), "yellow": (0xF6, 0xC9, 0x3C), "orange": (0xF0, 0x8A, 0x24),
    "orange_yellow": (0xF2, 0xA5, 0x2A), "brown": (0x6B, 0x3A, 0x12), "toenail": (0xE8, 0xD9, 0xB0),
}


def tiles():
    a = np.asarray(Image.open(SRC).convert("RGB"))
    out = {}
    for i, nm in enumerate(NAMES):
        r, c = divmod(i, 3)
        t = a[ROWS[r][0]:ROWS[r][1], COLS[c][0]:COLS[c][1]]
        Image.fromarray(t).save(f"{OUT}/{i+1:02d}_{nm}.png")
        out[nm] = t
    return out


def silhouette(t, thr=22):
    f = t.reshape(-1, 3).astype(np.int16)
    bg = np.median(np.concatenate([f[:t.shape[1] * 3], f[-t.shape[1] * 3:]]), 0)
    d = np.linalg.norm(f - bg, axis=1).reshape(t.shape[:2])
    m = d > thr
    from scipy import ndimage
    lab, n = ndimage.label(m)
    if n > 1:
        sz = ndimage.sum(m, lab, range(1, n + 1))
        m = lab == (np.argmax(sz) + 1)
    return m


def profile(m, levels=11):
    ys, xs = np.nonzero(m)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    H = y1 - y0 + 1
    prof = []
    for i in range(levels):
        t = i / (levels - 1)
        y = int(round(y1 - t * (H - 1)))        # 0 = เท้า, 1 = ยอดหัว
        band = m[max(y0, y - 2):min(y1, y + 3)]
        if band.any():
            xs2 = np.nonzero(band)[1]
            w = (xs2.max() - xs2.min() + 1) / H     # normalize ด้วยความสูงตัว
            cx = ((xs2.max() + xs2.min()) / 2 - x0) / H
        else:
            w, cx = 0.0, 0.0
        prof.append({"level": round(t, 2), "width": round(float(w), 4), "cx": round(float(cx), 4)})
    return {"h_px": int(H), "w_px": int(x1 - x0 + 1), "bbox": [int(x0), int(y0), int(x1), int(y1)],
            "aspect_w_h": round(float((x1 - x0 + 1) / H), 4), "profile": prof, "area": int(m.sum())}


def zones(t, m):
    """แบ่งโซนแบบ HSV + connected components (ทนแสงเงา) → ได้ทีละก้อน เช่น แก้มซ้าย/ขวา"""
    import colorsys
    from scipy import ndimage
    a = t.astype(np.float32) / 255.0
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(2), a.min(2)
    V = mx
    S = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    H = np.zeros_like(mx)
    d = mx - mn + 1e-6
    H = np.where(mx == R, ((G - B) / d) % 6, np.where(mx == G, (B - R) / d + 2, (R - G) / d + 4)) * 60

    inner = ndimage.binary_erosion(m, iterations=4)
    groups = {
        "cream":   (inner & (S < 0.22) & (V > 0.72) & (H > 20) & (H < 70)),
        "pink":    (inner & (S > 0.22) & (S < 0.55) & (V > 0.62) & ((H < 22) | (H > 320))),
        "spine_warm": (inner & (S > 0.55) & (V > 0.55) & (H > 20) & (H < 60)),
        "blue":    (inner & (H > 165) & (H < 225) & (S > 0.15)),
        "green":   (inner & (H > 60) & (H < 165) & (S > 0.25)),
        "dark":    (inner & (V < 0.30)),
        "white":   (inner & (S < 0.10) & (V > 0.85)),
    }
    ys, xs = np.nonzero(m)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    Hh = y1 - y0 + 1
    res = {}
    for nm, sel in groups.items():
        lab, n = ndimage.label(sel)
        blobs = []
        for k in range(1, n + 1):
            rel = lab == k
            c = int(rel.sum())
            if c < 120:
                continue
            yy, xx = np.nonzero(rel)
            blobs.append({"px": c,
                          "w": round(float((xx.max() - xx.min() + 1) / Hh), 4),
                          "h": round(float((yy.max() - yy.min() + 1) / Hh), 4),
                          "cx": round(float((xx.mean() - x0) / Hh), 4),
                          "cy": round(float((y1 - yy.mean()) / Hh), 4),
                          "bbox": [int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())]})
        if blobs:
            blobs.sort(key=lambda b: -b["px"])
            res[nm] = {"n": len(blobs), "total_frac": round(sum(b["px"] for b in blobs) / int(m.sum()), 4),
                       "blobs": blobs[:4]}
    return res


def annotate(t, m, prof, name):
    from PIL import ImageDraw
    im = Image.fromarray(t.copy())
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = prof["bbox"]
    H = prof["h_px"]
    for p in prof["profile"]:
        y = int(round(y1 - p["level"] * (H - 1)))
        d.line([(x0 - 6, y), (x1 + 6, y)], fill=(255, 0, 255), width=1)
    d.rectangle([x0, y0, x1, y1], outline=(255, 0, 255), width=2)
    im.save(f"renders/nine_annot_{name}.png")
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs("renders", exist_ok=True)
    T = tiles()
    out = {}
    for nm in ["front", "side", "top", "bottom", "front34"]:
        m = silhouette(T[nm])
        p = profile(m)
        out[nm] = p
        annotate(T[nm], m, p, nm)
        print(f"[{nm:8s}] h={p['h_px']:4d}px w/h={p['aspect_w_h']:.3f}  "
              f"W: " + " ".join(f"{q['width']:.2f}" for q in p["profile"]))
    out["zones_front"] = zones(T["front"], silhouette(T["front"]))
    print("\n[โซนสีจากภาพหน้า]")
    for k, v in sorted(out["zones_front"].items(), key=lambda kv: -kv[1]["total_frac"]):
        print(f"   {k:11s} {v['total_frac']*100:5.1f}%  ก้อน={v['n']}")
        for b in v["blobs"][:3]:
            print(f"        w={b['w']:.2f} h={b['h']:.2f} center=(x{b['cx']:+.3f}, y{b['cy']:.3f}) px={b['px']}")
    json.dump(out, open("work/nine_measured.json", "w"), indent=1)
    print("\n[บันทึก] work/nine_measured.json + renders/nine_annot_*.png")


if __name__ == "__main__":
    main()
