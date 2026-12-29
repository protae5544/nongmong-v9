"""list_shells.py — แยกร่างเป็น shell (connected component) ต่อ primitive
บันทึก work/shells_<prim>.json + ตารางสรุป เพื่อใช้ทำ group_assignment.json
"""
import json, sys, os
import numpy as np, trimesh, psutil

GLB = "SK_NongMong_V9_fin.glb"
s = trimesh.load(GLB, process=False)
os.makedirs("work", exist_ok=True)

PRIM_MAP = {}
for idx, n in enumerate(s.graph.nodes_geometry):
    T, gname = s.graph.get(n)
    PRIM_MAP[gname] = idx

summary = {}
for n in s.graph.nodes_geometry:
    T, gname = s.graph.get(n)
    g = s.geometry[gname]
    Tw = s.graph.get(n, s.graph.base_frame)[0]
    m = g.copy()
    m.vertices = trimesh.transform_points(np.asarray(g.vertices, float), Tw)
    m.merge_vertices()
    m.update_faces(m.nondegenerate_faces())
    parts = m.split(only_watertight=False)
    parts = sorted(parts, key=lambda p: (-len(p.faces), p.centroid[1]))
    rows = []
    for i, p in enumerate(parts):
        rows.append(dict(
            prim=gname, comp=i, faces=int(len(p.faces)), verts=int(len(p.vertices)),
            centroid=[round(float(x), 4) for x in p.centroid],
            bmin=[round(float(x), 4) for x in p.bounds[0]],
            bmax=[round(float(x), 4) for x in p.bounds[1]],
            area=round(float(p.area), 6), volume=round(float(abs(p.volume)), 8),
            watertight=bool(p.is_watertight),
            extent=[round(float(x), 4) for x in p.extents],
        ))
    summary[gname] = rows
    with open(f"work/shells_{gname}.json", "w") as f:
        json.dump(rows, f, indent=1)
    print(f"{gname}: {len(rows)} shells -> work/shells_{gname}.json  RSS={psutil.Process().memory_info().rss/1e6:.0f}MB")

with open("work/shells_all.json", "w") as f:
    json.dump(summary, f, indent=1)
