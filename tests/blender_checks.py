# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks that run inside Blender. tests/test_blender.py starts them; by hand:

  blender -b --factory-startup --python-exit-code 1 -P tests/blender_checks.py

Expected positions are worked out here from the JSON with the plain-Python CFrame class and the axis
rule written out by hand, (x, y, z) studs -> (x, -z, y) * 0.28 m, not with the importer's own functions.
The worst errors found are printed on a line starting with MEASURED.
"""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from r2b.blender import importer, render_main  # noqa: E402
from r2b.cframe import CFrame  # noqa: E402

S = 0.28
POS_TOL_M = 1e-4            # 0.1 mm
CENTRE_TOL = 1e-4           # share of the frame
DUMP = json.loads((ROOT / "examples" / "example.json").read_text())
MEASURED = {}


def blender_point(p):
    return Vector((p[0] * S, -p[2] * S, p[1] * S))


def corners(size):
    return [(sx * size[0] / 2, sy * size[1] / 2, sz * size[2] / 2) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]


def worst_corner_error(obj, cframe, size):
    """Largest distance between where the part's corners are and where the dump puts them, in metres."""
    rbx = CFrame.from_components(cframe)
    worst = 0.0
    for c in corners(size):
        local_b = Vector((c[0] * S, -c[2] * S, c[1] * S))
        worst = max(worst, ((obj.matrix_world @ local_b) - blender_point(rbx.point(c))).length)
    return worst


def note(key, value):
    MEASURED[key] = max(MEASURED.get(key, 0.0), value)


