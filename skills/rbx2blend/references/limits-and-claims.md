# Limits, and what to claim

## What was measured

The repository's tests check that every part corner lands within 0.1 mm of where the dump puts it, at
rest and on all motion frames of the bundled example. That is a check of positions. It is not a check
that a render looks like Roblox.

## What to say when handing over a render

- Name the file and its size in pixels, from the command's output.
- Say what is boxes (meshes) and what is missing (decals, textures, GUIs, terrain, particles, beams).
- Say it is Blender's lighting, with starting values for lights (`--light-w`) and sun (`--sun`) that
  can be tuned with those flags.

## Shapes not checked against Studio

The wedge's slope direction (assumed high at the back), the Head mesh (drawn as a rounded cylinder) and
CornerWedge (drawn as a box).

## Live motion

Live recording samples on Heartbeat, so a slow frame repeats the previous state. Step mode is exact.

## Never claim

- The Studio script was tested in Studio.
- The render matches Roblox's lighting or materials.
- Meshes, textures or decals came through.
- A file exists, or is a valid image, without having looked.
- Support for Windows, Linux or a Blender other than 5.2.3 (untested).
