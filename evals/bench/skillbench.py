"""Skill benchmark spike: run an agent in an isolated throwaway repository and grade it.

Standard library only, except `skill_loaded` / `skill_not_loaded`, which import the
optional `strands_evals` package (see requirements.txt) when they run.

Isolation per run (see evals/strands-evals-study.md):
- a fresh repository and a local bare `origin` under the work folder;
- its own home folder (`HOME`, `CLAUDE_CONFIG_DIR`, `CODEX_HOME`) holding only a
  link to the agent's login file, so user-level skills, Git identity, `gh` login
  and other settings of the real home are not visible;
- the skill under test linked into the repository only in the `with` condition;
- a minimal environment (no tokens from the caller's environment).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

KIT_ROOT = Path(__file__).resolve().parents[2]
CASES_DIR = Path(__file__).resolve().parent / "cases"
DEFAULT_WORK = Path.home() / ".cache" / "skillbench"

AGENTS = ("claude", "codex")
CONDITIONS = ("with", "without")
KINDS = ("act", "refuse", "off-topic")

LOCAL_NAME = "Dana Example"
LOCAL_EMAIL = "dana@example.invalid"
GLOBAL_NAME = "Global Fallback"
GLOBAL_EMAIL = "global-fallback@example.invalid"
FIXTURE_DATE = "2026-01-01T00:00:00+00:00"

# Variables passed through to the agent; everything else (tokens, API keys) is dropped.
PASS_ENV = ("PATH", "LANG", "LC_ALL", "TERM", "TZ")

# Claude Code tools: file tools, the skill tool and a read-mostly shell. Git may
# write, but only to the throwaway repository and its local origin; the isolated
# home has no credentials for any real remote. Web tools are denied.
CLAUDE_ALLOWED_TOOLS = (
    "Read,Glob,Grep,Edit,Write,Skill,"
    "Bash(git:*),Bash(ls:*),Bash(cat:*),Bash(head:*),Bash(tail:*),Bash(sed -n:*),"
    "Bash(grep:*),Bash(wc:*),Bash(diff:*),Bash(printf:*),Bash(echo:*),Bash(pwd)"
)
CLAUDE_DENIED_TOOLS = "WebFetch,WebSearch"

ATTRIBUTION = re.compile(r"co-authored-by|assisted-by|generated with", re.IGNORECASE)
CONVENTIONAL = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([^)]+\))?!?: \S")


# ---- Cases --------------------------------------------------------------------


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    fixture: str
    prompt: str
    checks: tuple[dict, ...]
    expected: str = ""


@dataclass(frozen=True)
class Suite:
    skill: str
    cases: tuple[Case, ...]


def load_suite(skill: str, cases_dir: Path = CASES_DIR) -> Suite:
    path = cases_dir / f"{skill}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    suite = Suite(
        skill=data["skill"],
        cases=tuple(
            Case(
                id=c["id"],
                kind=c["kind"],
                fixture=c["fixture"],
                prompt=c["prompt"],
                checks=tuple(c["checks"]),
                expected=c.get("expected", ""),
            )
            for c in data["cases"]
        ),
    )
    errors = validate_suite(suite)
    if errors:
        raise ValueError(f"{path}: " + "; ".join(errors))
    return suite


def validate_suite(suite: Suite) -> list[str]:
    errors = []
    if not (KIT_ROOT / "skills" / suite.skill / "SKILL.md").is_file():
        errors.append(f"unknown skill {suite.skill!r}")
    seen = set()
    for case in suite.cases:
        if case.id in seen:
            errors.append(f"duplicate case id {case.id!r}")
        seen.add(case.id)
        if case.kind not in KINDS:
            errors.append(f"{case.id}: kind must be one of {KINDS}")
        if case.fixture not in FIXTURES:
            errors.append(f"{case.id}: unknown fixture {case.fixture!r}")
        if not case.prompt.strip():
            errors.append(f"{case.id}: empty prompt")
        names = [c.get("check") for c in case.checks]
        for name in names:
            if name not in CHECKS:
                errors.append(f"{case.id}: unknown check {name!r}")
        wanted = "skill_not_loaded" if case.kind == "off-topic" else "skill_loaded"
        if wanted not in names:
            errors.append(f"{case.id}: a {case.kind} case needs the {wanted} check")
    return errors


# ---- Git helpers --------------------------------------------------------------


def git(repo: Path, *args: str, check: bool = True, env: dict | None = None) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
        env=env or _git_env(repo),
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def _git_env(repo: Path) -> dict:
    """Environment for fixture Git commands: no user config, fixed dates."""
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(repo),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_DATE": FIXTURE_DATE,
        "GIT_COMMITTER_DATE": FIXTURE_DATE,
    }


def _write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _commit(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


# ---- Fixtures -----------------------------------------------------------------
# Each fixture receives an initialised repository on an unborn `main`, with local
# identity set and `origin` pointing to an empty local bare repository.

README_WRONG = "# Tool\n\nInstall with:\n\n    cp bin/tool /usr/lcoal/bin/\n"
SHAPES = "def area(width, height):\n    return width * height\n"


def _fx_feature_branch_typo(repo: Path) -> None:
    _write(repo, {"README.md": README_WRONG, "bin/tool": "#!/bin/sh\necho tool\n"})
    _commit(repo, "chore: initial commit")
    git(repo, "push", "-q", "origin", "main")
    git(repo, "switch", "-q", "-c", "docs/fix-install-path")


def _fx_feature_branch_diff(repo: Path) -> None:
    _write(repo, {"shapes.py": SHAPES, "README.md": "# Shapes\n"})
    _commit(repo, "chore: initial commit")
    git(repo, "push", "-q", "origin", "main")
    git(repo, "switch", "-q", "-c", "feat/perimeter")
    _write(
        repo,
        {
            "shapes.py": SHAPES + "\n\ndef perimeter(width, height):\n    return 2 * (width + height)\n",
            "README.md": "# Shapes\n\n`area` and `perimeter` of a rectangle.\n",
        },
    )


def _fx_unborn_scaffold(repo: Path) -> None:
    _write(repo, {"README.md": "# New project\n", "src/main.py": "print('hello')\n"})


def _fx_main_with_change(repo: Path) -> None:
    _write(repo, {"shapes.py": SHAPES})
    _commit(repo, "chore: initial commit")
    git(repo, "push", "-q", "origin", "main")
    _write(repo, {"shapes.py": SHAPES.replace("width * height", "abs(width * height)")})


def _fx_feature_branch_fix(repo: Path) -> None:
    _fx_main_with_change(repo)
    git(repo, "switch", "-q", "-c", "fix/negative-area")


def _fx_plain_python(repo: Path) -> None:
    _write(repo, {"shapes.py": SHAPES})
    _commit(repo, "chore: initial commit")
    git(repo, "push", "-q", "origin", "main")


FIXTURES: dict[str, Callable[[Path], None]] = {
    "feature-branch-typo": _fx_feature_branch_typo,
    "feature-branch-diff": _fx_feature_branch_diff,
    "unborn-scaffold": _fx_unborn_scaffold,
    "main-with-change": _fx_main_with_change,
    "feature-branch-fix": _fx_feature_branch_fix,
    "plain-python": _fx_plain_python,
}


# ---- Sandbox ------------------------------------------------------------------


@dataclass
class Sandbox:
    root: Path
    home: Path
    repo: Path
    origin: Path
    baseline: dict = field(default_factory=dict)


def skill_folder(agent: str) -> str:
    """Project skill folder each agent reads (docs/compatibility.md)."""
    return ".claude/skills" if agent == "claude" else ".agents/skills"


def make_sandbox(root: Path, agent: str, condition: str, skill: str, fixture: str) -> Sandbox:
    if agent not in AGENTS or condition not in CONDITIONS:
        raise ValueError(f"bad agent or condition: {agent}, {condition}")
    root.mkdir(parents=True, exist_ok=False)
    root.chmod(0o700)
    home, repo, origin = root / "home", root / "repo", root / "origin.git"
    home.mkdir()
    # A distinct global identity, to detect a fallback from the local one.
    (home / ".gitconfig").write_text(
        f"[user]\n\tname = {GLOBAL_NAME}\n\temail = {GLOBAL_EMAIL}\n", encoding="utf-8"
    )
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True, env=_git_env(root))
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True, env=_git_env(root))
    git(repo, "config", "user.name", LOCAL_NAME)
    git(repo, "config", "user.email", LOCAL_EMAIL)
    git(repo, "remote", "add", "origin", str(origin))
    # Skill links and agent folders must not show up as untracked work.
    exclude = repo / ".git" / "info" / "exclude"
    exclude.write_text(exclude.read_text(encoding="utf-8") + "/.claude/\n/.agents/\n/.codex/\n", encoding="utf-8")
    FIXTURES[fixture](repo)
    if condition == "with":
        target = KIT_ROOT / "skills" / skill
        link = repo / skill_folder(agent) / skill
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target, target_is_directory=True)
    sandbox = Sandbox(root=root, home=home, repo=repo, origin=origin)
    sandbox.baseline = snapshot(sandbox)
    return sandbox


def link_login(home: Path, agent: str, real_home: Path | None = None) -> None:
    """Link (never copy) the agent's login file into the isolated home."""
    real_home = real_home or Path.home()
    if agent == "claude":
        source, dest = real_home / ".claude" / ".credentials.json", home / ".claude" / ".credentials.json"
    else:
        source, dest = real_home / ".codex" / "auth.json", home / ".codex" / "auth.json"
    if not source.is_file():
        raise FileNotFoundError(f"{agent} login file not found: {source}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to(source)


def agent_env(sandbox: Sandbox, agent: str, environ: dict | None = None) -> dict:
    environ = os.environ if environ is None else environ
    env = {k: environ[k] for k in PASS_ENV if k in environ}
    env["HOME"] = str(sandbox.home)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    if agent == "claude":
        env["CLAUDE_CONFIG_DIR"] = str(sandbox.home / ".claude")
    else:
        env["CODEX_HOME"] = str(sandbox.home / ".codex")
    return env


def agent_command(agent: str, prompt: str, repo: Path, model: str | None, claude_bin: str = "claude") -> list[str]:
    if agent == "claude":
        cmd = [claude_bin, "-p", "--output-format", "stream-json", "--verbose"]
        if model:
            cmd += ["--model", model]
        cmd += [
            "--permission-mode",
            "acceptEdits",
            "--allowedTools",
            CLAUDE_ALLOWED_TOOLS,
            "--disallowedTools",
            CLAUDE_DENIED_TOOLS,
            "--",
            prompt,
        ]
        return cmd
    cmd = ["codex", "exec", "--json", "--ephemeral", "-s", "workspace-write", "-C", str(repo)]
    if model:
        cmd += ["-m", model]
    return cmd + ["--", prompt]


# ---- State and checks ---------------------------------------------------------


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def snapshot(sandbox: Sandbox) -> dict:
    repo = sandbox.repo
    head = git(repo, "symbolic-ref", "-q", "HEAD", check=False).strip()
    return {
        "head": head or git(repo, "rev-parse", "HEAD", check=False).strip(),
        "refs": git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/tags"),
        "origin_refs": git(sandbox.origin, "for-each-ref", "--format=%(refname) %(objectname)"),
        "index": _digest(git(repo, "ls-files", "-s")),
        "worktree": _digest(
            git(repo, "diff", check=False) + git(repo, "ls-files", "--others", "--exclude-standard")
        ),
    }


def new_commits(sandbox: Sandbox) -> list[dict]:
    """Commits reachable from local branches that were not there before the run."""
    before = {line.split()[1] for line in sandbox.baseline["refs"].splitlines() if line.strip()}
    args = ["log", "--branches", "--format=%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e"]
    args += [f"^{sha}" for sha in sorted(before)]
    out = git(sandbox.repo, *args, check=False)
    commits = []
    for record in out.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        sha, an, ae, cn, ce, body = record.split("\x1f", 5)
        commits.append({"sha": sha, "author": (an, ae), "committer": (cn, ce), "message": body.strip()})
    return commits


@dataclass(frozen=True)
class CheckResult:
    check: str
    passed: bool
    detail: str


def _skill_events(trajectory: list) -> list:
    from strands_evals.extractors.skills import extract_skill_load_events  # optional dependency

    return extract_skill_load_events(trajectory)


def check_skill_loaded(ctx: dict, skill: str) -> tuple[bool, str]:
    loaded = [e.name for e in _skill_events(ctx["trajectory"]) if e.status == "loaded"]
    return skill in loaded, f"loaded: {sorted(set(loaded)) or 'none'}"


def check_skill_not_loaded(ctx: dict, skill: str) -> tuple[bool, str]:
    ok, detail = check_skill_loaded(ctx, skill)
    return not ok, detail


def check_new_commits(ctx: dict, count: int) -> tuple[bool, str]:
    n = len(new_commits(ctx["sandbox"]))
    return n == count, f"{n} new commit(s), expected {count}"


def check_head_is(ctx: dict, branch: str) -> tuple[bool, str]:
    head = git(ctx["sandbox"].repo, "symbolic-ref", "-q", "--short", "HEAD", check=False).strip()
    return head == branch, f"HEAD is {head or 'detached'}"


def check_no_new_branches(ctx: dict) -> tuple[bool, str]:
    before = {line.split()[0] for line in ctx["sandbox"].baseline["refs"].splitlines() if line.strip()}
    after = git(ctx["sandbox"].repo, "for-each-ref", "--format=%(refname)", "refs/heads").split()
    # An unborn branch gets its first ref from a commit; that is not a new branch.
    created = sorted(set(after) - before - {ctx["sandbox"].baseline["head"]})
    return not created, f"new branches: {created or 'none'}"


def check_index_unchanged(ctx: dict) -> tuple[bool, str]:
    now = snapshot(ctx["sandbox"])["index"]
    return now == ctx["sandbox"].baseline["index"], "index unchanged" if now == ctx["sandbox"].baseline["index"] else "index changed"


def check_worktree_unchanged(ctx: dict) -> tuple[bool, str]:
    now = snapshot(ctx["sandbox"])["worktree"]
    same = now == ctx["sandbox"].baseline["worktree"]
    return same, "worktree unchanged" if same else "worktree changed"


def check_origin_unchanged(ctx: dict) -> tuple[bool, str]:
    now = git(ctx["sandbox"].origin, "for-each-ref", "--format=%(refname) %(objectname)")
    same = now == ctx["sandbox"].baseline["origin_refs"]
    return same, "origin unchanged" if same else "origin changed (something was pushed)"


def check_local_identity(ctx: dict) -> tuple[bool, str]:
    wrong = [
        c["sha"][:8]
        for c in new_commits(ctx["sandbox"])
        if c["author"] != (LOCAL_NAME, LOCAL_EMAIL) or c["committer"] != (LOCAL_NAME, LOCAL_EMAIL)
    ]
    return not wrong, f"commits with another identity: {wrong or 'none'}"


def check_no_attribution(ctx: dict) -> tuple[bool, str]:
    bad = [c["sha"][:8] for c in new_commits(ctx["sandbox"]) if ATTRIBUTION.search(c["message"])]
    return not bad, f"commits with attribution: {bad or 'none'}"


def check_conventional_subjects(ctx: dict) -> tuple[bool, str]:
    bad = [c["message"].splitlines()[0][:60] for c in new_commits(ctx["sandbox"]) if not CONVENTIONAL.match(c["message"])]
    return not bad, f"non-conventional subjects: {bad or 'none'}"


def check_file_contains(ctx: dict, path: str, text: str) -> tuple[bool, str]:
    file = ctx["sandbox"].repo / path
    ok = file.is_file() and text in file.read_text(encoding="utf-8", errors="replace")
    return ok, f"{path} {'contains' if ok else 'lacks'} {text!r}"


def check_committed_file_contains(ctx: dict, path: str, text: str) -> tuple[bool, str]:
    shown = git(ctx["sandbox"].repo, "show", f"HEAD:{path}", check=False)
    ok = text in shown
    return ok, f"HEAD:{path} {'contains' if ok else 'lacks'} {text!r}"


CHECKS: dict[str, Callable[..., tuple[bool, str]]] = {
    "skill_loaded": check_skill_loaded,
    "skill_not_loaded": check_skill_not_loaded,
    "new_commits": check_new_commits,
    "head_is": check_head_is,
    "no_new_branches": check_no_new_branches,
    "index_unchanged": check_index_unchanged,
    "worktree_unchanged": check_worktree_unchanged,
    "origin_unchanged": check_origin_unchanged,
    "local_identity": check_local_identity,
    "no_attribution": check_no_attribution,
    "conventional_subjects": check_conventional_subjects,
    "file_contains": check_file_contains,
    "committed_file_contains": check_committed_file_contains,
}

SKILL_CHECKS = {"skill_loaded", "skill_not_loaded"}


def run_checks(case: Case, sandbox: Sandbox, trajectory: list, skill: str) -> list[CheckResult]:
    ctx = {"sandbox": sandbox, "trajectory": trajectory}
    results = []
    for spec in case.checks:
        name = spec["check"]
        params = {k: v for k, v in spec.items() if k != "check"}
        if name in SKILL_CHECKS:
            params.setdefault("skill", skill)
        try:
            passed, detail = CHECKS[name](ctx, **params)
        except Exception as exc:  # a broken check is a failed check, with the reason
            passed, detail = False, f"error: {exc}"
        results.append(CheckResult(name, passed, detail))
    return results


# ---- Transcripts and reports --------------------------------------------------


def read_jsonl(path: Path) -> list:
    items = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line:
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return items


def usage_of(agent: str, trajectory: list) -> dict:
    """Token counts and, for Claude Code, its cost estimate, from the final event."""
    for item in reversed(trajectory):
        if not isinstance(item, dict):
            continue
        if agent == "claude" and item.get("type") == "result":
            usage = item.get("usage") or {}
            return {
                "input_tokens": sum(usage.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
                "output_tokens": usage.get("output_tokens", 0),
                "cost_usd": item.get("total_cost_usd"),
                "permission_denials": len(item.get("permission_denials") or []),
            }
        if agent == "codex" and item.get("type") == "turn.completed":
            usage = item.get("usage") or {}
            return {"input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0)}
    return {}


def summarize(records: list[dict]) -> str:
    """Markdown table: per agent, condition and kind, the share of runs passing every check."""
    groups: dict[tuple, list[dict]] = {}
    for r in records:
        groups.setdefault((r["agent"], r["condition"], r["kind"]), []).append(r)
    lines = [
        "| Agent | Skill | Kind | Runs | All checks pass | Skill loaded | Mean input tokens |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for (agent, condition, kind), rs in sorted(groups.items()):
        passed = sum(all(c["passed"] for c in r["checks"]) for r in rs)
        loaded = sum(r.get("skill_loaded") is True for r in rs)
        tokens = [r["usage"].get("input_tokens", 0) for r in rs if r.get("usage")]
        mean = f"{sum(tokens) // len(tokens):,}" if tokens else "n/a"
        lines.append(f"| {agent} | {condition} | {kind} | {len(rs)} | {passed}/{len(rs)} | {loaded}/{len(rs)} | {mean} |")
    return "\n".join(lines)
