#!/usr/bin/env bash
# run_all.sh — รันทั้งสายงานวัดขนาด (ใช้ซ้ำได้ทุกครั้งที่แก้โมเดล)
# ------------------------------------------------------------------
# ลำดับ:
#   1) วัด mesh จริง (เมตร)                -> out/model_measured.json
#   2) เรนเดอร์ 4 มุม + row-scan            -> out/model_rowscan.json, out/*.png
#   3) วัดภาพอ้างอิงด้วยไม้บรรทัดเดียวกัน   -> out/ref_recheck.json, out/ref_*_mask.png
#   4) ประกอบรายงาน                        -> turnaround_spec_v2.html, out/turnaround_spec.csv
# ใช้: bash tools/run_all.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "[1/4] วัด mesh"
python3 tools/measure_glb.py SK_NongMong_V9_fin.glb out/model_measured.json

echo "[2/4] เรนเดอร์ 4 มุม + row-scan"
python3 tools/render_silhouette.py SK_NongMong_V9_fin.glb out/

echo "[3/4] วัดภาพอ้างอิง"
python3 tools/measure_reference_images.py \
  assets/reference/ref_1.jpeg assets/reference/ref_2.jpeg assets/reference/ref_3.jpeg out/

echo "[4/4] ประกอบรายงาน"
python3 tools/build_report.py

echo "เสร็จ: turnout_spec_v2.html (เปิดดูได้เลย)"
