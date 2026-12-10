---
name: rbx2blend
description: Turn a Roblox Studio scene into a Blender scene and render it, using the rbx2blend command line tool and its Luau dump script. Use when someone wants a Roblox place, model or character rendered in Blender, a still, GIF or MP4 of a Roblox scene or its motion, a Roblox scene brought into Blender to keep working on, help running the Studio dump script, or help reading a dump file (a scene.json or rbx-dump-1 file), its warnings or a failed render. Typical asks are "render my Roblox build in Blender", "make a GIF of this Roblox animation", "what does this dump warning mean", "check this dump". Not for Roblox gameplay scripting, making a Roblox game or a Roblox video, importing Blender models into Roblox, glTF export from Studio, or general Blender work with no Roblox dump.
---

# rbx2blend

`rbx2blend` rebuilds a Roblox Studio scene in Blender from a JSON dump and renders it. A Luau script
(`roblox/dump_scene.luau`) writes the dump in Studio; the `rbx2blend` command turns the dump into a
PNG, GIF or MP4. It needs Blender and Python 3, plus ffmpeg for GIF or MP4. Run it from the repository
folder (`./rbx2blend`), or wherever it is installed.

## Work from a dump file

1. **If there is a dump file, start there.** Check it first. It needs no Blender and lists every
   problem that would stop an import:

   ```bash
   ./rbx2blend check scene.json
   ```

2. **Render what was asked for.** The extension of `-o` picks the kind of output:

   ```bash
   ./rbx2blend render scene.json -o still.png --still 30     # one frame (default: the first)
   ./rbx2blend render scene.json -o clip.gif --res 480 270   # every motion frame, joined by ffmpeg
   ./rbx2blend render scene.json -o clip.mp4                 # same, as MP4
   ./rbx2blend render scene.json -o scene.png --save-blend scene.blend   # keep a .blend to edit
   ```

   A dump with no motion has one frame (`check` prints `motion_frames: 0`). When asked for a GIF or a
   video of such a dump, say there is no motion and render a still PNG instead. Never make a one-frame
   GIF or video, and never invent motion to fill the gap.

3. **Read the output.** `render` prints JSON. Check `out` (the file written), `res`, `samples`, and
   read `notes`: anything listed there is something the importer changed or could not do. Then
   open the file and confirm it exists and is not empty. Exit code 1 with one line on stderr is a
   refused input (bad JSON, missing file, unknown extension); report that line as it is.

4. **Report the warnings in the dump.** `check` prints a `warnings` count and `render` copies the
   sentences into `notes`. What each one means is in
   [references/reading-a-dump.md](references/reading-a-dump.md).

## Getting a dump from Studio

There is no dump yet? Read [references/running-the-dump-script.md](references/running-the-dump-script.md).
In short: `./rbx2blend receive --dir dumps` in one terminal, then paste `roblox/dump_scene.luau` into
Studio's Command Bar. If Studio cannot POST, set `SEND = "print"` in the script and use
`./rbx2blend join output.txt`.

**The Studio script has been run in Studio once**, on a still scene of 8 anchored parts (Studio 0.750,
10 Dec 2026), and the render matched Studio's view. Motion recording, `print` mode, joints, lights and
characters have not been run in Studio. Say this when you hand over the script, and never claim more.

If the Roblox Studio MCP is connected, you may run the dump script through it with the receiver
already listening, in Edit mode only. Never publish, save to Roblox, or start a playtest for this.
Otherwise ask the person to paste it.

## Limits, said plainly

- No meshes, textures or decals. MeshParts, Unions and FileMeshes become boxes of their size.
- The look is Blender's (EEVEE or Cycles), not Roblox's. Light and sun strength are starting values,
  not a measured match.
- Only parts the person made themselves should be dumped (Roblox terms). See
  [references/limits-and-claims.md](references/limits-and-claims.md) for what to say and what never to claim.
- Tested on macOS with Blender 5.2.3 only.
- Wedge slope direction (high at the back, +Z) was checked against Studio and matches. CornerWedge
  is drawn as a box (Studio shows a pyramid peaked over one corner); the Head shape is unchecked.

## Never claim

That the Studio script was tested in Studio, that a render matches Roblox's own look, that meshes or
textures came through, or that a file exists before checking it. Quote numbers from the command's
output, never from memory.
