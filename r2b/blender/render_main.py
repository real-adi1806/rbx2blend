# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs inside Blender: import a dump, light it, render a still or frames.

  blender -b --factory-startup --python-exit-code 1 -P r2b/blender/render_main.py -- DUMP --out OUT [options]

The rbx2blend command line builds this call for you. The last line printed is
  R2B_RESULT {json}
with the counts and timings of the run.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from r2b import dumpfile                      # noqa: E402
from r2b.blender import importer              # noqa: E402

DEFAULT_SUN = (0.45, 0.8, -0.4)               # Roblox axes: up and towards the default camera side
SKY = (0.62, 0.72, 0.85)


def parse(argv):
    p = argparse.ArgumentParser(prog="render_main.py")
    p.add_argument("dump")
    p.add_argument("--motion", help="a separate motion file")
    p.add_argument("--out", required=True, help="a .png for a still, or a folder for frames")
    p.add_argument("--still", type=int, help="frame to render as a still (default: the first)")
    p.add_argument("--anim", action="store_true", help="render every motion frame (or --frames) into --out")
    p.add_argument("--frames", nargs=2, type=int, metavar=("FIRST", "LAST"))
    p.add_argument("--res", nargs=2, type=int, default=(960, 540), metavar=("W", "H"))
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--engine", choices=("eevee", "cycles"), default="eevee")
    p.add_argument("--stud", type=float, default=importer.STUD_M, help="metres per stud")
    p.add_argument("--light-w", type=float, default=60.0, help="watts per unit of Roblox light Brightness")
    p.add_argument("--sun", type=float, default=1.5, help="sun strength per unit of Lighting.Brightness")
    p.add_argument("--sky", nargs=3, type=float, default=SKY, metavar=("R", "G", "B"))
    p.add_argument("--exposure", type=float, default=0.0)
    p.add_argument("--no-bevel", action="store_true")
    p.add_argument("--save-blend", help="also save the scene as a .blend file")
    return p.parse_args(argv)


def setup_render(sc, a):
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = a.res[0], a.res[1], 100
    if a.engine == "cycles":
        r.engine = "CYCLES"
        sc.cycles.samples = a.samples
        sc.cycles.use_denoising = True
    else:
        engines = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
        r.engine = next(e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if e in engines)
        sc.eevee.taa_render_samples = a.samples
    try:
        sc.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    sc.view_settings.exposure = a.exposure
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"


def light_scene(sc, dump, a):
    """World colour and a sun from the dump's Lighting entry (or a default afternoon sun)."""
    lt = dump.get("lighting") or {}
    brightness = float(lt.get("brightness", 2.0))
    d = Vector(lt.get("sun_direction") or DEFAULT_SUN).normalized()
    night = d.y < 0
    w = bpy.data.worlds.new("rbx_sky")
    sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*a.sky, 1.0)
    bg.inputs["Strength"].default_value = 0.15 if night else 0.8
    sd = bpy.data.lights.new("rbx_sun", "SUN")
    sd.energy = a.sun * brightness * (0.05 if night else 1.0)
    sd.angle = math.radians(2.0)
    so = bpy.data.objects.new("rbx_sun", sd)
    sc.collection.objects.link(so)
    toward_sun = Vector((d.x, -d.z, d.y))     # Roblox axes -> Blender axes
    so.rotation_mode = "QUATERNION"
    so.rotation_quaternion = toward_sun.to_track_quat("Z", "Y")
    return {"sun_energy": round(sd.energy, 3), "night": night}


def main():
    a = parse(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    t0 = time.time()
    dump = dumpfile.load(a.dump, a.motion)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    setup_render(sc, a)
    scene = importer.build(dump, stud_m=a.stud, bevel=not a.no_bevel, light_w=a.light_w)
    importer.add_camera(scene, dump.get("camera"))
    motion = importer.apply_motion(scene)
    sun = light_scene(sc, dump, a)
    info = {"dump": Path(a.dump).name, "objects": len(scene["objects"]), "joints": len(scene["joints"]),
            "lights": len(scene["lights"]), "motion": motion, "sun": sun, "engine": sc.render.engine,
            "res": list(a.res), "samples": a.samples, "notes": scene["notes"][:20], "setup_s": round(time.time() - t0, 2)}
    if a.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.save_blend).resolve()))
        info["blend"] = Path(a.save_blend).name
    t1 = time.time()
    out = Path(a.out)
    if a.anim:
        first, last = a.frames if a.frames else (sc.frame_start, sc.frame_end)
        if not motion["frames"] and not a.frames:
            first = last = sc.frame_start             # nothing moves: one frame, not Blender's default 250
            info["notes"].append("no motion in the dump: rendered one frame")
        out.mkdir(parents=True, exist_ok=True)
        sc.frame_start, sc.frame_end = first, last
        sc.render.filepath = str(out.resolve() / "f_")
        bpy.ops.render.render(animation=True)
        info["frames_written"] = len(list(out.glob("f_*.png")))
        info["fps"] = sc.render.fps / sc.render.fps_base
    else:
        sc.frame_set(a.still if a.still is not None else sc.frame_start)
        out.parent.mkdir(parents=True, exist_ok=True)
        sc.render.filepath = str(out.resolve())
        bpy.ops.render.render(write_still=True)
        info["still"] = out.name
    info["render_s"] = round(time.time() - t1, 2)
    print("R2B_RESULT " + json.dumps(info))


if __name__ == "__main__":
    main()
