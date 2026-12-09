# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs tests/blender_checks.py inside headless Blender, and the command line end to end.

Skipped when Blender cannot be found ($BLENDER, PATH, or /Applications/Blender.app).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAC_BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
BLENDER = os.environ.get("BLENDER") or shutil.which("blender") or (MAC_BLENDER if Path(MAC_BLENDER).exists() else None)


@unittest.skipUnless(BLENDER, "Blender not found")
class InBlender(unittest.TestCase):
    def test_import_motion_camera_and_render_checks(self):
        cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / "tests" / "blender_checks.py")]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        report = "\n".join(line for line in (proc.stdout + proc.stderr).splitlines()
                           if line.startswith(("MEASURED", "FAIL", "ERROR", "Ran ", "OK", "AssertionError", "Traceback"))
                           or line.endswith(("... ok", "... FAIL", "... ERROR")))
        print("\n" + report)
        self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-3000:])

    def test_command_line_renders_a_still_and_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, BLENDER=BLENDER)
            base = [sys.executable, str(ROOT / "rbx2blend"), "render", str(ROOT / "examples" / "example.json"),
                    "--res", "64", "36", "--samples", "1"]
            still = Path(tmp) / "still.png"
            out = subprocess.run(base + ["-o", str(still), "--still", "24"], capture_output=True, text=True, env=env,
                                 timeout=300)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertGreater(still.stat().st_size, 1000)
            self.assertEqual(json.loads(out.stdout)["objects"], 25)
            frames = Path(tmp) / "frames"
            out = subprocess.run(base + ["-o", str(frames), "--frames", "1", "3"], capture_output=True, text=True,
                                 env=env, timeout=300)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(len(list(frames.glob("f_*.png"))), 3)


if __name__ == "__main__":
    unittest.main()
