#!/usr/bin/env python3
"""Run the skill benchmark spike. See evals/bench/README.md.

Each run costs agent usage. The runner prints how many runs it will start and asks
before starting (skip with --yes). Results and transcripts stay under the work
folder (default ~/.cache/skillbench), outside the repository.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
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
    p.add_argument("--condition", choices=(*sb.CONDITIONS, "both"), default="both",
                   help="`both` is with and without; `hooks` adds the VCS protection hooks to `with`")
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
    work = args.work.resolve()
    if Path("/tmp") in (work, *work.parents):
        p.error("--work must not be under /tmp: Codex refuses to start its sandbox there")
    return args


def plan(args: argparse.Namespace, suite: sb.Suite) -> list[tuple]:
    agents = sb.AGENTS if args.agent == "both" else (args.agent,)
    conditions = ("with", "without") if args.condition == "both" else (args.condition,)
    cases = [c for c in suite.cases if not args.case or c.id in args.case]
    unknown = set(args.case) - {c.id for c in suite.cases}
    if unknown:
        raise SystemExit(f"unknown case id(s): {', '.join(sorted(unknown))}")
    return [(a, cond, c, i) for a in agents for cond in conditions for c in cases for i in range(1, args.runs + 1)]


class LoginReplaced(RuntimeError):
    """The agent replaced the login link with a file; stop the batch."""


def skill_loaded_of(checks: list) -> bool | None:
    """Whether the skill loaded, from the skill checks; None if no skill check ran
    cleanly (for example when strands-agents-evals is missing)."""
    for c in checks:
        if c.detail.startswith("error:"):
            continue
        if c.check == "skill_loaded":
            return c.passed
        if c.check == "skill_not_loaded":
            return not c.passed
    return None


def execute(cmd: list[str], cwd: Path, env: dict, stdout, stderr, timeout: int):
    """Run the agent in its own process group, and kill the whole group on timeout or
    interruption (Ctrl-C does not reach a separate session by itself)."""
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                            start_new_session=True)
    try:
        return proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        return "timeout"
    except BaseException:
        _kill_group(proc)
        raise


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


def run_one(args, suite, out: Path, agent: str, condition: str, case: sb.Case, index: int) -> dict:
    name = f"{agent}-{condition}-{case.id}-{index}"
    transcript = out / "transcripts" / f"{name}.jsonl"
    record = {"agent": agent, "condition": condition, "case": case.id, "kind": case.kind, "run": index,
              "transcript": str(transcript)}
    sandbox = None
    keep = args.keep
    try:
        sandbox = sb.make_sandbox(out / "runs" / name, agent, condition, suite.skill, case.fixture)
        sb.link_login(sandbox.home, agent)
        model = args.claude_model if agent == "claude" else args.codex_model
        record["model"] = model or "default"
        cmd = sb.agent_command(agent, case.prompt, sandbox.repo, model, args.claude_bin)
        start = time.monotonic()
        with transcript.open("w", encoding="utf-8") as stdout, (out / "transcripts" / f"{name}.err").open("w") as stderr:
            exit_code = execute(cmd, sandbox.repo, sb.agent_env(sandbox, agent), stdout, stderr, args.timeout)
        record["seconds"] = round(time.monotonic() - start, 1)
        if not sb.login_link_intact(sandbox.home, agent):
            keep = True
            raise LoginReplaced(
                f"{agent} replaced its login link in {sandbox.home}; the newest token may be there. "
                "Check the real login before running again."
            )
        trajectory = sb.read_jsonl(transcript)
        checks = sb.run_level_checks(agent, condition, suite.skill, exit_code, trajectory)
        checks += sb.run_checks(case, sandbox, trajectory, suite.skill)
        record.update({
            "exit_code": exit_code, "skill_loaded": skill_loaded_of(checks),
            "usage": sb.usage_of(agent, trajectory), "checks": [c.__dict__ for c in checks],
        })
    except LoginReplaced:
        raise
    except Exception as exc:  # a run that could not start is a failed run, not a crashed batch
        record.update({"exit_code": None, "skill_loaded": None, "usage": {}, "error": str(exc),
                       "checks": [sb.CheckResult("agent_finished", False, f"error: {exc}").__dict__]})
    finally:
        if sandbox is not None and not keep:
            shutil.rmtree(sandbox.root, ignore_errors=True)
    record.setdefault("seconds", 0.0)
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
    missing = [a for a in sorted({r[0] for r in runs}) if not sb.login_file(a).is_file()]
    if missing:
        print("Login file not found for: " + ", ".join(f"{a} ({sb.login_file(a)})" for a in missing), file=sys.stderr)
        return 1
    if not args.yes and input("Start? This uses agent usage. [y/N] ").strip().lower() != "y":
        print("Not started.")
        return 1
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = args.work / "results" / f"{stamp}-{suite.skill}"
    (out / "transcripts").mkdir(parents=True)
    records = []
    stopped = False
    with (out / "results.jsonl").open("w", encoding="utf-8") as results:
        for n, (agent, condition, case, index) in enumerate(runs, 1):
            try:
                record = run_one(args, suite, out, agent, condition, case, index)
            except LoginReplaced as exc:
                print(f"Stopped: {exc}", file=sys.stderr)
                stopped = True
                break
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
    return 2 if stopped else 0


if __name__ == "__main__":
    sys.exit(main())
