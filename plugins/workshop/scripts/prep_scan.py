"""Turn a downloaded 3D scan (a museum's sculpture, a fossil, a statue) into a printable STL, headless in Blender:
one closed solid at the size you choose, with a flat base, a sensible triangle count, and a report of what it did.

    S="${CLAUDE_PLUGIN_ROOT}/scripts/prep_scan.py"
    blender -b --python-exit-code 1 -P "$S" -- scan.glb --height 150                 # 150 mm tall, beside the scan
    blender -b --python-exit-code 1 -P "$S" -- scan.obj --height 120 --cut 2 --rotate 90,0,0 --out bust.stl
    blender -b --python-exit-code 1 -P "$S" -- scan.ply --scale 1000 --triangles 300000   # metres to mm, as is

It reads STL, OBJ, PLY, glTF/GLB and USD/USDZ. Then, in order:
1. joins every mesh into one, drops materials, and merges vertices split along texture seams (glTF splits them);
2. turns it by --rotate (degrees about x, y, z), then scales it to --height mm tall, or by --scale;
3. drops loose floaters smaller than --min-part of the whole (photogrammetry leaves specks);
4. cuts the bottom --cut mm off flat, so it stands, and fills every hole, the cut and an open underside included;
5. if it still isn't one closed surface, rebuilds it as a solid from voxels of --voxel mm (detail finer than that
   goes; the default is the longest side / 800, at least 0.15 mm);
6. decimates it to at most --triangles, and puts it on the bed (lowest point at z 0, centred on x and y).

Writes <scan>-print.stl (or --out) and a JSON report beside it: sizes, triangles, whether it is closed, its volume,
the base it stands on and whether its centre of mass is over that base, and whether it fits the bed. The scan is
untrusted input: keep it in its own scratch folder; this script never writes into a git repository. Everything in the
model is in millimetres once it is scaled: Blender's units are taken as millimetres throughout.
"""

import argparse
import json
import math
import sys
from pathlib import Path

IMPORTERS = {
    ".stl": "stl",
    ".obj": "obj",
    ".ply": "ply",
    ".glb": "gltf",
    ".gltf": "gltf",
    ".usd": "usd",
    ".usda": "usd",
    ".usdc": "usd",
    ".usdz": "usd",
}
BED = (256.0, 256.0, 261.0)  # the X2D's printable_area and printable_height, from its machine preset
TRIANGLES = 400_000  # Bambu Studio slices this many quickly; detail finer than a 0.4 mm nozzle draws is lost anyway
MIN_VOXEL = 0.15  # mm: finer than a 0.4 mm nozzle and 0.12 mm layers can show
VOXELS_ALONG = 800  # the default voxel is the longest side / this


def git_root(path):
    p = Path(path).resolve()
    for d in (p, *p.parents):
        if (d / ".git").exists():
            return d
    return None


def triple(text):
    try:
        values = tuple(float(v) for v in text.split(","))
    except ValueError:
        values = ()
    if len(values) != 3:
        raise argparse.ArgumentTypeError("three numbers separated by commas, such as 90,0,0")
    return values


def positive(text):
    try:
        v = float(text)
    except ValueError:
        v = 0.0
    if v <= 0:
        raise argparse.ArgumentTypeError("a number above 0")
    return v


