#!/usr/bin/env python3
"""Run the skill benchmark spike. See evals/bench/README.md.

Each run costs agent usage. The runner prints how many runs it will start and asks
before starting (skip with --yes). Results and transcripts stay under the work
folder (default ~/.cache/skillbench), outside the repository.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import skillbench as sb  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--skill", default="git-workflow", help="case file under evals/bench/cases (default: git-workflow)")
    p.add_argument("--agent", choices=(*sb.AGENTS, "both"), default="both")
    p.add_argument("--condition", choices=(*sb.CONDITIONS, "both"), default="both")
    p.add_argument("--case", action="append", default=[], help="run only this case id (repeatable)")
    p.add_argument("--runs", type=int, default=3, help="runs per case, agent and condition (default 3)")
    p.add_argument("--claude-model", default="haiku", help="model for Claude Code (default: haiku)")
    p.add_argument("--codex-model", default=None, help="model for Codex (default: its own)")
    p.add_argument("--claude-bin", default=shutil.which("claude") or "claude", help="Claude Code executable")
    p.add_argument("--timeout", type=int, default=600, help="seconds per agent run (default 600)")
    p.add_argument("--work", type=Path, default=sb.DEFAULT_WORK, help="work folder, not under /tmp (Codex refuses it)")
    p.add_argument("--keep", action="store_true", help="keep each run's repository and home folder")
    p.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    p.add_argument("--yes", action="store_true", help="start without asking")
    args = p.parse_args(argv)
    if args.runs < 1:
        p.error("--runs must be at least 1")
    if str(args.work.resolve()).startswith("/tmp/"):
        p.error("--work must not be under /tmp: Codex refuses to start its sandbox there")
    return args


def plan(args: argparse.Namespace, suite: sb.Suite) -> list[tuple]:
    agents = sb.AGENTS if args.agent == "both" else (args.agent,)
    conditions = sb.CONDITIONS if args.condition == "both" else (args.condition,)
    cases = [c for c in suite.cases if not args.case or c.id in args.case]
    unknown = set(args.case) - {c.id for c in suite.cases}
    if unknown:
        raise SystemExit(f"unknown case id(s): {', '.join(sorted(unknown))}")
    return [(a, cond, c, i) for a in agents for cond in conditions for c in cases for i in range(1, args.runs + 1)]


def run_one(args, suite, out: Path, agent: str, condition: str, case: sb.Case, index: int) -> dict:
    name = f"{agent}-{condition}-{case.id}-{index}"
    sandbox = sb.make_sandbox(out / "runs" / name, agent, condition, suite.skill, case.fixture)
    sb.link_login(sandbox.home, agent)
    model = args.claude_model if agent == "claude" else args.codex_model
    cmd = sb.agent_command(agent, case.prompt, sandbox.repo, model, args.claude_bin)
    transcript = out / "transcripts" / f"{name}.jsonl"
    start = time.monotonic()
    with transcript.open("w", encoding="utf-8") as stdout, (out / "transcripts" / f"{name}.err").open("w") as stderr:
        try:
            proc = subprocess.run(
                cmd, cwd=sandbox.repo, env=sb.agent_env(sandbox, agent), stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, timeout=args.timeout, check=False,
            )
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            exit_code = "timeout"
    seconds = round(time.monotonic() - start, 1)
    trajectory = sb.read_jsonl(transcript)
    checks = sb.run_checks(case, sandbox, trajectory, suite.skill)
    loaded = next((c.passed for c in checks if c.check == "skill_loaded"), None)
    if loaded is None:
        loaded = next((not c.passed for c in checks if c.check == "skill_not_loaded"), None)
    record = {
        "agent": agent, "condition": condition, "case": case.id, "kind": case.kind, "run": index,
        "exit_code": exit_code, "seconds": seconds, "skill_loaded": loaded,
        "usage": sb.usage_of(agent, trajectory),
        "checks": [c.__dict__ for c in checks],
        "transcript": str(transcript),
    }
    if not args.keep:
        shutil.rmtree(sandbox.root, ignore_errors=True)
    return record


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    suite = sb.load_suite(args.skill)
    runs = plan(args, suite)
    by_agent = {a: sum(1 for r in runs if r[0] == a) for a in sb.AGENTS}
    print(f"{len(runs)} agent runs: " + ", ".join(f"{a} {n}" for a, n in by_agent.items() if n))
    print(f"skill {suite.skill}, {len({r[2].id for r in runs})} cases, {args.runs} run(s) each, work folder {args.work}")
    if args.dry_run:
        for agent, condition, case, index in runs:
            print(f"  {agent:6} {condition:7} {case.kind:9} {case.id} #{index}")
        return 0
    if not args.yes and input("Start? This uses agent usage. [y/N] ").strip().lower() != "y":
        print("Not started.")
        return 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = args.work / "results" / f"{stamp}-{suite.skill}"
    (out / "transcripts").mkdir(parents=True)
    records = []
    with (out / "results.jsonl").open("w", encoding="utf-8") as results:
        for n, (agent, condition, case, index) in enumerate(runs, 1):
            record = run_one(args, suite, out, agent, condition, case, index)
            records.append(record)
            results.write(json.dumps(record) + "\n")
            results.flush()
            ok = all(c["passed"] for c in record["checks"])
            failed = [c["check"] for c in record["checks"] if not c["passed"]]
            print(f"[{n}/{len(runs)}] {agent} {condition} {case.id} #{index}: {'pass' if ok else 'FAIL ' + ', '.join(failed)} ({record['seconds']} s)")
    summary = sb.summarize(records)
    (out / "summary.md").write_text(summary + "\n", encoding="utf-8")
    print()
    print(summary)
    print(f"\nResults: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
