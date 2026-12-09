# SPDX-License-Identifier: GPL-3.0-or-later
"""Build an rbx-dump-1 scene in Blender: parts, joints, welds, lights, camera and per-frame motion.

Axes: Roblox is Y up and studs; Blender is Z up and metres. A Roblox point (x, y, z) becomes
(x, -z, y) * stud_m. Parts keep Roblox's local axes converted the same way, so a part's Size
(sx, sy, sz) becomes Blender dimensions (sx, sz, sy) * stud_m. Cameras keep Roblox's own local axes,
which already match Blender's camera convention (looks down local -Z, local +Y up).

Joints: a Motor6D becomes two empties between Part0 and Part1 ("J <name>" holds C0, "T <name>" is the
animated Transform), so a block character stays one hierarchy you can pose in Blender. Welded parts ride
on the part they are welded to. Every local transform is solved from world CFrames, so each part lands
exactly where the dump says, whatever its joints held when it was dumped.

Use from a Blender script:  scene = importer.build(dump); importer.apply_motion(scene)
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

STUD_M = 0.28  # metres per stud, Roblox's own conversion (create.roblox.com/docs/physics/units)
CONV = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
CONV_INV = CONV.inverted()

ROUGH = {"SmoothPlastic": 0.35, "Plastic": 0.5, "Neon": 0.5, "Glass": 0.05, "ForceField": 0.3, "Ice": 0.1,
         "Glacier": 0.15, "Marble": 0.3, "Granite": 0.6, "Metal": 0.35, "DiamondPlate": 0.4, "CorrodedMetal": 0.7,
         "Foil": 0.2, "Wood": 0.65, "WoodPlanks": 0.65, "Brick": 0.85, "Cobblestone": 0.85, "Concrete": 0.85,
         "Pavement": 0.85, "Slate": 0.75, "Fabric": 0.95, "Grass": 0.9, "LeafyGrass": 0.9, "Sand": 0.9,
         "Snow": 0.85, "Mud": 0.8, "Ground": 0.9, "Rock": 0.8, "Basalt": 0.8, "Asphalt": 0.85, "Limestone": 0.8,
         "Salt": 0.7, "Sandstone": 0.85, "Pebble": 0.8, "CrackedLava": 0.7, "Cardboard": 0.9, "Carpet": 0.95,
         "CeramicTiles": 0.3, "ClayRoofTiles": 0.7, "RoofShingles": 0.8, "Leather": 0.6, "Plaster": 0.9,
         "Rubber": 0.8}
METALS = {"Metal", "DiamondPlate", "CorrodedMetal", "Foil"}
NEON_STRENGTH = 4.0
FACE_DIR = {"Front": (0, 0, -1), "Back": (0, 0, 1), "Top": (0, 1, 0), "Bottom": (0, -1, 0),
            "Right": (1, 0, 0), "Left": (-1, 0, 0)}


# ------------------------------------------------------------------------------------------- maths
def rbx_matrix(c):
    """12 CFrame components -> 4x4 in Roblox axes and studs, rotation re-orthonormalised."""
    x, y, z, a, b, cc, d, e, f, g, h, i = c
    rot = Matrix(((a, b, cc), (d, e, f), (g, h, i))).to_quaternion().normalized().to_matrix().to_4x4()
    rot.translation = Vector((x, y, z))
    return rot


def _scaled(m, s):
    m = m.copy()
    m.translation = m.translation * s
    return m


def to_blender(m, s=STUD_M):
    """A Roblox transform (world or local) of a part -> the same transform in Blender axes and metres."""
    return CONV @ _scaled(m, s) @ CONV_INV


def camera_to_blender(m, s=STUD_M):
    """A Roblox camera CFrame -> Blender camera matrix_world (the camera keeps its own local axes)."""
    return CONV @ _scaled(m, s)


def point_to_blender(p, s=STUD_M):
    return (CONV @ Vector((p[0] * s, p[1] * s, p[2] * s, 1.0))).to_3d()


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ------------------------------------------------------------------------------------------- materials
def _set(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def _material(cache, color, mat_name, transparency, reflectance):
    key = (tuple(round(v, 4) for v in color), mat_name, round(transparency, 3), round(reflectance, 3))
    if key in cache:
        return cache[key]
    m = bpy.data.materials.new(f"rbx_{mat_name}_{len(cache)}")
    if m.node_tree is None:
        m.use_nodes = True                        # scripted materials had no node tree before Blender 5
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    lin = tuple(srgb_to_linear(v) for v in color)
    rough = ROUGH.get(mat_name, 0.5) * (1.0 - min(1.0, reflectance))
    _set(bsdf, "Base Color", (*lin, 1.0))
    _set(bsdf, "Roughness", rough)
    _set(bsdf, "Metallic", 0.8 if mat_name in METALS else min(1.0, reflectance))
    if mat_name == "Neon":
        _set(bsdf, "Emission Color", (*lin, 1.0))
        _set(bsdf, "Emission Strength", NEON_STRENGTH)
    if transparency > 0:
        _set(bsdf, "Alpha", 1.0 - transparency)
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    m.diffuse_color = (*lin, 1.0 - transparency)      # viewport colour only
    cache[key] = m
    return m


# ------------------------------------------------------------------------------------------- meshes
def _box(bm, dims):
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= dims[0]
        v.co.y *= dims[1]
        v.co.z *= dims[2]


def _cylinder(bm, length, d1, d2, along_x):
    """A cylinder of the given length; along_x puts it on local X (Part cylinders), else on local Z (upright)."""
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.5, radius2=0.5, depth=1.0)
    for v in bm.verts:
        v.co.x *= d1
        v.co.y *= d2
        v.co.z *= length
    if along_x:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))


def _wedge(bm, dims):
    """Roblox WedgePart: full bottom, vertical face at the back (+Z), slope down to the front (-Z)."""
    sx, sy, sz = dims[0], dims[2], dims[1]       # back to Roblox order for readability
    pts = [(-1, -1, -1), (1, -1, -1), (-1, -1, 1), (1, -1, 1), (-1, 1, 1), (1, 1, 1)]
    v = [bm.verts.new((px * sx / 2, -pz * sz / 2, py * sy / 2)) for px, py, pz in pts]
    for face in ((0, 1, 3, 2), (2, 3, 5, 4), (0, 2, 4), (1, 5, 3), (0, 4, 5, 1)):
        bm.faces.new([v[k] for k in face])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _ellipsoid(bm, dims):
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=0.5)
    for v in bm.verts:
        v.co.x *= dims[0]
        v.co.y *= dims[1]
        v.co.z *= dims[2]


def mesh_kind(p):
    """What the importer draws for a part: (kind, Roblox-axes size in studs, note or None)."""
    size, shape, sm = list(p["size"]), p["shape"], p.get("mesh")
    if sm:
        sc = sm.get("scale", [1, 1, 1])
        scaled = [size[i] * sc[i] for i in range(3)]
        t = sm.get("type")
        if t in ("Brick", "Sphere", "Cylinder", "Wedge"):
            return {"Brick": "block", "Sphere": "ellipsoid", "Cylinder": "upright", "Wedge": "wedge"}[t], scaled, None
        if t == "Head":
            return "head", scaled, None
        return "block", size, f"mesh type {t} drawn as its bounding box"
    if shape == "Ball":
        d = min(size)
        return "ellipsoid", [d, d, d], None
    if shape == "Cylinder":
        return "cylinder", size, None
    if shape == "Wedge":
        return "wedge", size, None
    if shape in ("CornerWedge", "Mesh"):
        return "block", size, f"{shape} drawn as its bounding box"
    return "block", size, None


def _mesh(p, s):
    kind, size, note = mesh_kind(p)
    sx, sy, sz = (v * s for v in size)
    dims = (sx, sz, sy)                           # Roblox (x, y, z) -> Blender local (x, -z, y), as sizes
    bm = bmesh.new()
    if kind == "ellipsoid":
        _ellipsoid(bm, dims)
    elif kind == "cylinder":
        d = min(sy, sz)
        _cylinder(bm, sx, d, d, along_x=True)
    elif kind == "upright":
        _cylinder(bm, sy, sx, sz, along_x=False)
    elif kind == "head":                          # a rounded upright cylinder: an approximation of the Head mesh
        d = min(sx, sz)
        _cylinder(bm, sy, d, d, along_x=False)
    elif kind == "wedge":
        _wedge(bm, dims)
    else:
        _box(bm, dims)
    off = (p.get("mesh") or {}).get("offset")
    if off:
        bmesh.ops.translate(bm, verts=bm.verts, vec=(off[0] * s, -off[2] * s, off[1] * s))
    me = bpy.data.meshes.new(f"rbx_{kind}")
    bm.to_mesh(me)
    bm.free()
    round_kind = kind in ("ellipsoid", "cylinder", "upright", "head")
    for poly in me.polygons:
        poly.use_smooth = round_kind and len(poly.vertices) <= 4   # flat caps on cylinders
    return me, kind, note


def _bevel(o, kind, size, s):
    if kind not in ("block", "wedge", "head") or max(size) >= 60:
        return
    b = o.modifiers.new("rbx_bevel", "BEVEL")
    b.width = (0.25 if kind == "head" else 0.06) * min(1.0, min(size)) * s
    b.segments = 3
    b.limit_method = "ANGLE"
    b.harden_normals = kind != "head"
    if kind != "head":
        for poly in o.data.polygons:
            poly.use_smooth = True                # harden_normals keeps the flat faces flat


# ------------------------------------------------------------------------------------------- build
def _empty(name, parent, coll):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.05
    coll.objects.link(e)
    e.parent = parent
    e.matrix_parent_inverse = Matrix.Identity(4)
    return e


def _is_ancestor(a, b):
    """True when a is b or one of b's parents."""
    while b is not None:
        if b is a:
            return True
        b = b.parent
    return False