def fresh(dump=DUMP, motion=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = importer.build(dump)
    importer.add_camera(scene, dump.get("camera"))
    if motion:
        importer.apply_motion(scene)
    return scene


class Import(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = fresh(motion=False)

    def test_object_counts(self):
        objs = self.scene["collection"].objects
        meshes = [o for o in objs if o.type == "MESH"]
        self.assertEqual(len(meshes), len(DUMP["parts"]))
        self.assertEqual(sum(1 for o in meshes if o.hide_render), 2)
        self.assertEqual(sum(1 for o in objs if o.type == "EMPTY"), 2 * len(DUMP["motors"]))
        self.assertEqual(sum(1 for o in objs if o.type == "LIGHT"), len(DUMP["lights"]))

    def test_every_part_lands_where_the_dump_says(self):
        for p in DUMP["parts"]:
            err = worst_corner_error(self.scene["objects"][p["path"]], p["cframe"], p["size"])
            note("rest_corner_error_mm", err * 1000)
            self.assertLess(err, POS_TOL_M, p["path"])

    def test_yaw_becomes_a_turn_about_blender_z(self):
        ramp = self.scene["objects"]["Workspace.Ramp"].matrix_world
        e = ramp.to_euler()
        self.assertAlmostEqual(math.degrees(e.z), 30.0, places=4)
        self.assertAlmostEqual(e.x, 0.0, places=6)
        self.assertAlmostEqual(e.y, 0.0, places=6)
        for got, want in zip(ramp.translation, (-10 * S, -5 * S, 1.5 * S)):
            self.assertAlmostEqual(got, want, places=6)

    def test_mesh_sizes(self):
        def dims(name):
            vs = [v.co for v in self.scene["objects"][name].data.vertices]
            return [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
        checks = {"Workspace.Ramp": (6, 8, 3), "Workspace.Barrel": (4, 2.4, 2.4), "Workspace.Ball": (2.4, 2.4, 2.4),
                  "Workspace.Crate": (2.4, 2.4, 2.4), "Workspace.Bush": (3, 2.4, 2), "Workspace.Pot": (2, 2, 1.6)}
        for name, want in checks.items():
            for got, w in zip(dims(name), want):
                self.assertAlmostEqual(got, w * S, places=5, msg=name)

    def test_upright_pole_and_wedge_slope(self):
        pole = self.scene["objects"]["Workspace.Lamp.Pole"]
        zs = [(pole.matrix_world @ v.co).z for v in pole.data.vertices]
        self.assertAlmostEqual(max(zs) - min(zs), 6 * S, places=5)
        ramp = self.scene["objects"]["Workspace.Ramp"].data
        top = [v.co for v in ramp.vertices if v.co.z > 0]
        self.assertTrue(top and all(v.y < 0 for v in top), "the wedge's high edge should be at Roblox +Z (back)")

    def test_camera_matches_the_dump(self):
        sc, cam = bpy.context.scene, self.scene["camera"]
        sc.frame_set(1)
        self.assertAlmostEqual(math.degrees(cam.data.angle_y), 40.0, places=5)
        eye = blender_point(DUMP["camera"]["cframe"][:3])
        self.assertLess((cam.matrix_world.translation - eye).length, POS_TOL_M)
        target = world_to_camera_view(sc, cam, blender_point((0, 3.2, 1)))
        note("camera_centre_error", max(abs(target.x - 0.5), abs(target.y - 0.5)))
        self.assertLess(abs(target.x - 0.5), CENTRE_TOL)
        self.assertLess(abs(target.y - 0.5), CENTRE_TOL)
        self.assertGreater(target.z, 0)

    def test_spot_light_points_down(self):
        spot = next(o for o in self.scene["lights"] if o.data.type == "SPOT")
        d = spot.matrix_world.to_3x3() @ Vector((0, 0, -1))
        self.assertAlmostEqual(d.z, -1.0, places=6)
        self.assertFalse(self.scene["objects"]["Workspace.Lamp.Bulb"].visible_shadow)

    def test_mesh_kinds(self):
        kind = importer.mesh_kind
        base = {"size": [2, 1, 1], "shape": "Block"}
        self.assertEqual(kind(dict(base, mesh={"type": "Head", "scale": [1.25] * 3}))[:2], ("head", [2.5, 1.25, 1.25]))
        self.assertEqual(kind(dict(base, mesh={"type": "FileMesh"}))[0], "block")
        self.assertIn("bounding box", kind(dict(base, mesh={"type": "FileMesh"}))[2])
        self.assertIn("bounding box", kind(dict(base, shape="CornerWedge"))[2])


class Motion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = fresh(motion=True)

    def test_scene_timing(self):
        sc = bpy.context.scene
        self.assertEqual((sc.frame_start, sc.frame_end), (1, 48))
        self.assertAlmostEqual(sc.render.fps / sc.render.fps_base, 24.0)

    def test_tracked_parts_follow_every_recorded_frame(self):
        m, sizes = DUMP["motion"], {p["path"]: p["size"] for p in DUMP["parts"]}
        sc = bpy.context.scene
        for f in range(m["frames"]):
            sc.frame_set(1 + f)
            for k, path in enumerate(m["parts"]):
                err = worst_corner_error(self.scene["objects"][path], m["cframes"][f][12 * k:12 * k + 12], sizes[path])
                note("motion_corner_error_mm", err * 1000)
                self.assertLess(err, POS_TOL_M, f"{path} at frame {1 + f}")

    def test_in_between_frames_do_not_spin_the_long_way(self):
        # halfway between two recorded frames every corner should sit near the middle of its two recorded
        # positions; a key pair on opposite quaternion signs would swing it far off (or shrink the part)
        m, sizes = DUMP["motion"], {p["path"]: p["size"] for p in DUMP["parts"]}
        sc = bpy.context.scene
        for f in range(m["frames"] - 1):
            sc.frame_set(1 + f, subframe=0.5)
            for k, path in enumerate(m["parts"]):
                a = CFrame.from_components(m["cframes"][f][12 * k:12 * k + 12])
                b = CFrame.from_components(m["cframes"][f + 1][12 * k:12 * k + 12])
                obj = self.scene["objects"][path]
                for c in corners(sizes[path]):
                    mid = (blender_point(a.point(c)) + blender_point(b.point(c))) / 2
                    got = obj.matrix_world @ Vector((c[0] * S, -c[2] * S, c[1] * S))
                    note("halfway_corner_offset_mm", (got - mid).length * 1000)
                    self.assertLess((got - mid).length, 0.05, f"{path} between frames {1 + f} and {2 + f}")

    def test_untracked_parts_stay_put(self):
        sc = bpy.context.scene
        sc.frame_set(48)
        moving = set(DUMP["motion"]["parts"])
        for p in DUMP["parts"]:
            if p["path"] not in moving:
                self.assertLess(worst_corner_error(self.scene["objects"][p["path"]], p["cframe"], p["size"]), POS_TOL_M)

    def test_the_arm_really_rises(self):
        sc, arm = bpy.context.scene, self.scene["objects"]["Workspace.Robot.ArmR"]
        sc.frame_set(1)
        low = arm.matrix_world.translation.z
        sc.frame_set(20)
        self.assertGreater(arm.matrix_world.translation.z - low, 1.0 * S)   # more than a stud higher

    def test_camera_follows_its_route(self):
        sc, cam = bpy.context.scene, self.scene["camera"]
        for f in (1, 24, 48):
            sc.frame_set(f)
            row = DUMP["motion"]["camera"][f - 1]
            self.assertLess((cam.matrix_world.translation - blender_point(row[:3])).length, POS_TOL_M)
            self.assertAlmostEqual(math.degrees(cam.data.angle_y), row[12], places=4)
            t = world_to_camera_view(sc, cam, blender_point((0, 3.2, 1)))
            note("camera_centre_error", max(abs(t.x - 0.5), abs(t.y - 0.5)))
            self.assertLess(max(abs(t.x - 0.5), abs(t.y - 0.5)), CENTRE_TOL)


class FieldOfView(unittest.TestCase):
    def test_field_of_view_is_vertical_in_every_mode(self):
        # Roblox's FieldOfView is the vertical angle; FieldOfViewMode must not change it.
        for mode in ("Vertical", "Diagonal", "MaxAxis"):
            cam = dict(DUMP["camera"], fov=70.0, fov_mode=mode, viewport=[1920, 1080])
            self.assertAlmostEqual(importer.vertical_fov(cam), 70.0, places=9, msg=mode)
            d = dict(DUMP, camera=cam)
            scene = fresh(d, motion=False)
            self.assertAlmostEqual(math.degrees(scene["camera"].data.angle_y), 70.0, places=4, msg=mode)


class Minimal(unittest.TestCase):
    def test_world_matrices_are_current_right_after_build(self):
        # no frame_set or depsgraph update here: build() itself must leave matrix_world right,
        # or a script reading positions straight after an import sees stale values for jointed parts
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = importer.build(DUMP)
        for p in DUMP["parts"]:
            self.assertLess(worst_corner_error(scene["objects"][p["path"]], p["cframe"], p["size"]), POS_TOL_M, p["path"])

    def test_a_dump_with_only_parts_imports_and_frames_itself(self):
        dump = {"format": "rbx-dump-1", "parts": [
            {"path": "Workspace.A", "shape": "Block", "size": [4, 1, 2], "cframe": [0, 0.5, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1],
             "color": [1, 0, 0]},
            {"path": "Workspace.B", "shape": "Mesh", "size": [2, 2, 2], "cframe": [3, 1, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1],
             "color": [0, 0, 1]}]}
        scene = fresh(dump, motion=False)
        self.assertEqual(len(scene["objects"]), 2)
        self.assertTrue(any("bounding box" in n for n in scene["notes"]))
        sc, cam = bpy.context.scene, scene["camera"]
        for p in dump["parts"]:
            v = world_to_camera_view(sc, cam, blender_point(p["cframe"][:3]))
            self.assertTrue(0 < v.x < 1 and 0 < v.y < 1 and v.z > 0, p["path"])


class Render(unittest.TestCase):
    def test_a_tiny_render_has_a_picture_in_it(self):
        fresh(motion=True)
        sc = bpy.context.scene
        render_main.light_scene(sc, DUMP, render_main.parse(["example.json", "--out", "unused.png"]))
        sc.render.engine = "BLENDER_EEVEE"
        sc.eevee.taa_render_samples = 1
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 96, 54, 100
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "tiny.png"
            sc.render.filepath = str(out)
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(str(out))
            px = list(img.pixels)
        lum = [0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px), 4)]
        mean = sum(lum) / len(lum)
        spread = math.sqrt(sum((x - mean) ** 2 for x in lum) / len(lum))
        MEASURED["tiny_render_luma_mean"] = round(mean, 4)
        MEASURED["tiny_render_luma_sd"] = round(spread, 4)
        self.assertGreater(spread, 0.02)      # not a blank frame


if __name__ == "__main__":
    result = unittest.main(argv=["blender_checks"], exit=False, verbosity=2).result
    print("MEASURED " + json.dumps({k: (round(v, 6) if isinstance(v, float) else v) for k, v in MEASURED.items()}))
    sys.exit(0 if result.wasSuccessful() else 1)
