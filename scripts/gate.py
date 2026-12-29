"""gate.py — ด่านบังคับ: ตัดสินจากตัวเลขจริงใน work/metrics.json เท่านั้น
ใช้: .venv/bin/python scripts/gate.py            → รายงานทุกด่าน + exit code
     .venv/bin/python scripts/gate.py --set k=v  → บันทึกค่าที่วัดได้
ไม่มีคำว่า "ใกล้แล้ว" ในที่นี้ — มีแต่ PASS / FAIL / ยังไม่มีข้อมูล
"""
import json
import os
import sys
sys.path.insert(0, "scripts")
import metrics as MX

M = "work/metrics.json"
S = "work/state.json"

GATES = [
    ("G0 reference", {
        "turnaround_images": ("≥", 4),
        "front_closeup_px": ("≥", 1024),
    }),
    ("G1 silhouette", {
        "iou_front": ("≥", 0.90), "iou_side": ("≥", 0.90),
        "iou_back": ("≥", 0.90), "iou_top": ("≥", 0.90),
    }),
    ("G2 shape", {
        "height_m": ("range", (1.676, 1.744)), "foot_y_abs": ("≤", 0.005),
        "symmetry_mm": ("≤", 0.1), "watertight": ("is", True),
    }),
    ("G3 topology", {
        "open_edges": ("is", 0), "non_manifold": ("is", 0), "degenerate": ("is", 0),
    }),
    ("G4 rig", {
        "validator_errors": ("is", 0), "validator_warnings": ("is", 0),
        "joints": ("is", 32), "weights_sum_err": ("≤", 1e-4),
    }),
    ("G5 material", {
        "colour_zones": ("is", 12), "uv_seams": ("is", 0), "texture_max": ("≤", 2048),
    }),
    ("G6 verify", {"user_confirmed_in_viewer": ("is", True)}),
]


def check(val, op):
    kind, target = op
    if val is None:
        return None
    if kind == "≥":
        return val >= target
    if kind == "≤":
        return val <= target
    if kind == "is":
        return val == target
    if kind == "range":
        return target[0] <= val <= target[1]
    return False


def main():
    raw = MX.read()          # {key: (value, source)}
    state = json.load(open(S)) if os.path.exists(S) else {"phase": 0}
    blocked_at = None
    print(f"{'ด่าน':14s} {'ตัวชี้วัด':26s} {'ค่า':>10s} {'เกณฑ์':>14s}  ผล")
    print("-" * 74)
    for gi, (gname, reqs) in enumerate(GATES):
        gate_ok = True
        for k, op in reqs.items():
            v, src = raw.get(k, (None, None))
            r = check(v, op)
            if v is not None and (src is None or str(src).startswith("ไม่มีที่มา")):
                r = False
            tag = "— ยังไม่มีข้อมูล" if r is None else ("PASS" if r else "FAIL")
            if r is not True:
                gate_ok = False
            shown = "—" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))
            if v is not None and (src is None or str(src).startswith("ไม่มีที่มา")):
                shown += " (ไม่มีที่มา)"
            rule = f"{op[0]} {op[1]}" if op[0] != "is" else f"= {op[1]}"
            print(f"{gname:14s} {k:26s} {shown:>10s} {rule:>14s}  {tag}")
        if not gate_ok and blocked_at is None:
            blocked_at = gi
        print("-" * 74)
    cur = state.get("phase", 0)
    if blocked_at is None:
        print("ผลรวม: ผ่านทุกด่าน → งานเสร็จตามเกณฑ์ที่วัดได้ (ยกเว้น G6 ต้องให้ผู้ใช้ยืนยัน)")
        return 0
    print(f"ผลรวม: ติดที่ {GATES[blocked_at][0]} → ห้ามไปทำงานขั้นถัดไป")
    print(f"       (state.phase = {cur}; ด่านแรกที่ยังไม่ผ่าน = {blocked_at})")
    return 1


if __name__ == "__main__":
    sys.exit(main())
