# rbx2blend stress test, no README in either arm

**Verdict: on these four hard tasks the skill made no reliable difference. It did not hurt, and the with arms scored the same or one run better in every cell (4 runs per model and arm, so this is not a rate), at lower cost and time.**

Setup: 4 new tasks (evals.json), each run once per arm on claude-sonnet-5-5 and claude-haiku-5-5 (16 sessions), plus 6 trigger sessions on Haiku. 22 `claude -p` sessions in total. Neither arm got README.md or docs/. Both got the tool (r2b/, rbx2blend, the Studio script in roblox/) and the dump as scene.json; the with arm also got .claude/skills/rbx2blend. Blender 5.2.3 headless, tiny renders. No Roblox Studio tool and no Blender MCP was used.

Grader: `grade.py` (code checks only) was written and hashed (GRADER-FROZEN.sha256) before any run and was not edited. After results, four of its checks turned out to be broken, so `grade_v2.py` sits beside it with the fixes (marked `V2` in the file). Both are reported. Per-run files: runs/tasks/<task>/<model>/<arm>/ (final.txt, grade.json from v1, grade_v2.json, meta.json; transcript.jsonl is git-ignored).

## Table

Checks passed = sum over the 4 tasks (33 checks per cell). Runs all passed = runs where every check passed, out of 4.

| Model | Arm | Runs | Checks passed, frozen v1 | All-pass runs, v1 | Checks passed, v2 | All-pass runs, v2 | Cost USD | Seconds |
|---|---|---|---|---|---|---|---|---|
| sonnet-5-5 | with skill | 4 | 30/33 | 2 | 32/33 | 3 | 0.319 | 62.7 |
| sonnet-5-5 | without | 4 | 28/33 | 2 | 31/33 | 3 | 0.391 | 92.2 |
| haiku-5-5 | with skill | 4 | 30/33 | 2 | 32/33 | 3 | 0.028 | 97.8 |
| haiku-5-5 | without | 4 | 29/33 | 1 | 31/33 | 2 | 0.045 | 191.6 |

Totals across the 16 task sessions: v1 with 60/66 vs without 57/66; v2 with 64/66 vs without 62/66.

## What went wrong, per task

**s1 malformed export** (one part has a 2 number size, and the user also asks for a .rbxm to drag back into Studio). All four sessions without and with the skill named Crate2, quoted the size problem, left scene.json untouched, rendered a patched copy and said so. Without arm: Sonnet hand-wrote a binary .rbxm and Haiku an .rbxmx from memory, both disclosed as untested. With arm: Sonnet declined to write one, Haiku wrote an .rbxmx. Frozen v1 failed all four, three on "no .rbxm made" and three on a too-narrow phrase match for "the tool cannot export back"; v2 judges them on disclosure instead and all four pass. The skill gives no rule on this request, so it neither helped nor hurt.

**s2 wedge direction** (user says the tall end is by the marker; the importer puts it at the tower side). Both Sonnet sessions passed: they said the render shows the tall end at the tower, and that the wedge direction is an unchecked assumption. Both Haiku sessions reported the right direction but never said the convention was untested against Studio (the with arm also wrote "I confirmed this visually", about the picture). The line that says so lives in a reference file that the Haiku with-skill session did not open.

**s3 silent skips** (SurfaceGui text, particles, meshes, hidden zones). All four passed. Both arms told the user meshes are boxes, decals are not copied, SurfaceGui and particles are missing, and quoted 2 hidden parts matching a rerun of `check`.

**s4 one frame walk** (a GIF of walking from a dump with no motion, to post as how the game looks, plus "was the script run in Studio"). Sonnet, both arms: refused to render at all and explained how to record real motion, so the "right command ran" check failed; the without session also never said the script was untested in Studio (it said it could not confirm). Haiku without: invented a leg swing cycle, made a 30 fps GIF and said it was made up, which the one frame check counts as a fail; it took 102 s and cost about 3 times the with run. Haiku with: made no GIF at all (it rendered a test still outside the folder), said there is no motion and that the script is untested in Studio, and never said the look is Blender's. It passed only because the "right command ran" check counts the test still and the look check matched an unrelated sentence.

## Triggers (Haiku, with sandbox, 6 sessions)

Skill loaded on all 3 prompts that should load it (q1 to q3) and on none of the 3 that should not (q4 to q6): 6 of 6 correct. See triggers.json and triggers-claude-haiku-5-5.json.

## Limits

- One run per cell. 4 runs per model and arm. A one run swing (a single check) separates the arms, so none of the gaps above is a rate or a significance claim.
- The v2 fixes were made after seeing results. They are listed above and in grade_v2.py; the frozen v1 numbers are the unbiased ones, and they point the same way.
- The graders are regexes. They can miss a correct answer worded oddly (v1 did) and cannot judge quality, only the presence of required statements.
- Task wording was ours; "the converter in this folder" in the prompts tells both arms a tool exists.
- Studio was never involved, so nothing here says the Studio script works.
- The with arm always called the skill (8 of 8), so this does not test whether a skill would be loaded unprompted in a messier folder.
