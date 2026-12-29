"""watchdog.py — แจ้งเตือนผ่าน GitHub ถ้า agent ไม่ขยับเกิน 3 นาที
หลักการ: agent ต้อง touch work/.heartbeat ทุกขั้น ถ้า mtime เก่าเกิน STALL วินาที
        → เปิด GitHub issue 1 ครั้งแล้วจบ (ไม่สแปม)
"""
import os
import subprocess
import sys
import time

HB = "work/.heartbeat"
LOG = "work/watchdog.log"
STALL = int(os.environ.get("STALL", "180"))
POLL = int(os.environ.get("POLL", "15"))


def log(s):
    with open(LOG, "a") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {s}\n")


log(f"watchdog start: stall={STALL}s poll={POLL}s")
while True:
    time.sleep(POLL)
    try:
        age = time.time() - os.path.getmtime(HB)
    except OSError:
        age = 1e9
    if age <= STALL:
        continue
    body = (
        f"Agent ไม่มีการเคลื่อนไหว {age/60:.1f} นาที (เกณฑ์ {STALL/60:.0f} นาที)\n\n"
        f"- heartbeat: `{HB}`\n"
        f"- ไฟล์ล่าสุดที่แตะ: {subprocess.run(['bash','-lc','ls -lt --time-style=+%H:%M:%S work/ renders/ 2>/dev/null | head -5'],capture_output=True,text=True).stdout}\n"
        f"- branch: {subprocess.run(['git','rev-parse','--abbrev-ref','HEAD'],capture_output=True,text=True).stdout.strip()}\n\n"
        f"ตรวจ: งานอาจค้าง/ตายกลางขั้น — ดู `agent_log.txt` กับ `work/watchdog.log`"
    )
    r = subprocess.run(
        ["gh", "issue", "create", "--title", f"[ALERT] agent stalled {age/60:.0f} min",
         "--body", body, "--label", "agent-alert"],
        capture_output=True, text=True)
    if r.returncode != 0:
        r2 = subprocess.run(
            ["gh", "issue", "create", "--title", f"[ALERT] agent stalled {age/60:.0f} min",
             "--body", body], capture_output=True, text=True)
        log(f"issue (no label) rc={r2.returncode} out={r2.stdout.strip()[:200]} err={r2.stderr.strip()[:200]}")
    else:
        log(f"issue rc=0 out={r.stdout.strip()[:200]}")
    log("watchdog fired — exit")
    break
