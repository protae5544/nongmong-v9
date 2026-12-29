"""inspect_model.py — ตรวจโครงสร้าง GLB ต้นฉบับ (อ่านอย่างเดียว)
แสดง: scene graph, node transform, ชื่อ mesh/prim, จำนวน face/vertex, material, UV, bbox (หน่วยเมตร)
"""
import sys, json
import numpy as np
import trimesh
import psutil

GLB = sys.argv[1] if len(sys.argv) > 1 else "SK_NongMong_V9_fin.glb"


def rss_mb():
    return psutil.Process().memory_info().rss / 1e6


def main():
    scene = trimesh.load(GLB, process=False)
    print("=" * 78)
    print("FILE:", GLB, "| RSS %.0f MB" % rss_mb())
    print("type:", type(scene).__name__)
    if isinstance(scene, trimesh.Scene):
        print("geom count:", len(scene.geometry))
        print("-" * 78)
        print("SCENE GRAPH (name -> parent, transform)")
        dump = scene.graph.to_flattened()
        for name, (T, gname) in dump.items():
            tr = np.array(T)
            sc = np.linalg.norm(tr[:3, 0])
            print(f"  node={name!r:34s} geom={gname!s:24s} scale={sc:.6g} trans={np.round(tr[:3,3],4)}")
    print("-" * 78)
    print(f"{'geom':24s} {'verts':>7s} {'faces':>7s} {'watertight':>10s} {'mat':22s} {'uv':>4s}")
    lines = []
    for name, g in scene.geometry.items():
        uv = "yes" if getattr(g.visual, "uv", None) is not None else "-"
        mat = ""
        try:
            mat = type(g.visual.material).__name__
            if isinstance(g.visual.material, trimesh.visual.material.PBRMaterial):
                mat += " tex" if g.visual.material.baseColorTexture is not None else ""
        except Exception:
            pass
        s = f"{name:24s} {len(g.vertices):7d} {len(g.faces):7d} {str(g.is_watertight):>10s} {mat:22s} {uv:>4s}"
        print(s)
        lines.append(s)
    print("-" * 78)
    b = scene.bounds
    print("scene bounds (raw, as loaded):")
    print(np.round(b, 4))
    print("size:", np.round(b[1] - b[0], 4))
    # world-space bounds of whole scene (applies node transforms)
    for name in list(scene.graph.nodes)[:40]:
        try:
            T = scene.graph.get(name)[0]
        except Exception:
            continue
        print("  node", name, "T=", np.round(np.array(T)[:3, 3], 4))

    # per-geometry world bbox
    print("-" * 78)
    print("WORLD BBOX per geometry:")
    for name in scene.graph.nodes_geometry:
        T, gname = scene.graph[name]
        g = scene.geometry[gname]
        v = trimesh.transform_points(np.asarray(g.vertices, float), T)
        mn, mx = v.min(0), v.max(0)
        print(f"  {gname:22s} min={np.round(mn,4)} max={np.round(mx,4)} faces={len(g.faces)}")
    with open("work/inspect_model.txt", "w") as f:
        f.write("\n".join(lines))
    print("RSS %.0f MB" % rss_mb())


if __name__ == "__main__":
    main()