def build(dump, stud_m=STUD_M, bevel=True, collection_name="Roblox", light_w=60.0):
    """Create every part, joint, weld and light. Returns a dict the other functions take."""
    s = stud_m
    coll = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(coll)
    parts = {p["path"]: p for p in dump["parts"]}
    rest = {path: rbx_matrix(p["cframe"]) for path, p in parts.items()}
    objs, links, notes, cache = {}, [], list(dump.get("warnings") or []), {}
    for path, p in parts.items():
        me, kind, note = _mesh(p, s)
        o = bpy.data.objects.new(p.get("name", path.rsplit(".", 1)[-1])[:60], me)
        o["rbx_path"] = path
        o.data.materials.append(_material(cache, p["color"], p.get("material", "Plastic"),
                                          p.get("transparency", 0.0), p.get("reflectance", 0.0)))
        if p.get("transparency", 0.0) >= 0.999:
            o.hide_render = True
            o.hide_viewport = True
        if bevel:
            _bevel(o, kind, mesh_kind(p)[1], s)
        if note:
            notes.append(f"{path}: {note}")
        coll.objects.link(o)
        objs[path] = o
    joints = {}
    for m in dump.get("motors") or []:
        p0, p1 = objs.get(m["part0"]), objs.get(m["part1"])
        if p0 is None or p1 is None or p1.parent is not None or _is_ancestor(p1, p0):
            notes.append(f"motor {m.get('path')}: skipped (missing part, second joint on Part1, or a loop)")
            continue
        j = _empty(f"J {m['name']}", p0, coll)
        j.matrix_basis = to_blender(rbx_matrix(m["c0"]), s)
        t = _empty(f"T {m['name']}", j, coll)
        t.rotation_mode = "QUATERNION"
        p1.parent = t
        p1.matrix_parent_inverse = Matrix.Identity(4)
        p1.matrix_basis = to_blender(rbx_matrix(m["c1"]), s).inverted()
        c0, c1 = rbx_matrix(m["c0"]), rbx_matrix(m["c1"])
        links.append(("motor", t, (m["part0"], m["part1"], c0.inverted(), c1)))
        joints[m.get("path", m["name"])] = {"motor": m, "joint": j, "transform": t}
    for w in dump.get("welds") or []:
        for child, anchor in ((w["part1"], w["part0"]), (w["part0"], w["part1"])):
            if child not in objs or anchor not in objs or objs[child].parent is not None:
                continue
            if _is_ancestor(objs[child], objs[anchor]):
                continue
            objs[child].parent = objs[anchor]
            objs[child].matrix_parent_inverse = Matrix.Identity(4)
            links.append(("weld", objs[child], (anchor, child)))
            break
    for path, o in objs.items():
        o.rotation_mode = "QUATERNION"
        if o.parent is None:
            links.append(("root", o, path))
    scene = {"objects": objs, "joints": joints, "links": links, "rest": rest, "dump": dump, "stud_m": s,
             "collection": coll, "notes": notes, "lights": [], "camera": None}
    pose(scene, rest)
    scene["lights"] = [_light(lt, objs, coll, s, light_w) for lt in dump.get("lights") or []
                       if lt.get("part") in objs and lt.get("enabled", True)]
    bpy.context.view_layer.update()               # matrix_world is stale until the depsgraph runs
    return scene


