"""metrics.py — ตัวเลขทุกตัวต้องมี "ที่มา" ไม่ใช่ผมพิมพ์เอง
write(key, value, source, input_file) → work/metrics.json
  { key: {"value": v, "source": "scripts/xxx.py", "input_sha": "...", "t": "..."} }
gate.py จะไม่ยอมรับค่าที่ไม่มี source
"""
import hashlib
import json
import os
import time

M = "work/metrics.json"


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def write(key, value, source, input_file=None):
    d = json.load(open(M)) if os.path.exists(M) else {}
    d[key] = {"value": value, "source": source,
              "input_sha": _sha(input_file) if input_file and os.path.exists(input_file) else None,
              "t": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(d, open(M, "w"), indent=1, ensure_ascii=False)
    print(f"[metrics] {key} = {value}  ← {source}")


def read():
    d = json.load(open(M)) if os.path.exists(M) else {}
    out = {}
    for k, v in d.items():
        out[k] = (v.get("value"), v.get("source")) if isinstance(v, dict) else (v, "ไม่มีที่มา (พิมพ์มือ)")
    return out
