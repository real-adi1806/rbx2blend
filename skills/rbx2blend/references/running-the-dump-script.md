# Running the Studio dump script

**Run in Studio once, on a still scene.** On 10 Dec 2026 (Studio 0.750) this version dumped 8 anchored
parts and the camera, posted to the receiver with no edits, and the render matched Studio's view.
Motion recording, `print` mode, joints, lights and characters have not been run in Studio. Tell the
person, and be ready to read an error from Studio's Output window.

## By hand

1. `./rbx2blend receive --dir dumps` (leave it running; it listens on 127.0.0.1 port 34873 only).
2. In Studio open View > Command Bar, paste all of `roblox/dump_scene.luau`, press Enter.
   It dumps the selection, or the whole Workspace when nothing is selected, plus the camera as seen.
3. The receiver prints `saved dumps/scene.json`. Then run `./rbx2blend check dumps/scene.json` and
   render.

Settings sit at the top of the script: `NAME`, `SEND` (`"post"` or `"print"`), `PORT` (must match
`--port`), `ROOT`, and `MOTION` (nil for a still scene; step mode records exact frames in Edit mode,
live mode records in real time during Run).

## No POST

If Studio will not send, set `SEND = "print"`, copy the Output window into a text file, and run
`./rbx2blend join that-file.txt` to rebuild the dump.

## Through the Roblox Studio MCP, if connected

Only if the Studio MCP tools are present in the session. Keep Studio in Edit mode. Start the receiver
first. Run the script with the tool that executes Luau in Studio. A `MOTION` step function moves the
parts it touches, so tell the person before using motion, and never save or publish the place. Never
use the tools that publish, save to Roblox, upload or start a playtest for this job. If anything
looks wrong, stop and show the Output text.

## Roblox content

Dump only parts the person built themselves. Avatar models, clothing and other creators' work are
not theirs to take outside Roblox. This is a reading of the Terms, not legal advice.
