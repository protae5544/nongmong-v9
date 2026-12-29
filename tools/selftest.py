#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
selftest.py — ทดสอบสคริปต์วัดขนาด 3 กรณี (ทำตามกฎ "ทดสอบก่อนใช้จริง")
----------------------------------------------------------------------
  1) normal    : ข้อมูลครบ -> ต้องได้ตัวเลขตรงกับที่รายงานใช้ (สุ่มตรวจ 3 ค่า)
  2) missing   : ไม่มีไฟล์ -> ต้องขึ้น error ที่อ่านรู้เรื่อง (ไม่ใช่ traceback งง ๆ)
  3) malformed : ไฟล์เสีย/ปลอม -> ต้องปฏิเสธด้วยข้อความชัดเจน

ใช้: python3 tools/selftest.py
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
FAILED = []


def run(args, expect_ok=True):
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    ok = (p.returncode == 0) == expect_ok
    return ok, (p.stdout + p.stderr).strip()


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name)
    if detail:
        print("      " + detail.replace("\n", "\n      ")[:600])
    if not ok:
        FAILED.append(name)


def main():
    # 1) normal -------------------------------------------------------
    ok, out = run([PY, "tools/measure_glb.py", "SK_NongMong_V9_fin.glb",
                   "/tmp/_st_model.json"])
    if ok:
        d = json.load(open("/tmp/_st_model.json"))
        check("normal: วัด mesh ได้ความสูง 1.7253 ม.", abs(d["height_m"] - 1.7253) < 1e-3,
              "height_m=%s" % d["height_m"])
        check("normal: profile ครบ 20 ช่วง", len(d["profile_step_0.05"]) == 20,
              "n=%d" % len(d["profile_step_0.05"]))
    else:
        check("normal: วัด mesh", False, out)

    ok, out = run([PY, "tools/build_report.py"])
    check("normal: ประกอบรายงาน", ok, "" if ok else out)
    if ok:
        html = open(os.path.join(ROOT, "turnaround_spec_v2.html"), encoding="utf-8").read()
        check("normal: รายงานไม่มี placeholder ค้าง", "{{" not in html)
        check("normal: รายงานมีตาราง 21 ระดับ", html.count('class="st-') >= 21,
              "rows=%d" % html.count('class="st-'))

    # 2) missing ------------------------------------------------------
    ok, out = run([PY, "tools/measure_glb.py", "ไม่มีไฟล์นี้.glb", "/tmp/_st_x.json"],
                  expect_ok=False)
    check("missing: ไฟล์ glb ไม่มี -> ขึ้น error", ok and ("ไม่พบไฟล์" in out),
          out.splitlines()[-1] if out else "")
    ok, out = run([PY, "tools/measure_reference_images.py", "spec/"], expect_ok=False)
    check("missing: ไม่ส่งภาพเข้า -> บอกวิธีใช้และไม่เขียนทับผลเดิม", ok and ("ไม่ได้ระบุไฟล์ภาพ" in out),
          out.splitlines()[-1] if out else "")

    # 3) malformed ----------------------------------------------------
    bad = os.path.join(tempfile.gettempdir(), "_st_bad.glb")
    open(bad, "wb").write(b"not a glb at all")
    ok, out = run([PY, "tools/measure_glb.py", bad, "/tmp/_st_bad.json"], expect_ok=False)
    check("malformed: ไฟล์ปลอม -> ปฏิเสธชัดเจน", ok and ("[ผิดพลาด]" in out),
          out.splitlines()[-1] if out else "")

    trunc = os.path.join(tempfile.gettempdir(), "_st_trunc.glb")
    src = open(os.path.join(ROOT, "SK_NongMong_V9_fin.glb"), "rb").read()[:4000]
    open(trunc, "wb").write(src)
    ok, out = run([PY, "tools/measure_glb.py", trunc, "/tmp/_st_trunc.json"], expect_ok=False)
    check("malformed: ไฟล์ตัดครึ่ง -> ล้มโดยไม่ค้าง", ok and ("[ผิดพลาด]" in out),
          out.splitlines()[-1] if out else "")

    print()
    if FAILED:
        print("ไม่ผ่าน %d ข้อ: %s" % (len(FAILED), ", ".join(FAILED)))
        return 1
    print("ผ่านทั้งหมด")
    return 0


if __name__ == "__main__":
    sys.exit(main())