def _basis(kind, data, worlds):
    if kind == "root":
        return worlds[data]
    if kind == "motor":
        p0, p1, c0_inv, c1 = data
        return c0_inv @ worlds[p0].inverted() @ worlds[p1] @ c1
    anchor, child = data
    return worlds[anchor].inverted() @ worlds[child]


def pose(scene, worlds):
    """Set every local transform so each part's world matrix equals worlds[path] (Roblox axes)."""
    for kind, obj, data in scene["links"]:
        obj.matrix_basis = to_blender(_basis(kind, data, worlds), scene["stud_m"])


def _light(lt, objs, coll, s, light_w):
    host = objs[lt["part"]]
    kind = {"PointLight": "POINT", "SpotLight": "SPOT", "SurfaceLight": "SPOT"}[lt["class"]]
    ld = bpy.data.lights.new(f"rbx_{lt['class']}", kind)
    ld.color = tuple(srgb_to_linear(v) for v in lt.get("color", (1, 1, 1)))
    ld.energy = light_w * lt.get("brightness", 1.0)     # a starting value, not a match to Roblox
    ld.use_shadow = bool(lt.get("shadows", True))
    ld.shadow_soft_size = 0.1
    if "range" in lt and hasattr(ld, "use_custom_distance"):
        ld.use_custom_distance = True
        ld.cutoff_distance = lt["range"] * s
    if kind == "SPOT":
        ld.spot_size = math.radians(max(1.0, min(180.0, lt.get("angle", 90.0))))
        ld.spot_blend = 0.3
    lo = bpy.data.objects.new(ld.name, ld)
    coll.objects.link(lo)
    lo.parent = host
    lo.matrix_parent_inverse = Matrix.Identity(4)
    local = to_blender(rbx_matrix(lt["offset"]), s) if lt.get("offset") else Matrix.Identity(4)  # an Attachment
    if kind == "SPOT":
        d = Vector(FACE_DIR.get(lt.get("face", "Front"), (0, 0, -1)))
        d_b = Vector((d.x, -d.z, d.y))
        local = local @ d_b.to_track_quat("-Z", "Y").to_matrix().to_4x4()
    lo.matrix_basis = local
    host.visible_shadow = False                   # light from inside a part must not be blocked by that part
    return lo


