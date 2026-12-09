# The rbx-dump-1 format

One JSON object. Roblox axes (Y up) and studs throughout; the importer converts. `rbx2blend check FILE`
lists every problem the importer would stop on.

A CFrame is 12 numbers in the order of Roblox's `CFrame:GetComponents()`:
`x, y, z, R00, R01, R02, R10, R11, R12, R20, R21, R22`. Colours are `[r, g, b]` from 0 to 1, as `Color3`
stores them (sRGB).

| Key | Required | What it holds |
|---|---|---|
| `format` | yes | `"rbx-dump-1"` |
| `parts` | yes | list of parts, below |
| `motors` | no | Motor6D joints: `path`, `name`, `part0`, `part1` (part paths), `c0`, `c1` (CFrames) |
| `welds` | no | rigid links: `class`, `part0`, `part1`. The second part rides on the first |
| `lights` | no | `class` (`PointLight`, `SpotLight`, `SurfaceLight`), `part` (host path), `brightness`, `color`, `enabled`, `shadows`, `range`, and for spot and surface lights `angle` (degrees) and `face` (`Front`, `Back`, `Top`, `Bottom`, `Left`, `Right`). `offset` (a CFrame) when the light sits on an Attachment |
| `camera` | no | `cframe`, `fov` (degrees, always the vertical angle, as Roblox's `FieldOfView` is), `fov_mode` (`Vertical`, `Diagonal` or `MaxAxis`; kept for information, it does not change the angle used), `viewport` (`[w, h]` pixels). Without it the importer frames the scene itself |
| `lighting` | no | `sun_direction` (unit vector towards the sun), `brightness`, `ambient`, `outdoor_ambient`, `clock_time` |
| `motion` | no | per-frame motion, below. May also live in its own file (`--motion`) |
| `warnings` | no | sentences from the dumper; printed by `check`, copied into the render notes |
| `place` | no | the place name |

## A part

| Key | Required | What it holds |
|---|---|---|
| `path` | yes | unique name, usually `Instance:GetFullName()`; a repeat gets ` #2`, ` #3` |
| `shape` | yes | `Block`, `Ball`, `Cylinder` (along local X, as in Roblox), `Wedge`, `CornerWedge`, `Mesh` |
| `size` | yes | `[x, y, z]` studs |
| `cframe` | yes | world CFrame |
| `color` | yes | `[r, g, b]` |
| `material` | no | `Enum.Material` name, for example `SmoothPlastic`, `Neon`, `Metal`, `Glass` |
| `transparency`, `reflectance` | no | 0 to 1. A part at 1 transparency is imported hidden |
| `mesh` | no | a SpecialMesh, BlockMesh or CylinderMesh child: `type` (`Brick`, `Sphere`, `Cylinder`, `Wedge`, `Head`, `FileMesh`, ...), `scale`, `offset` |
| `name`, `class`, `anchored` | no | kept for reference |

## Motion

```json
"motion": {
  "fps": 30,
  "frames": 60,
  "parts": ["Workspace.Door", "Workspace.Robot.Head"],
  "cframes": [[ 12 numbers for each listed part, in order ], ...one row per frame],
  "camera": [[ 12 CFrame numbers, then the field of view in degrees ], ...one row per frame]
}
```

Rows hold world CFrames. Parts not listed stay where `parts` puts them. The importer keys each frame
on whole Blender frames from 1, with linear interpolation between them, and sets the scene's frame rate
to `fps`. `camera` may be left out.
