#!/usr/bin/env bash
# run_fix.sh — แก้สัดส่วนโมเดลตามตารางวัด แล้ววัดผลซ้ำด้วยไม้บรรทัดเดิม
# -------------------------------------------------------------------
#   1) ปรับจุดยอด -> SK_NongMong_V10_fix.glb  (ต้นฉบับไม่ถูกแตะ)
#   2) เรนเดอร์/วัดเงา V10                     -> spec/v10_*
#   3) ประกอบรายงานก่อน/หลัง                  -> turnaround_spec_v10.html
# ต้องรัน tools/run_all.sh อย่างน้อยหนึ่งครั้งก่อน (เพื่อให้มีเป้าจากภาพอ้างอิง)
# ใช้: bash tools/run_fix.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "[1/3] ปรับสัดส่วน mesh"
python3 tools/deform_mesh.py SK_NongMong_V9_fin.glb SK_NongMong_V10_fix.glb

echo "[2/3] เรนเดอร์ + วัดเงา V10"
python3 tools/render_silhouette.py SK_NongMong_V10_fix.glb spec/ v10_

echo "[3/3] ประกอบรายงานก่อน/หลัง"
python3 tools/build_fix_report.py