# ------------------------------------------------------------------------------------------- camera
def vertical_fov(cam):
    """Roblox FieldOfView (degrees) is always the vertical angle, whatever FieldOfViewMode says.

    FieldOfViewMode only picks which angle stays fixed when the window is resized; the diagonal and
    long-axis angles are separate read-only properties in Roblox. So the value is used as it is.
    """
    return float(cam["fov"])


def add_camera(scene, cam=None, name="rbx_camera"):
    """Make the render camera. cam is the dump's camera entry; without one the scene is framed automatically."""
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "VERTICAL"
    cd.clip_start, cd.clip_end = 0.05, 5000.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(co)
    bpy.context.scene.camera = co
    if cam is None:
        cam = auto_camera(scene["dump"])
    co.matrix_world = camera_to_blender(rbx_matrix(cam["cframe"]), scene["stud_m"])
    cd.angle_y = math.radians(vertical_fov(cam))
    scene["camera"] = co
    bpy.context.view_layer.update()
    return co


def auto_camera(dump, fov=40.0):
    """A three-quarter front view that fits every visible part smaller than 200 studs."""
    pts = []
    for p in dump["parts"]:
        if p.get("transparency", 0) >= 0.999 or max(p["size"]) >= 200:
            continue
        m = rbx_matrix(p["cframe"])
        for sx in (-0.5, 0.5):
            for sy in (-0.5, 0.5):
                for sz in (-0.5, 0.5):
                    pts.append(m @ Vector((sx * p["size"][0], sy * p["size"][1], sz * p["size"][2])))
    if not pts:
        pts = [Vector((0, 0, 0))]
    lo = Vector([min(v[i] for v in pts) for i in range(3)])
    hi = Vector([max(v[i] for v in pts) for i in range(3)])
    centre, radius = (lo + hi) / 2, max(0.5, (hi - lo).length / 2)
    eye = centre + Vector((0.7, 0.5, -1.0)).normalized() * radius / math.sin(math.radians(fov) / 2)
    f = (centre - eye).normalized()
    right = f.cross(Vector((0, 1, 0))).normalized()
    up = right.cross(f)
    r = Matrix((right, up, -f)).transposed()
    comps = [*eye, *r[0], *r[1], *r[2]]
    return {"cframe": comps, "fov": fov}


