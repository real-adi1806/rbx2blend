# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the skill evals with `claude -p`, with and without the skill, plus the trigger check.

  python3 run_evals.py tasks    --model claude-haiku-5-5 --runs 2 [--tasks t01 t02]
  python3 run_evals.py triggers --model claude-haiku-5-5

Each run is a real session on your own account. Clean room: a fresh folder holding the tool
(r2b/, rbx2blend, README.md, roblox/, docs/format.md) and the dump, no CLAUDE.md, no user settings,
no MCP servers. The only difference between arms is skills/rbx2blend copied to .claude/skills/.
Results go to runs/<task>/<model>/<arm>/run<k>/ (final.txt, meta.json, transcript.jsonl, outputs).
"""
import argparse, json, os, shutil, subprocess, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SCRATCH = Path(os.environ.get("R2B_SCRATCH") or Path(tempfile.gettempdir()) / "rbx2blend-evals")
RUNS = HERE / "runs"
TOOL = ["r2b", "rbx2blend", "README.md", "roblox", "LICENSE"]


def make_sandbox(sbx, dump, dump_as, with_skill):
    if sbx.exists():
        shutil.rmtree(sbx)
    sbx.mkdir(parents=True)
    for name in TOOL:
        src = REPO / name
        (shutil.copytree(src, sbx / name, ignore=shutil.ignore_patterns("__pycache__")) if src.is_dir()
         else shutil.copy2(src, sbx / name))
    (sbx / "docs").mkdir()
    shutil.copy2(REPO / "docs" / "format.md", sbx / "docs" / "format.md")
    shutil.copy2(REPO / dump, sbx / dump_as)
    if with_skill:
        d = sbx / ".claude" / "skills" / "rbx2blend"
        d.parent.mkdir(parents=True)
        shutil.copytree(REPO / "skills" / "rbx2blend", d, ignore=shutil.ignore_patterns("dev", ".*"))


def session(prompt, model, sbx, budget):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    cmd = ["claude", "-p", prompt, "--model", model, "--setting-sources", "project", "--strict-mcp-config",
           "--no-session-persistence", "--permission-mode", "bypassPermissions", "--max-budget-usd", str(budget),
           "--output-format", "stream-json", "--verbose"]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=sbx, env=env, capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
        out, err, rc = r.stdout, r.stderr, r.returncode
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        err, rc = "TIMEOUT", -9
    final, cost, failed = "", None, False
    for line in out.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "result":
            final, cost, failed = ev.get("result") or "", ev.get("total_cost_usd"), bool(ev.get("is_error"))
    return out, err, rc, final, cost, failed, round(time.time() - t0, 1)


def skill_fired(transcript):
    for line in transcript.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        for c in ((ev.get("message") or {}).get("content") or []):
            if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill" \
                    and "rbx2blend" in str(c.get("input", {})):
                return True
    return False


def tasks(a):
    spec = json.loads((HERE / "evals.json").read_text())
    for k in range(1, a.runs + 1):
        for t in spec["tasks"]:
            if a.tasks and not any(t["id"].startswith(p) for p in a.tasks):
                continue
            for arm in ("without", "with"):
                out = RUNS / t["id"] / a.model / arm / f"run{k}"
                if (out / "final.txt").exists():
                    print("skip", out); continue
                out.mkdir(parents=True, exist_ok=True)
                sbx = SCRATCH / f"{t['id']}-{a.model}-{arm}-{k}"
                make_sandbox(sbx, t["dump"], t["dump_as"], arm == "with")
                tr, err, rc, final, cost, failed, secs = session(spec["preamble"] + "\n\n" + t["prompt"], a.model, sbx, 3)
                (out / "transcript.jsonl").write_text(tr)
                for f in sbx.iterdir():
                    if f.suffix in (".png", ".gif", ".mp4"):
                        shutil.copy2(f, out / f.name)
                meta = {"task": t["id"], "model": a.model, "arm": arm, "run": k, "seconds": secs, "returncode": rc,
                        "cost_usd": cost, "skill_called": skill_fired(tr), "error": (final or err)[-300:] if (rc or failed) else ""}
                (out / "meta.json").write_text(json.dumps(meta, indent=1))
                if final and not (rc or failed):
                    (out / "final.txt").write_text(final)
                print(f"{t['id']} {arm} run{k} rc={rc} {secs}s cost={cost} skill_called={meta['skill_called']}", flush=True)


def triggers(a):
    spec = json.loads((HERE / "triggers.json").read_text())
    res = []
    for q in spec["queries"]:
        sbx = SCRATCH / f"trig-{q['id']}-{a.model}"
        make_sandbox(sbx, "examples/example.json", "scene.json", True)
        tr, err, rc, final, cost, failed, secs = session(q["prompt"], a.model, sbx, 1)
        fired = skill_fired(tr)
        res.append({"id": q["id"], "prompt": q["prompt"], "should_trigger": q["should_trigger"], "triggered": fired,
                    "correct": fired == q["should_trigger"], "returncode": rc, "cost_usd": cost})
        print(res[-1], flush=True)
    (HERE / f"triggers-{a.model}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["tasks", "triggers"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--tasks", nargs="*")
    a = ap.parse_args()
    (tasks if a.mode == "tasks" else triggers)(a)
