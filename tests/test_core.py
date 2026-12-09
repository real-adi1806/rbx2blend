# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests that need only Python: CFrame maths, the dump checker, the example file, the receiver."""
import copy
import json
import math
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from r2b import dumpfile, receiver  # noqa: E402
from r2b.cframe import CFrame, is_rotation  # noqa: E402

EXAMPLE = ROOT / "examples" / "example.json"


class CFrameMaths(unittest.TestCase):
    def test_angles_make_a_rotation(self):
        self.assertTrue(is_rotation(CFrame.angles(0.3, -1.2, 2.0).r))

    def test_yaw_turns_x_towards_minus_z(self):
        # Roblox CFrame.Angles(0, 90deg, 0) turns +X to -Z (a turn to the left, seen from above)
        x_axis = CFrame.angles(0, math.pi / 2, 0).point((1, 0, 0))
        for got, want in zip(x_axis, (0, 0, -1)):
            self.assertAlmostEqual(got, want, places=9)

    def test_inverse_undoes(self):
        c = CFrame((1, 2, 3)) * CFrame.angles(0.4, 0.5, 0.6)
        back = (c * c.inverse()).components(9)
        self.assertEqual(back, [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1])

    def test_look_at_points_the_look_vector(self):
        c = CFrame.look_at((10, 5, -20), (0, 3, 0))
        d = [b - a for a, b in zip((10, 5, -20), (0, 3, 0))]
        n = math.sqrt(sum(v * v for v in d))
        for got, want in zip(c.look_vector(), d):
            self.assertAlmostEqual(got, want / n, places=9)


class DumpChecker(unittest.TestCase):
    def setUp(self):
        self.dump = json.loads(EXAMPLE.read_text())

    def test_example_is_clean(self):
        self.assertEqual(dumpfile.check(self.dump), [])

    def test_example_counts(self):
        s = dumpfile.summary(self.dump)
        self.assertEqual((s["parts"], s["hidden_parts"], s["motors"], s["welds"], s["lights"]), (25, 2, 6, 3, 2))
        self.assertEqual((s["motion_frames"], s["motion_parts"], s["motion_camera"]), (48, 10, True))

    def test_bad_inputs_are_named(self):
        cases = [
            (lambda d: d.update(format="other"), "format"),
            (lambda d: d["parts"][0].update(cframe=[0] * 11), "cframe must be 12"),
            (lambda d: d["parts"][0].update(size=[1, 2, float("nan")]), "size must be 3"),
            (lambda d: d["parts"][1].update(path=d["parts"][0]["path"]), "duplicate path"),
            (lambda d: d["parts"][0].update(shape="Teapot"), "unknown shape"),
            (lambda d: d["motion"]["cframes"].pop(), "rows for 48 frames"),
            (lambda d: d["motion"]["parts"].append("Workspace.Nowhere"), "not in parts"),
            (lambda d: d["motion"]["camera"][0].pop(), "13 numbers"),
            (lambda d: d["camera"].pop("fov"), "camera"),
            (lambda d: d["motors"].__setitem__(0, 5), "motors[0]: not an object"),
            (lambda d: d["lights"].__setitem__(0, "lamp"), "lights[0]: not an object"),
            (lambda d: d.__setitem__("camera", "front"), "camera: not an object"),
        ]
        for change, words in cases:
            d = copy.deepcopy(self.dump)
            change(d)
            problems = dumpfile.check(d)
            self.assertTrue(any(words in p for p in problems), f"{words!r} not in {problems}")

    def test_command_line_names_bad_input_without_a_traceback(self):
        exe = str(Path(__file__).resolve().parents[1] / "rbx2blend")
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"format": "other"}')
            for argv in (["render", str(bad), "-o", str(Path(tmp) / "x.png")],
                         ["render", str(Path(tmp) / "missing.json"), "-o", str(Path(tmp) / "x.png")],
                         ["render", str(Path(__file__).resolve().parents[1] / "examples" / "example.json"),
                          "-o", str(Path(tmp) / "shot.jpg")]):
                proc = subprocess.run([sys.executable, exe, *argv], capture_output=True, text=True)
                self.assertNotEqual(proc.returncode, 0, argv)
                self.assertNotIn("Traceback", proc.stderr, argv)
            self.assertFalse((Path(tmp) / "shot.jpg").exists())

    def test_load_raises_with_all_problems(self):
        d = copy.deepcopy(self.dump)
        d["parts"][0]["cframe"] = [0]
        d["parts"][1]["color"] = "red"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps(d))
            with self.assertRaisesRegex(ValueError, "2 problem"):
                dumpfile.load(path)

    def test_separate_motion_file_is_merged(self):
        d = copy.deepcopy(self.dump)
        motion = d.pop("motion")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "scene.json").write_text(json.dumps(d))
            (Path(tmp) / "motion.json").write_text(json.dumps({"motion": motion}))
            merged = dumpfile.load(Path(tmp) / "scene.json", Path(tmp) / "motion.json")
        self.assertEqual(merged["motion"]["frames"], 48)


class ExampleFile(unittest.TestCase):
    def test_committed_example_is_what_the_script_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "example.json"
            subprocess.run([sys.executable, str(ROOT / "examples" / "make_example.py"), str(out)], check=True,
                           capture_output=True)
            self.assertEqual(out.read_bytes(), EXAMPLE.read_bytes())


class Receiver(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), receiver.make_handler(self.tmp.name, log=lambda *_: None))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def post(self, path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read().decode()

    def test_pieces_are_joined_and_saved(self):
        text = EXAMPLE.read_bytes()
        cut = len(text) // 2
        self.assertEqual(self.post("/my%20scene/2/2", text[cut:])[0], 200)   # pieces may arrive out of order
        status, msg = self.post("/my%20scene/1/2", text[:cut])
        self.assertEqual(status, 200, msg)
        saved = Path(self.tmp.name) / "my_20scene.json"                  # unsafe characters become _
        self.assertEqual(json.loads(saved.read_text()), json.loads(text))

    def test_non_json_is_refused(self):
        status, _ = self.post("/junk/1/1", b"not json")
        self.assertEqual(status, 400)
        self.assertFalse(list(Path(self.tmp.name).glob("*.json")))

    def test_bad_path_is_refused(self):
        self.assertEqual(self.post("/only-a-name", b"{}")[0], 400)

    def test_join_rebuilds_a_printed_dump(self):
        dump = {"format": "rbx-dump-1", "parts": [], "place": "café 日"}   # non-ASCII on purpose
        raw = json.dumps(dump, ensure_ascii=False).encode()
        cut = raw.index("日".encode()) + 3                # just after a 3-byte character: lengths count bytes
        lines = ["16:02:01.100  some other output"]
        for k, piece in enumerate((raw[:cut], raw[cut:]), 1):
            lines.append(f"16:02:01.2{k}0  RBX2B demo {k}/2 {len(piece)} {piece.decode()}  (Edit)")
        log = "\n".join(lines)
        saved = receiver.join_log(log, self.tmp.name)
        self.assertEqual(json.loads(saved[0].read_text()), dump)


if __name__ == "__main__":
    unittest.main()
