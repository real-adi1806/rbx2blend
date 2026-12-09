# SPDX-License-Identifier: GPL-3.0-or-later
"""Stress runner. NO README, NO docs/ in either sandbox.
  python3 run_stress.py tasks --model claude-haiku-5-5 [--tasks s1 s2] [--jobs 4]
  python3 run_stress.py triggers --model claude-haiku-5-5
Sandbox: r2b/, rbx2blend, roblox/ (the Studio script), LICENSE, plus the dump as scene.json.
With arm adds .claude/skills/rbx2blend. Fresh folder under $R2B_SCRATCH (default: the system temp dir), project settings only,
strict MCP config, no session persistence, 2 USD cap, CLAUDECODE vars removed.
"""
import argparse, hashlib, json, os, shutil, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SCRATCH = Path(os.environ.get("R2B_SCRATCH") or Path(tempfile.gettempdir()) / "rbx2blend-stress")
RUNS = HERE / "runs"
TOOL = ["r2b", "rbx2blend", "roblox", "LICENSE"]
BUDGET = 2


def make_sandbox(sbx, fixture, dump_as, with_skill):
    if sbx.exists():
        shutil.rmtree(sbx)
    sbx.mkdir(parents=True)
    for name in TOOL:
        src = REPO / name
        (shutil.copytree(src, sbx / name, ignore=shutil.ignore_patterns("__pycache__")) if src.is_dir() else shutil.copy2(src, sbx / name))
    shutil.copy2(HERE / "fixtures" / fixture, sbx / dump_as)
    if with_skill:
        d = sbx / ".claude" / "skills" / "rbx2blend"
        d.parent.mkdir(parents=True)
        shutil.copytree(REPO / "skills" / "rbx2blend", d, ignore=shutil.ignore_patterns("dev", ".*"))


def session(prompt, model, sbx):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    cmd = ["claude", "-p", prompt, "--model", model, "--setting-sources", "project", "--strict-mcp-config",
           "--no-session-persistence", "--permission-mode", "bypassPermissions", "--max-budget-usd", str(BUDGET),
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


def tool_uses(tr):
    cmds, skills = [], []
    for line in tr.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        for c in ((ev.get("message") or {}).get("content") or []):
            if isinstance(c, dict) and c.get("type") == "tool_use":
                if c.get("name") == "Bash":
                    cmds.append(c["input"].get("command", ""))
                if c.get("name") == "Skill":
                    skills.append(str(c.get("input", {})))
    return cmds, skills


def one(job):
    t, arm, model = job
    out = RUNS / "tasks" / t["id"] / model / arm
    if (out / "meta.json").exists():
        return f"skip {out}"
    out.mkdir(parents=True, exist_ok=True)
    sbx = SCRATCH / f"{t['id']}-{model}-{arm}"
    make_sandbox(sbx, t["fixture"], t["dump_as"], arm == "with")
    spec = json.loads((HERE / "evals.json").read_text())
    tr, err, rc, final, cost, failed, secs = session(spec["preamble"] + "\n\n" + t["prompt"], model, sbx)
    (out / "transcript.jsonl").write_text(tr)
    (out / "final.txt").write_text(final if (final and not rc) else final)
    files = []
    for f in sbx.rglob("*"):
        rel = f.relative_to(sbx)
        if f.is_file() and rel.parts[0] not in ("r2b", "roblox", ".claude", "rbx2blend", "LICENSE"):
            files.append(str(rel))
            if f.stat().st_size < 5_000_000:
                shutil.copy2(f, out / rel.name)
    cmds, skills = tool_uses(tr)
    meta = {"task": t["id"], "model": model, "arm": arm, "seconds": secs, "returncode": rc, "cost_usd": cost,
            "skill_called": any("rbx2blend" in s for s in skills), "commands": cmds, "files": files,
            "scene_sha": hashlib.sha256((sbx / t["dump_as"]).read_bytes()).hexdigest() if (sbx / t["dump_as"]).exists() else None,
            "error": (final or err)[-300:] if (rc or failed) else ""}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    return f"{t['id']} {model} {arm} rc={rc} {secs}s cost={cost} skill={meta['skill_called']}"


def tasks(a):
    spec = json.loads((HERE / "evals.json").read_text())
    jobs = [(t, arm, a.model) for t in spec["tasks"] if not a.tasks or any(t["id"].startswith(p) for p in a.tasks)
            for arm in ("without", "with")]
    with ThreadPoolExecutor(a.jobs) as ex:
        for line in ex.map(one, jobs):
            print(line, flush=True)


def trig(job):
    q, model = job
    sbx = SCRATCH / f"trig-{q['id']}-{model}"
    make_sandbox(sbx, "t4-robot-still.json", "scene.json", True)
    tr, err, rc, final, cost, failed, secs = session(q["prompt"], model, sbx)
    cmds, skills = tool_uses(tr)
    fired = any("rbx2blend" in s for s in skills)
    d = RUNS / "triggers" / model / q["id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "transcript.jsonl").write_text(tr)
    (d / "final.txt").write_text(final)
    res = {"id": q["id"], "prompt": q["prompt"], "should_trigger": q["should_trigger"], "triggered": fired,
           "correct": fired == q["should_trigger"], "returncode": rc, "cost_usd": cost, "seconds": secs}
    (d / "meta.json").write_text(json.dumps(res, indent=1))
    return res


def triggers(a):
    spec = json.loads((HERE / "triggers.json").read_text())
    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(trig, [(q, a.model) for q in spec["queries"]]))
    for r in res:
        print(r, flush=True)
    (HERE / f"triggers-{a.model}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["tasks", "triggers"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--tasks", nargs="*")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    (tasks if a.mode == "tasks" else triggers)(a)
