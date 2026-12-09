# Reading a dump and its warnings

A dump is one JSON file with `"format": "rbx-dump-1"`. Roblox axes (Y up) and studs. The full format is
in the repository's `docs/format.md`.

## `check` output

`./rbx2blend check scene.json` prints counts: `parts`, `hidden_parts` (parts at full transparency, which
are imported hidden), `shapes`, `motors`, `welds`, `lights`, `camera`, `motion_frames`, `motion_parts`,
`warnings`. With no problems it exits 0. With problems it lists them, and `render` would refuse.

## The two warnings the dump script writes

Both come from the Luau script and are copied into `notes` on render.

- **"N MeshPart, Union or FileMesh part(s) are boxes of their size."** The dump has no mesh geometry.
  Each such part is rendered as a box with the part's size, so a rock, a car or a character body made of
  meshes will look blocky. Nothing was lost by the import; the geometry was never in the dump.
- **"N Decal, Texture or SurfaceAppearance object(s) not copied."** Images painted on parts are skipped,
  so signs, faces and textures are missing. The part colour is still there.

## Things skipped without any warning

SurfaceGuis, Terrain, particles and Beams. If a scene depends on them and the render looks empty, say
that they are not carried, even though no warning said so.

## Motion

`motion_frames` greater than 1 means a GIF, MP4 or frame folder will show movement. A still dump has
one frame. The importer keys the moving parts, joints and camera linearly.

## Failure messages

A refused input exits 1 with no traceback. Bad JSON, a missing file, or an output extension that is not
.png, .gif, .mp4 or a folder prints one line. A dump with problems (a motor or light that is not an
object, for example) prints a line with the count, then one line per problem. Report the lines as they
are; do not retry blindly.
