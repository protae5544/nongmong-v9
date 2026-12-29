"""measure_ref.py — วัดสัดส่วนจากภาพอ้างอิง 9 มุม (work/pdf/ref_9views.png)
แยกช่อง 3x3 ด้วยเส้นกริดดำ แล้ววัด silhouette ของแต่ละมุม
คืนค่าที่ normalize ด้วยความสูงตัว (0 = เท้า, 1 = ยอดหัว) เพื่อใช้ตั้ง parámetro หน่วยเมตร
"""
import json
import numpy as np
from PIL import Image

img = np.asarray(Image.open("work/pdf/ref_9views.png").convert("RGB"), np.int16)
H, W, _ = img.shape
print("image", img.shape)

gray = img.mean(2)
dark = gray < 90
rowdark = dark.mean(1)
coldark = dark.mean(0)
rows = [i for i in range(H) if rowdark[i] > 0.85]
cols = [j for j in range(W) if coldark[j] > 0.85]
# รวมเส้นที่ติดกันเป็นเส้นเดียว
def group(v):
    out, cur = [], [v[0]]
    for x in v[1:]:
        if x - cur[-1] <= 2:
            cur.append(x)
        else:
            out.append(int(np.mean(cur))); cur = [x]
    out.append(int(np.mean(cur)))
    return out
rows = group(rows) if rows else []
cols = group(cols) if cols else []
print("grid rows", rows, "cols", cols)

yb = [0] + rows + [H]
xb = [0] + cols + [W]
cells = {}
names = [["3q_left", "front", "side_L"],
         ["side_L2", "top", "back_3q"],
         ["back_left", "bottom", "zoom_back"]]
for r in range(3):
    for c in range(3):
        y0, y1 = yb[r] + 3, yb[r + 1] - 3
        x0, x1 = xb[c] + 3, xb[c + 1] - 3
        sub = img[y0:y1, x0:x1]
        m = ~((sub[:, :, 0] > 236) & (sub[:, :, 1] > 236) & (sub[:, :, 2] > 236))
        # ตัด caption (แถวล่างของภาพใหญ่)
        if m.sum() < 200:
            continue
        ys, xs = np.nonzero(m)
        cells[names[r][c]] = dict(box=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
                                  w=int(xs.max() - xs.min() + 1), h=int(ys.max() - ys.min() + 1),
                                  mask=m, origin=(x0, y0))
        print(f"{names[r][c]:10s} box={cells[names[r][c]]['box']} w={cells[names[r][c]]['w']} h={cells[names[r][c]]['h']}")

# ---- วัดละเอียดจากมุมหน้า ----
fr = cells["front"]
m = fr["mask"]
ys, xs = np.nonzero(m)
top, bot = ys.min(), ys.max()
Ht = bot - top + 1
prof = []
for y in range(bot, top - 1, -1):
    row = np.nonzero(m[y])[0]
    if row.size == 0:
        prof.append((y, 0, 0, 0))
        continue
    prof.append((y, row.min(), row.max(), row.max() - row.min() + 1))
prof = np.array(prof)            # เรียงจากล่าง(เท้า)ขึ้นบน
lev = (bot - prof[:, 0]) / Ht    # 0 = เท้า, 1 = ยอดหัว
wid = prof[:, 3] / Ht            # ความกว้าง / ความสูงรวม

print("\n--- FRONT profile: ระดับความสูง (0=เท้า,1=ยอดหัว) → ความกว้าง/H ---")
for f in np.arange(0, 1.001, 0.05):
    i = int(np.argmin(np.abs(lev - f)))
    print(f"  y={f:4.2f}  width={wid[i]:5.3f}  xmin={prof[i,1]/Ht:6.3f} xmax={prof[i,2]/Ht:6.3f}")

# จุดสำคัญ: ความกว้างสูงสุดของหัว / เอว / สะโพก / ช่วงขา
head = lev > 0.55
torso = (lev > 0.30) & (lev <= 0.55)
legs = lev <= 0.30
print("\nสรุป front:")
print("  ความกว้างหัวสูงสุด/H  =", round(float(wid[head].max()), 3), "ที่ y=",
      round(float(lev[head][int(np.argmax(wid[head]))]), 3))
print("  ความกว้างลำตัวสูงสุด/H=", round(float(wid[torso].max()), 3), "ที่ y=",
      round(float(lev[torso][int(np.argmax(wid[torso]))]), 3))
print("  ความกว้างช่วงขาสูงสุด/H=", round(float(wid[legs].max()), 3))

# ---- วัดความลึกจากมุมข้าง ----
sd = cells["side_L"]
ms = sd["mask"]
ys, xs = np.nonzero(ms)
tops, bots = ys.min(), ys.max()
Hs = bots - tops + 1
print("\n--- SIDE profile: ความลึก/H ---")
for f in np.arange(0, 1.001, 0.05):
    y = int(bots - f * (Hs - 1))
    row = np.nonzero(ms[y])[0]
    if row.size == 0:
        print(f"  y={f:4.2f}  -"); continue
    print(f"  y={f:4.2f}  depth={(row.max()-row.min()+1)/Hs:5.3f}  zmin={row.min()/Hs:6.3f} zmax={row.max()/Hs:6.3f}")

out = {k: dict(box=v["box"], w=v["w"], h=v["h"]) for k, v in cells.items()}
json.dump(out, open("work/ref_cells.json", "w"), indent=1)
print("\nsaved work/ref_cells.json")
