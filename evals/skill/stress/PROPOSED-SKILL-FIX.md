# Proposed change to skills/rbx2blend/SKILL.md (not applied)

Two misses, both from the skill text, not the model.

1. **Wedge direction is hidden in a reference.** In s2 the Haiku with-skill session answered "which end of the ramp is tall" without saying the direction was never checked against Studio. That caveat is only in references/limits-and-claims.md, which it did not open. Move one line into SKILL.md.

2. **"Say so rather than handing over a clip" is read as "do not render".** In s4 the Sonnet with-skill session made nothing at all. Say what to do.

Exact edits.

In the second bullet list of step 2, replace

```
   A dump with no motion has one frame, so a GIF of it is a single frame. Say so rather than
   handing over a "clip".
```

with

```
   A dump with no motion has one frame, so a GIF of it is a single frame. Still make the file the
   person asked for, and say plainly that it is one frame with no movement. Never invent motion
   to fill the gap, and say a still is not a recording of the game.
```

In "Limits, said plainly", add after the Blender 5.2.3 line:

```
- Wedge slope direction (assumed high at the back), the Head shape and CornerWedge have never been
  checked against Studio. If someone asks which way a ramp faces, say what the render shows and that
  the direction is an assumption.
```