def parse(argv):
    p = argparse.ArgumentParser(prog="prep_scan.py", description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("scan", metavar="SCAN", help="the downloaded mesh: " + ", ".join(sorted(IMPORTERS)))
    size = p.add_mutually_exclusive_group(required=True)
    size.add_argument("--height", type=positive, metavar="MM", help="scale it to this many mm tall (after --rotate)")
    size.add_argument("--scale", type=positive, metavar="F", help="multiply its units by F to get mm (1000: metres)")
    p.add_argument("--rotate", type=triple, default=(0.0, 0.0, 0.0), metavar="X,Y,Z",
                   help="degrees about x, y and z, applied in that order before scaling (0,0,0)")
    p.add_argument("--cut", type=float, default=0.0, metavar="MM", help="cut this much off the bottom, flat (0)")
    p.add_argument("--min-part", type=float, default=0.02, metavar="FRACTION",
                   help="drop loose parts smaller than this fraction of the whole's size (0.02; 0 keeps them all)")
    p.add_argument("--voxel", type=positive, metavar="MM",
                   help=f"voxel size for rebuilding an open scan as a solid (longest side / {VOXELS_ALONG}, "
                   f"at least {MIN_VOXEL})")
    p.add_argument("--remesh", action="store_true", help="rebuild it from voxels even if it is already closed")
    p.add_argument("--triangles", type=int, default=TRIANGLES, metavar="N", help=f"at most this many ({TRIANGLES})")
    p.add_argument("--bed", type=triple, default=BED, metavar="X,Y,Z", help="the printer's volume in mm (the X2D's)")
    p.add_argument("--out", metavar="FILE.stl", help="where the STL goes (default: <scan>-print.stl beside the scan)")
    args = p.parse_args(argv)
    if Path(args.scan).suffix.lower() not in IMPORTERS:
        p.error(f"{args.scan}: not one of {', '.join(sorted(IMPORTERS))}")
    if args.cut < 0 or args.triangles < 1000 or not 0 <= args.min_part < 1:
        p.error("--cut is at least 0, --triangles at least 1000, --min-part from 0 up to 1")
    return args


def outputs(args):
    """The STL and report paths; SystemExit if they are inside a git repository."""
    scan = Path(args.scan).resolve()
    stl = Path(args.out).resolve() if args.out else scan.with_name(f"{scan.stem}-print.stl")
    root = git_root(stl.parent)
    if root is not None:
        raise SystemExit(f"prep_scan.py: {stl.parent} is inside the git repository {root}; write the STL into a "
                         "scratch folder (--out)")
    return stl, stl.with_suffix(".json")


def scale_factor(args, height):
    """Source units to mm: --scale as given, or what makes `height` (the turned scan's) --height mm."""
    if args.scale:
        return args.scale
    if height <= 0:
        raise SystemExit("prep_scan.py: the scan has no height to scale")
    return args.height / height


def default_voxel(size):
    return max(MIN_VOXEL, max(size) / VOXELS_ALONG)


def decimate_ratio(count, limit):
    return 1.0 if count <= limit else limit / count


def hull(points):
    """The convex hull of 2D points, counter-clockwise (Andrew's monotone chain)."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def inside(point, polygon):
    """Whether a 2D point is inside (or on) a counter-clockwise convex polygon."""
    if len(polygon) < 3:
        return False
    x, y = point
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        if (bx - ax) * (y - ay) - (by - ay) * (x - ax) < -1e-9:
            return False
    return True


def solid_centroid(triangles):
    """Volume and centre of mass of a closed triangle mesh (signed tetrahedra from the origin)."""
    vol, cx, cy, cz = 0.0, 0.0, 0.0, 0.0
    for a, b, c in triangles:
        v = (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
             + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
        vol += v
        cx += v * (a[0] + b[0] + c[0]) / 4.0
        cy += v * (a[1] + b[1] + c[1]) / 4.0
        cz += v * (a[2] + b[2] + c[2]) / 4.0
    if abs(vol) < 1e-12:
        return 0.0, (0.0, 0.0, 0.0)
    return vol, (cx / vol, cy / vol, cz / vol)


def fits(size, bed):
    return all(s <= b for s, b in zip(size, bed, strict=True))


# --- inside Blender ------------------------------------------------------------------------------------------------


def load(path):
    import bpy

    kind = IMPORTERS[path.suffix.lower()]
    if kind == "stl":
        bpy.ops.wm.stl_import(filepath=str(path))
    elif kind == "obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif kind == "ply":
        bpy.ops.wm.ply_import(filepath=str(path))
    elif kind == "gltf":
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        bpy.ops.wm.usd_import(filepath=str(path))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit(f"prep_scan.py: {path.name} has no mesh in it")
    deps = bpy.context.evaluated_depsgraph_get()
    joined = bpy.data.meshes.new("scan")
    import bmesh

    bm = bmesh.new()
    for ob in meshes:  # each mesh in world space, so parents' and instances' transforms are kept
        part = bmesh.new()
        part.from_object(ob, deps)
        part.transform(ob.matrix_world)
        tmp = bpy.data.meshes.new("part")
        part.to_mesh(tmp)
        part.free()
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    bm.to_mesh(joined)
    bm.free()
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    ob = bpy.data.objects.new("scan", joined)
    bpy.context.scene.collection.objects.link(ob)
    joined.materials.clear()
    return ob


def stats(bm):
    from mathutils import Vector

    lo = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
    hi = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    open_edges = sum(1 for e in bm.edges if not e.is_manifold)
    return lo, hi, tris, open_edges


def parts(bm):
    """Connected pieces, as lists of vertices."""
    seen, pieces = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, piece = [v], []
        seen.add(v)
        while stack:
            u = stack.pop()
            piece.append(u)
            for e in u.link_edges:
                w = e.other_vert(u)
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        pieces.append(piece)
    return pieces


def apply_modifier(ob, kind, **settings):
    import bpy

    mod = ob.modifiers.new(kind.lower(), kind)
    for k, v in settings.items():
        setattr(mod, k, v)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def prepare(args):
    import bmesh
    import bpy
    from mathutils import Euler, Matrix

    stl, report_path = outputs(args)
    scan = Path(args.scan).resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load(scan)
    report = {"scan": scan.name, "steps": []}

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    lo, hi, tris, open_edges = stats(bm)
    report["source"] = {"size_units": [round(v, 4) for v in hi - lo], "triangles": tris, "open_edges": open_edges}
    merge = (hi - lo).length * 1e-6
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
    report["steps"].append(f"merged {before - len(bm.verts)} vertices split along seams")

    turn = Euler(tuple(math.radians(a) for a in args.rotate), "XYZ").to_matrix().to_4x4()
    bm.transform(turn)
    lo, hi, *_ = stats(bm)
    factor = scale_factor(args, hi.z - lo.z)
    bm.transform(Matrix.Scale(factor, 4))
    report["steps"].append(f"turned {list(args.rotate)} degrees and scaled by {factor:.6g} to mm")

    pieces = parts(bm)
    lo, hi, *_ = stats(bm)
    whole = (hi - lo).length
    dropped = 0
    if args.min_part > 0 and len(pieces) > 1:
        small = []
        for piece in pieces:
            xs, ys, zs = ([v.co[i] for v in piece] for i in range(3))
            span = math.dist((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))
            if span < args.min_part * whole:
                small.extend(piece)
        dropped = len(small)
        if small:
            bmesh.ops.delete(bm, geom=small, context="VERTS")
    report["steps"].append(f"{len(pieces)} loose part(s); dropped {dropped} vertices in floaters")

    lo, hi, *_ = stats(bm)
    if args.cut > 0:
        z = lo.z + args.cut
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1), clear_inner=True)
        report["steps"].append(f"cut {args.cut} mm off the bottom")
    boundary = [e for e in bm.edges if e.is_boundary]
    if boundary:
        bmesh.ops.holes_fill(bm, edges=boundary, sides=0)
        report["steps"].append(f"filled the holes along {len(boundary)} open edges")
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    *_, open_edges = stats(bm)
    lo, hi, *_ = stats(bm)
    bm.free()

    if open_edges or args.remesh:
        voxel = args.voxel or default_voxel(tuple(hi - lo))
        apply_modifier(ob, "REMESH", mode="VOXEL", voxel_size=voxel, adaptivity=0.0)
        report["steps"].append(f"rebuilt as a solid from {voxel:.3g} mm voxels ({open_edges} edges were open)")

    count = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    ratio = decimate_ratio(count, args.triangles)
    if ratio < 1:
        apply_modifier(ob, "DECIMATE", decimate_type="COLLAPSE", ratio=ratio, use_collapse_triangulate=True)
        report["steps"].append(f"decimated {count} triangles by {ratio:.3g}")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lo, hi, tris, open_edges = stats(bm)
    shift = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    bm.transform(shift)
    triangles = [tuple(tuple(v.co) for v in f.verts) for f in bm.faces]
    volume, com = solid_centroid(triangles)
    base = [f for f in bm.faces if f.normal.z < -0.999 and max(v.co.z for v in f.verts) < 0.05]
    footprint = hull([(round(v.co.x, 4), round(v.co.y, 4)) for f in base for v in f.verts])
    base_area = sum(f.calc_area() for f in base)
    size = [round(v, 2) for v in hi - lo]
    bm.to_mesh(ob.data)
    bm.free()

    stl.parent.mkdir(parents=True, exist_ok=True)
    for o in bpy.data.objects:
        o.select_set(o == ob)
    bpy.ops.wm.stl_export(filepath=str(stl), export_selected_objects=True, global_scale=1.0, ascii_format=False)
    report.update({
        "stl": stl.name,
        "size_mm": size,
        "triangles": tris,
        "closed": open_edges == 0,
        "open_edges": open_edges,
        "volume_cm3": round(abs(volume) / 1000, 2),
        "base_mm2": round(base_area, 1),
        "stands": inside(com[:2], footprint),
        "centre_of_mass_mm": [round(v, 1) for v in com],
        "fits_bed": fits(size, args.bed),
    })
    report_path.write_text(json.dumps(report, indent=1) + "\n")
    for step in report["steps"]:
        print(f"prep_scan.py: {step}")
    print(f"prep_scan.py: wrote {stl} ({size[0]} x {size[1]} x {size[2]} mm, {tris} triangles, "
          f"{'closed' if open_edges == 0 else f'{open_edges} open edges'}, {report['volume_cm3']} cm3; "
          f"base {report['base_mm2']} mm2, {'stands' if report['stands'] else 'does NOT stand on its base'}; "
          f"{'fits' if report['fits_bed'] else 'does NOT fit'} the bed) and {report_path.name}")
    return 0 if open_edges == 0 else 1


if __name__ == "__main__":
    sys.exit(prepare(parse(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])))