# ------------------------------------------------------------------------------------------- motion
def _fcurves(idb):
    ad = idb.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(f"{idb.name}_motion")
    act = ad.action
    try:
        from bpy_extras import anim_utils
        if ad.action_slot is None:
            ad.action_slot = act.slots.new(id_type=type(idb).__name__.upper(), name=idb.name)
        return anim_utils.action_ensure_channelbag_for_slot(act, ad.action_slot).fcurves
    except (ImportError, AttributeError):
        return act.fcurves


def _key_channels(idb, path, frames, columns):
    """columns[i] is the per-frame value list of channel i of data path `path`; keys are linear."""
    fcs = _fcurves(idb)
    for i, vals in enumerate(columns):
        fc = fcs.find(path, index=i) or fcs.new(path, index=i)
        start = len(fc.keyframe_points)
        fc.keyframe_points.add(len(frames))
        for k, (f, v) in enumerate(zip(frames, vals)):
            kp = fc.keyframe_points[start + k]
            kp.co = (f, v)
            kp.interpolation = "LINEAR"
        fc.update()


def _key_matrices(obj, frames, mats):
    locs, quats, last = [], [], None
    for m in mats:
        loc, q, _ = m.decompose()
        if last is not None and last.dot(q) < 0:
            q.negate()                             # stay on one hemisphere so keys never spin the long way
        last = q
        locs.append(loc)
        quats.append(q)
    obj.rotation_mode = "QUATERNION"
    _key_channels(obj, "location", frames, [[v[i] for v in locs] for i in range(3)])
    _key_channels(obj, "rotation_quaternion", frames, [[q[i] for q in quats] for i in range(4)])


def apply_motion(scene, motion=None, start_frame=1):
    """Key every moving part (and the camera, if the motion has one) once per recorded frame."""
    m = motion if motion is not None else scene["dump"].get("motion")
    if not m:
        return {"frames": 0, "keyed_objects": 0}
    s, tracked, n = scene["stud_m"], m.get("parts") or [], m["frames"]
    frames = [start_frame + f for f in range(n)]
    rows = m.get("cframes") or []
    moving = set(tracked)
    keyed = [(kind, obj, data) for kind, obj, data in scene["links"]
             if (kind == "root" and data in moving) or (kind == "motor" and (data[0] in moving or data[1] in moving))
             or (kind == "weld" and (data[0] in moving or data[1] in moving))]
    mats = {id(obj): [] for _, obj, _ in keyed}
    for f in range(n if tracked else 0):
        worlds = dict(scene["rest"])
        row = rows[f]
        for k, path in enumerate(tracked):
            worlds[path] = rbx_matrix(row[12 * k:12 * k + 12])
        for kind, obj, data in keyed:
            mats[id(obj)].append(to_blender(_basis(kind, data, worlds), s))
    for _, obj, _ in keyed:
        _key_matrices(obj, frames, mats[id(obj)])
    cam_rows = m.get("camera")
    if cam_rows and scene["camera"] is not None:
        co = scene["camera"]
        _key_matrices(co, frames, [camera_to_blender(rbx_matrix(c[:12]), s) for c in cam_rows])
        sensor = co.data.sensor_height
        lens = [sensor / 2 / math.tan(math.radians(c[12]) / 2) for c in cam_rows]
        _key_channels(co.data, "lens", frames, [lens])
    sc = bpy.context.scene
    fps = float(m["fps"])
    sc.render.fps, sc.render.fps_base = round(fps), round(fps) / fps
    sc.frame_start, sc.frame_end = frames[0], frames[-1]
    sc.frame_set(frames[0])
    return {"frames": n, "keyed_objects": len(keyed), "camera_keyed": bool(cam_rows and scene["camera"])}
