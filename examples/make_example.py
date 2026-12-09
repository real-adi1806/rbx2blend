# SPDX-License-Identifier: GPL-3.0-or-later
"""Write examples/example.json: a small made-up scene in the rbx-dump-1 format, no Roblox needed.

Everything in it is a primitive described by numbers: blocks, a wedge, a cylinder, balls, three
SpecialMesh shapes, a jointed block robot, two lights, a sun, a camera and 2 seconds of motion
(the robot waves and bobs, a ball rolls, the camera dollies in). It is what dump_scene.luau would
write for such a scene, and the tests import it.

  python3 examples/make_example.py [out.json]
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r2b.cframe import CFrame, translation as T  # noqa: E402

FPS, SECONDS = 24, 2.0
FRAMES = int(FPS * SECONDS)
ROBOT = "Workspace.Robot"


def rgb(r, g, b):
    return [round(r / 255, 4), round(g / 255, 4), round(b / 255, 4)]


parts, motors, welds, lights = [], [], [], []


def part(path, size, cf, color, material="SmoothPlastic", shape="Block", transparency=0.0, mesh=None, cls="Part"):
    p = {"path": path, "name": path.rsplit(".", 1)[-1], "class": cls, "shape": shape, "size": list(size),
         "cframe": cf.components(), "color": color, "material": material, "transparency": transparency,
         "reflectance": 0.0, "anchored": True}
    if mesh:
        p["mesh"] = mesh
    parts.append(p)
    return cf


# ---------------------------------------------------------------------------------------- the set
part("Workspace.Ground", (90, 1, 90), T(0, -0.5, 0), rgb(178, 200, 160), "Plastic")
part("Workspace.Ramp", (6, 3, 8), T(-10, 1.5, 5) * CFrame.angles(0, math.radians(30), 0), rgb(176, 124, 82),
     "WoodPlanks", "Wedge", cls="WedgePart")
part("Workspace.Barrel", (4, 2.4, 2.4), T(8, 1.2, 7) * CFrame.angles(0, math.radians(-20), 0), rgb(84, 118, 160),
     "Metal", "Cylinder")
for i, (h, c, yaw) in enumerate(((2.0, rgb(236, 112, 99), 10), (1.6, rgb(245, 196, 92), -15), (1.2, rgb(110, 180, 160), 35))):
    y = sum((2.0, 1.6, 1.2)[:i]) + h / 2
    part(f"Workspace.Stack.Block{i}", (h + 1, h, h + 1), T(13, y, 12) * CFrame.angles(0, math.radians(yaw), 0), c)
part("Workspace.Strip", (10, 0.4, 0.4), T(0, 0.2, 11), rgb(255, 90, 170), "Neon")
part("Workspace.GlassBox", (3, 4, 3), T(-6, 2, 11), rgb(120, 200, 230), "Glass", transparency=0.5)
part("Workspace.Crate", (3, 3, 3), T(-13, 1.2, -4) * CFrame.angles(0, math.radians(12), 0), rgb(150, 110, 70), "Wood",
     mesh={"type": "Brick", "scale": [0.8, 0.8, 0.8], "offset": [0, 0, 0]})
part("Workspace.Bush", (3, 2, 2.4), T(10, 1, -5), rgb(90, 150, 90), "Grass",
     mesh={"type": "Sphere", "scale": [1, 1, 1], "offset": [0, 0, 0]})
part("Workspace.Pot", (2, 1.6, 2), T(-9, 0.8, -8), rgb(190, 100, 70), "Concrete",
     mesh={"type": "Cylinder", "scale": [1, 1, 1], "offset": [0, 0, 0]})
# lamp post: a Part cylinder runs along its X axis, so turn it upright
part("Workspace.Lamp.Pole", (6, 0.5, 0.5), T(-5, 3, -2) * CFrame.angles(0, 0, math.pi / 2), rgb(60, 64, 72), "Metal",
     "Cylinder")
part("Workspace.Lamp.Bulb", (1.2, 1.2, 1.2), T(-5, 6.5, -2), rgb(255, 214, 150), "Neon", "Ball")
lights.append({"class": "PointLight", "part": "Workspace.Lamp.Bulb", "brightness": 1.5, "color": rgb(255, 210, 160),
               "enabled": True, "shadows": True, "range": 18})
part("Workspace.SpotRig", (1, 0.6, 1), T(5, 8, -5), rgb(40, 40, 46), "Metal", transparency=1.0)   # an invisible light holder
lights.append({"class": "SpotLight", "part": "Workspace.SpotRig", "brightness": 2, "color": rgb(200, 220, 255),
               "enabled": True, "shadows": True, "range": 20, "angle": 60, "face": "Bottom"})
BALL_R, BALL_Z = 1.2, 7.5
part("Workspace.Ball", (2 * BALL_R,) * 3, T(-9, BALL_R, BALL_Z), rgb(240, 240, 235), "SmoothPlastic", "Ball")

# ---------------------------------------------------------------------------------------- the robot
WHITE, DARK, ORANGE = rgb(232, 232, 226), rgb(46, 50, 60), rgb(240, 140, 60)
SIZES = {"Root": (2, 2, 1), "Body": (2, 1.8, 1.2), "Head": (1.4, 1.2, 1.2), "ArmR": (0.6, 1.6, 0.6),
         "ArmL": (0.6, 1.6, 0.6), "LegR": (0.8, 1.6, 0.8), "LegL": (0.8, 1.6, 0.8)}
COLORS = {"Body": ORANGE, "Head": WHITE, "ArmR": WHITE, "ArmL": WHITE, "LegR": DARK, "LegL": DARK}
# joint: (name, part0, part1, C0 = joint in part0 space, C1 = joint in part1 space); rotations are identity
JOINTS = [("Root", "Root", "Body", T(0, 0.1, 0), T(0, 0, 0)),
          ("Neck", "Body", "Head", T(0, 0.9, 0), T(0, -0.6, 0)),
          ("ShoulderR", "Body", "ArmR", T(1.0, 0.7, 0), T(-0.3, 0.7, 0)),
          ("ShoulderL", "Body", "ArmL", T(-1.0, 0.7, 0), T(0.3, 0.7, 0)),
          ("HipR", "Body", "LegR", T(0.5, -0.9, 0), T(0, 0.8, 0)),
          ("HipL", "Body", "LegL", T(-0.5, -0.9, 0), T(0, 0.8, 0))]
ROOT_CF = T(0, 2.6, 0) * CFrame.angles(0, math.radians(-15), 0)
# the visor, the antenna and its tip are welded to the head: (name, size, offset from head, colour, material, shape)
HEAD_KIT = [("Visor", (1.1, 0.4, 0.1), T(0, 0.1, -0.62), DARK, "SmoothPlastic", "Block"),
            ("Antenna", (0.8, 0.15, 0.15), T(0, 1.0, 0) * CFrame.angles(0, 0, math.pi / 2), DARK, "Metal", "Cylinder"),
            ("AntennaTip", (0.35, 0.35, 0.35), T(0, 1.45, 0), rgb(90, 220, 255), "Neon", "Ball")]


def robot_worlds(transforms):
    """World CFrame of every robot part, given a Transform per joint (Roblox's Part1 = Part0 * C0 * T * C1^-1)."""
    w = {"Root": ROOT_CF}
    for name, p0, p1, c0, c1 in JOINTS:
        w[p1] = w[p0] * c0 * transforms.get(name, CFrame()) * c1.inverse()
    for name, _, off, *_ in HEAD_KIT:
        w[name] = w["Head"] * off
    return w


rest = robot_worlds({})
part(f"{ROBOT}.Root", SIZES["Root"], rest["Root"], WHITE, transparency=1.0)
for _, _, p1, _, _ in JOINTS:
    part(f"{ROBOT}.{p1}", SIZES[p1], rest[p1], COLORS[p1])
for name, size, _, color, material, shape in HEAD_KIT:
    part(f"{ROBOT}.{name}", size, rest[name], color, material, shape)
    welds.append({"class": "WeldConstraint", "part0": f"{ROBOT}.Head", "part1": f"{ROBOT}.{name}"})
for name, p0, p1, c0, c1 in JOINTS:
    motors.append({"path": f"{ROBOT}.{p0}.{name}", "name": name, "part0": f"{ROBOT}.{p0}", "part1": f"{ROBOT}.{p1}",
                   "c0": c0.components(), "c1": c1.components()})

# ---------------------------------------------------------------------------------------- motion
def smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def pose_at(t):
    raise_u = smooth(t / 0.5)
    wave = math.sin(2 * math.pi * 2.0 * t) * smooth((t - 0.4) / 0.3)
    return {"ShoulderR": CFrame.angles(0, 0, math.radians(150 * raise_u + 18 * wave)),
            "ShoulderL": CFrame.angles(math.radians(6 * math.sin(2 * math.pi * t)), 0, 0),
            "Neck": CFrame.angles(math.radians(-4 * raise_u), math.radians(12 * math.sin(math.pi * t)), 0),
            "Root": T(0, 0.08 * math.sin(2 * math.pi * 2.0 * t), 0)}


tracked = [f"{ROBOT}.{n}" for n in ("Body", "Head", "ArmR", "ArmL", "LegR", "LegL")] + \
          [f"{ROBOT}.{n}" for n, *_ in HEAD_KIT] + ["Workspace.Ball"]
rows, cams = [], []
for f in range(FRAMES):
    t = f / FPS
    w = robot_worlds(pose_at(t))
    x = -9 + 18 * smooth(t / SECONDS)
    ball = T(x, BALL_R, BALL_Z) * CFrame.angles(0, 0, -(x + 9) / BALL_R)   # rolling: no slip
    row = []
    for path in tracked:
        name = path.rsplit(".", 1)[-1]
        row += (ball if name == "Ball" else w[name]).components()
    rows.append(row)
    u = smooth(t / SECONDS)
    eye = (9 - 3 * u, 6.2 - 1.2 * u, -15 + 4 * u)
    cams.append(CFrame.look_at(eye, (0, 3.2, 1)).components() + [round(40 - 6 * u, 4)])

dump = {
    "format": "rbx-dump-1", "place": "example", "parts": parts, "motors": motors, "welds": welds, "lights": lights,
    "camera": {"cframe": CFrame.look_at((9, 6.2, -15), (0, 3.2, 1)).components(), "fov": 40, "fov_mode": "Vertical",
               "viewport": [1920, 1080]},
    "lighting": {"sun_direction": [-0.45, 0.8, -0.4], "brightness": 2, "clock_time": 14.5},
    "motion": {"fps": FPS, "frames": FRAMES, "parts": tracked, "cframes": rows, "camera": cams},
    "warnings": [],
}
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("example.json")
out.write_text(json.dumps(dump, separators=(",", ":")))
print(f"wrote {out}: {len(parts)} parts, {len(motors)} motors, {len(welds)} welds, {len(lights)} lights, "
      f"{FRAMES} frames of motion for {len(tracked)} parts")
