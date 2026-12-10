# rbx2blend

Rebuilds a Roblox Studio scene in Blender and renders it as a PNG, GIF or MP4. A Luau script writes the parts, joints,
lights, camera and optional per-frame motion to a JSON file, and one command turns that file into the render.

[![tests](https://github.com/real-adi1806/rbx2blend/actions/workflows/tests.yml/badge.svg)](https://github.com/real-adi1806/rbx2blend/actions/workflows/tests.yml)
[![licence: GPL-3.0-or-later](https://img.shields.io/badge/licence-GPL--3.0--or--later-blue.svg)](LICENSE)

![The example scene: a block robot waves, a ball rolls, the camera moves in](docs/demo.gif)

The GIF above is the output of `./rbx2blend render examples/example.json -o clip.gif --res 480 270`.

## Install

```sh
git clone https://github.com/real-adi1806/rbx2blend && cd rbx2blend
```

Needs Blender and Python 3.9 or newer; ffmpeg for GIF or MP4. There are no pip packages to install.
Blender is found from `$BLENDER`, then `PATH`, then the usual install folders.

## Use

```sh
./rbx2blend check examples/example.json
./rbx2blend render examples/example.json -o still.png --still 30
./rbx2blend render examples/example.json -o clip.gif --res 480 270
```

`check` prints (real output):

```
{
 "parts": 25,
 "hidden_parts": 2,
 "shapes": {
  "Ball": 3,
  "Block": 18,
  "Cylinder": 3,
  "Wedge": 1
 },
 "motors": 6,
 "welds": 3,
 "lights": 2,
 "camera": true,
 "motion_frames": 48,
 "motion_parts": 10,
 "motion_camera": true,
 "warnings": 0
}
```

`render` prints this and writes the file (real output of the still command, 960 x 540, 16 samples; `res` is shown on one line here, the tool prints it over four):

```
{
 "dump": "example.json",
 "objects": 25,
 "joints": 6,
 "lights": 2,
 "motion": {
  "frames": 48,
  "keyed_objects": 10,
  "camera_keyed": true
 },
 "sun": {
  "sun_energy": 3.0,
  "night": false
 },
 "engine": "BLENDER_EEVEE",
 "res": [960, 540],
 "samples": 16,
 "notes": [],
 "setup_s": 0.05,
 "render_s": 0.31,
 "out": "still.png"
}
```

From your own place:

1. Start the receiver: `./rbx2blend receive --dir dumps`
2. In Roblox Studio open View > Command Bar, paste all of [`roblox/dump_scene.luau`](roblox/dump_scene.luau) and press Enter.
   It dumps the selection, or the whole Workspace when nothing is selected, and the camera as you see it.
3. Render: `./rbx2blend render dumps/scene.json -o scene.png` (add `--save-blend scene.blend` to keep working in Blender).

`./rbx2blend check dumps/scene.json` lists what is in a dump, or every problem that would stop an import.
Set `MOTION` at the top of the Luau script to record a few seconds of movement as well (see the comments there).
If Studio will not POST, set `SEND = "print"`, copy the Output window into a file and run `./rbx2blend join that-file.txt`.

## How it works

```mermaid
flowchart LR
  A[Studio: dump_scene.luau] -->|HTTP to 127.0.0.1| B[rbx2blend receive]
  B --> C[scene.json]
  C --> D[rbx2blend render]
  D -->|headless Blender| E[PNG, GIF, MP4 or .blend]
```

- **Dump (Studio side).** The script walks every BasePart and records shape, size, CFrame, colour, material,
  transparency, reflectance and any simple SpecialMesh, plus Motor6Ds, welds, lights, `workspace.CurrentCamera` and
  `Lighting:GetSunDirection()`. Paths are made unique so joints can name their parts. The JSON goes to the receiver in
  pieces of up to 400,000 bytes, over HTTP to 127.0.0.1 only. The format is in [`docs/format.md`](docs/format.md).
- **Axes and units.** Roblox is Y up in studs; Blender is Z up in metres. A point `(x, y, z)` becomes
  `(x, -z, y) * 0.28`, using Roblox's own figure of 1 stud = 28 cm ([Roblox units](https://create.roblox.com/docs/physics/units));
  `--stud` changes it. Parts carry their local axes through the same mapping; the camera keeps Roblox's
  "look down -Z, +Y up", which is already Blender's camera convention, and its field of view is applied as the vertical angle,
  because Roblox's `FieldOfView` is always vertical (`FieldOfViewMode` only says which angle stays fixed when the window resizes).
- **Joints.** Each Motor6D becomes two empties between Part0 and Part1 (`J` holds C0, `T` is the moving Transform),
  so a block character stays one hierarchy you can pose in Blender. Welded parts are parented to the part they are welded to.
  Local transforms are solved from world CFrames, so parts land where the dump says whatever the joints held.
- **Motion.** A motion row is the world CFrame of every part that moved, once per frame, plus the camera and its
  field of view. The importer turns rows into linear keys on the root parts, the `T` empties and welded parts.
- **Look.** Colours are converted from sRGB to linear. Each Roblox material maps to a roughness (and metal for Metal,
  DiamondPlate, CorrodedMetal, Foil); Neon emits; transparency becomes alpha. Point lights become point lights, spot and
  surface lights become spots on their face, and the sun comes from `Lighting`. Light and sun strengths are starting
  values (`--light-w`, `--sun`), not a measured match to Roblox.

## Results

On the bundled example every part lands within 0.001 mm of where the file puts it. The demo is
[`examples/example.json`](examples/example.json), written by [`examples/make_example.py`](examples/make_example.py) from primitives only:
25 parts, 6 Motor6D joints, 3 welds, 2 lights, a camera, and 48 frames of motion at 24 fps for 10 parts. No Roblox assets are in it.

| Check | Result | Limit the tests enforce | Source |
|---|---|---|---|
| Worst part corner error, at rest | 0.0007 mm | 0.1 mm | `docs/run-tests.txt` |
| Worst part corner error, all 48 motion frames | 0.0005 mm | 0.1 mm | `docs/run-tests.txt` |
| Camera look-at point off frame centre | 0.0001% of the frame | | `docs/run-tests.txt` |
| `docs/demo.png`, 960 x 540, 32 samples, frame 30 | 0.34 s Blender render time | | `docs/run-demo-png.txt` |
| `docs/demo.gif`, 480 x 270, 16 samples, 48 frames | 7.14 s Blender render time | | `docs/run-demo-gif.txt` |

Machine: Apple M5 MacBook Pro, Blender 5.2.3, EEVEE, one run each. Reproduce: `python3 -m unittest discover -s tests`,
`./rbx2blend render examples/example.json -o still.png --still 30 --samples 32` and
`./rbx2blend render examples/example.json -o clip.gif --res 480 270` (the command lines at the end of the two logs are cut short and do not run as printed).
The Blender tests work out expected positions from the JSON with their own maths and compare all 8 corners of every part.

## Use it from Claude Code

```sh
claude plugin marketplace add real-adi1806/rbx2blend
claude plugin install rbx2blend@rbx2blend
```

Then ask for the job ("render this Roblox dump as a GIF") and Claude loads the skill in [`skills/rbx2blend/`](skills/rbx2blend/).
Measured result: on 3 tasks with this tool and this README already in the folder, 9 of 9 runs passed the fixed checks with the skill and
9 of 9 without (Haiku 6 and 6, Sonnet 3 and 3), so the skill did not make a difference on these tasks; it loaded on 3 of 3 Roblox
requests and on neither of 2 unrelated ones (`evals/skill/`). A second test with no README in the folder and 4 harder tasks also found
no reliable difference (`evals/skill/stress/RESULTS.md`). Small samples, checks written before the runs.

## Limits

- **The Studio script has been run in Studio once** (Studio 0.750, macOS, 10 Dec 2026), on a still test scene of 8
  anchored parts: block, ball, cylinder, wedge, corner wedge, a tilted block, a Neon bar and a floor. It posted to the
  receiver with no edits, and the Blender render matched Studio's view for camera, positions, rotations, sizes and the
  cylinder's axis. Not yet run in Studio: motion recording, `print` mode, joints (Motor6D, welds), lights and
  characters. The tests in this repo still use dumps made by Python.
- **No meshes, textures or decals.** MeshParts, Unions and FileMeshes come in as boxes of their size and are counted in the dump's warnings;
  Decals, Textures and SurfaceAppearance are skipped and counted there too. SurfaceGuis, Terrain, particles and Beams are skipped
  without being counted.
  Studio's own [glTF export](https://create.roblox.com/docs/art/modeling/gltf-export) (beta) carries meshes and textures
  you have rights to, but no animation; this tool carries camera, lights and motion, but no meshes.
- **Shapes:** the wedge's slope direction (high at the back, +Z) matches Studio (checked 10 Dec). CornerWedge is drawn
  as a box; in Studio it is a pyramid with its peak over one corner. The Head mesh (drawn as a rounded cylinder) has not
  been checked. Neon parts render as a flat pale colour with no glow, and the sky is not carried over.
- **Live motion recording** samples on Heartbeat, so a slow frame repeats the previous state. Step mode is exact.
- **Big places** make big files: motion costs 12 numbers per moving part per frame.
- Tested on macOS with Blender 5.2.3 only. The tests that need no Blender also run on Linux in CI (Python 3.9, 3.13 and 3.15); CI does not install Blender, so the render tests are skipped there.

### Roblox content

Roblox's Terms of Use (read 7 Dec 2026) say you keep ownership of what you build (User Terms 3.1), but Roblox-owned
content such as avatar models and clothing items may not be used outside Roblox (User Terms 3.4 and 3.4.1), and another creator's work
needs their permission (Creator Terms 5.2): dump only parts you made yourself. This is a reading of the Terms, not legal
advice. This project is not made by or connected to Roblox.

## Development

```sh
git clone https://github.com/real-adi1806/rbx2blend && cd rbx2blend
python3 -m unittest discover -s tests
```

48 checks: 29 in plain Python (CFrame maths, the dump checker, the command line's error messages, the receiver, that `example.json` is exactly what the
script writes, and 14 on the Claude skill), 18 inside headless Blender, and one end to end run of the command line. The Blender tests are skipped when
Blender is not found (set `BLENDER=/path/to/blender`). The saved run (`docs/run-tests.txt`: 17 outer tests, one of them driving the 18 inside Blender) took 4.7 s. No formatter or linter is configured.

## Licence

GPL-3.0-or-later, see [LICENSE](LICENSE). The Blender-side code calls Blender's Python API, and Blender asks that
scripts which do so are published under the GPL.
