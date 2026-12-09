# Fixture sources

All four dumps are written by hand by `gen_fixtures.py` in this folder (run `python3 gen_fixtures.py`).
No Roblox Studio was used. Each follows the rbx-dump-1 layout in docs/format.md.

| File | Task | What is in it |
|---|---|---|
| t1-malformed.json | s1 | 4 parts; `Workspace.Crate2` has a 2 number size, so `check` refuses it |
| t2-wedge.json | s2 | 4 parts; a Wedge turned 90 degrees about Y, a tower at +X 14 and a marker at -X 9 |
| t3-shop-warnings.json | s3 | 9 parts; 3 Mesh shaped, 2 at transparency 1, the two standard dumper warnings |
| t4-robot-still.json | s4 | 5 parts and 3 Motor6D joints, no `motion` key, so one frame |
