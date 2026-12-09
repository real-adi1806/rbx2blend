# SPDX-License-Identifier: GPL-3.0-or-later
"""Read and check an rbx-dump-1 file (plain Python, no Blender needed).

The format is described in docs/format.md. check() returns a list of problems instead of raising,
so the command line can print all of them at once; load() raises on the first file it cannot use.
"""
import json
import math
from pathlib import Path

FORMAT = "rbx-dump-1"
SHAPES = {"Block", "Ball", "Cylinder", "Wedge", "CornerWedge", "Mesh"}


def load(path, motion_path=None):
    """Read a dump (and optionally a separate motion file), check it, and return the dict."""
    dump = json.loads(Path(path).read_text())
    if motion_path:
        extra = json.loads(Path(motion_path).read_text())
        dump["motion"] = extra.get("motion", extra)
    problems = check(dump)
    if problems:
        head = "\n  ".join(problems[:20])
        more = f"\n  ... and {len(problems) - 20} more" if len(problems) > 20 else ""
        raise ValueError(f"{path}: {len(problems)} problem(s):\n  {head}{more}")
    return dump


def _numbers(v, n):
    return (isinstance(v, list) and len(v) == n
            and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v))


def check(dump):
    """Every problem that would stop an import, as plain sentences. An empty list means the dump is usable."""
    if not isinstance(dump, dict):
        return ["the file is not a JSON object"]
    if dump.get("format") != FORMAT:
        return [f"format is {dump.get('format')!r}, expected {FORMAT!r}"]
    out = []
    parts = dump.get("parts")
    if not isinstance(parts, list):
        return ["'parts' is missing or not a list"]
    seen = set()
    for i, p in enumerate(parts):
        where = f"parts[{i}] ({p.get('path', '?') if isinstance(p, dict) else '?'})"
        if not isinstance(p, dict):
            out.append(f"{where}: not an object")
            continue
        if not isinstance(p.get("path"), str):
            out.append(f"{where}: no path")
        elif p["path"] in seen:
            out.append(f"{where}: duplicate path (paths must be unique)")
        seen.add(p.get("path"))
        if p.get("shape") not in SHAPES:
            out.append(f"{where}: unknown shape {p.get('shape')!r}")
        for key, n in (("size", 3), ("cframe", 12), ("color", 3)):
            if not _numbers(p.get(key), n):
                out.append(f"{where}: {key} must be {n} finite numbers")
    for i, m in enumerate(dump.get("motors") or []):
        if not isinstance(m, dict):
            out.append(f"motors[{i}]: not an object")
            continue
        for key in ("c0", "c1"):
            if not _numbers(m.get(key), 12):
                out.append(f"motors[{i}]: {key} must be 12 numbers")
    for i, lt in enumerate(dump.get("lights") or []):
        if not isinstance(lt, dict):
            out.append(f"lights[{i}]: not an object")
            continue
        if lt.get("class") not in ("PointLight", "SpotLight", "SurfaceLight"):
            out.append(f"lights[{i}]: unknown class {lt.get('class')!r}")
    cam = dump.get("camera")
    if cam is not None and not isinstance(cam, dict):
        out.append("camera: not an object")
    elif cam is not None and (not _numbers(cam.get("cframe"), 12) or not _numbers([cam.get("fov")], 1)):
        out.append("camera: needs cframe (12 numbers) and fov (degrees)")
    out += _check_motion(dump.get("motion"), seen)
    return out


def _check_motion(m, paths):
    if m is None:
        return []
    out = []
    fps, frames = m.get("fps"), m.get("frames")
    if not isinstance(fps, (int, float)) or fps <= 0:
        out.append("motion.fps must be a positive number")
    if not isinstance(frames, int) or frames < 1:
        return out + ["motion.frames must be a positive whole number"]
    tracked = m.get("parts") or []
    missing = [p for p in tracked if p not in paths]
    if missing:
        out.append(f"motion.parts names {len(missing)} path(s) that are not in parts, first: {missing[0]}")
    rows = m.get("cframes") or []
    if tracked and len(rows) != frames:
        out.append(f"motion.cframes has {len(rows)} rows for {frames} frames")
    for f, row in enumerate(rows):
        if not _numbers(row, 12 * len(tracked)):
            out.append(f"motion.cframes[{f}] must be 12 numbers per tracked part ({12 * len(tracked)})")
            break
    cams = m.get("camera")
    if cams is not None:
        if len(cams) != frames:
            out.append(f"motion.camera has {len(cams)} rows for {frames} frames")
        elif not all(_numbers(c, 13) for c in cams):
            out.append("motion.camera rows must be 13 numbers (12 CFrame components and the field of view)")
    return out


def summary(dump):
    """Counts for the command line and the tests."""
    parts = dump["parts"]
    m = dump.get("motion") or {}
    return {
        "parts": len(parts),
        "hidden_parts": sum(1 for p in parts if p.get("transparency", 0) >= 0.999),
        "shapes": {s: sum(1 for p in parts if p["shape"] == s) for s in sorted({p["shape"] for p in parts})},
        "motors": len(dump.get("motors") or []),
        "welds": len(dump.get("welds") or []),
        "lights": len(dump.get("lights") or []),
        "camera": dump.get("camera") is not None,
        "motion_frames": m.get("frames", 0),
        "motion_parts": len(m.get("parts") or []),
        "motion_camera": m.get("camera") is not None,
        "warnings": len(dump.get("warnings") or []),
    }
