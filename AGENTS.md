# 3D model files (user standing rule)

- ALWAYS: whenever a 3D file is touched in chat (loaded, edited, converted, inspected), render a preview image and attach it to the response with the user, using openbot.attach_files_to_response.
- User's 3D files of all types live in `Shared/3D_Models` (glb, gltf, obj, stl, fbx, ply, dae, ...).
- When the user asks to show/display a 3D result, use that folder: render and attach the file or a preview image.
- Browser viewer: http://localhost:8931 (three.js). Server: `3d_viewer/server.py`, port 8931, running detached on this machine.
- If the viewer is unreachable, restart it: `cd 3d_viewer && setsid nohup python3 server.py --port 8931 > /tmp/3dviewer.log 2>&1 &`.

# Repeatable workflows (user standing rule)

When a step produces results that pass the criteria and the rules are clear:
1. Codify it as a script with Thai comments and a summary of the mappings/connections.
2. Test with: normal case, missing data, and malformed data.
3. Only after all tests pass and the user approves, save it as a versioned script with its test cases.
4. Next time the same work comes up, run the saved script. Do not invent a new method yourself.
5. If data appears that the script does not recognize, stop and report to the user.
6. Never embed passwords or personal data in scripts.

# กฎถาวรสำหรับงาน 3D นี้ (user permanent rules)

- ห้ามติดตั้ง Blender: ใช้ได้เฉพาะ Python + numpy, scipy, scikit-image, trimesh, psutil; ถ้าต้องติดตั้งไลบรารีเพิ่มให้หยุดรออนุมัติก่อน
- พิกัด: หน่วยเมตร (หลัง node scale 0.001), Y ขึ้น, หน้า = +Z, หลัง = -Z, เท้าอยู่ที่ Y≈0, สูง 1.71 ม., แกนสมมาตร X=0
- ตรวจ RAM ด้วย psutil ทุกขั้น: ถ้า RSS เกิน 2.5 GB ให้หยุดทันทีแล้วรายงาน; ใช้ res ไม่เกิน 192 และใช้ float32 เสมอ
- ห้ามเขียนทับไฟล์ต้นฉบับหรือ backup_v00: บันทึกงานเป็นเวอร์ชันใหม่ทุกครั้ง (BODY_SDF_v01, v02, ...)
- เรนเดอร์ตรวจด้วย render_audit.py ตัวเดิม กล้อง 4 มุมตำแหน่งเดิม ขนาด 512 solid แล้วรวมเป็นภาพเดียว *_4views.png วางคู่กับ audit_solid_4views.png
- ก่อนรันแต่ละขั้นให้แสดง [ขั้นที่] / [จะทำอะไร] / [คำสั่ง] / [เหตุผล]; หลังรันแสดง output 20 บรรทัดสุดท้าย และบันทึกทั้งหมดลง agent_log.txt
- ขั้นใดนานเกิน 5 นาที หรือผลแย่กว่าเวอร์ชันก่อน ให้ rollback แล้วรายงาน ห้ามแก้วนเอง
- แต่ละ Prompt ให้ทำเฉพาะขอบเขตที่สั่ง ห้ามแตะส่วนอื่น
