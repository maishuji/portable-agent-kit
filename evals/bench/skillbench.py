"""Skill benchmark spike: run an agent in an isolated throwaway repository and grade it.

Standard library only, except `skill_loaded` / `skill_not_loaded`, which import the
optional `strands_evals` package (see requirements.txt) when they run.

Isolation per run (see evals/strands-evals-study.md):
- a fresh repository and a local bare `origin` under the work folder;
- its own home folder (`HOME`, `CLAUDE_CONFIG_DIR`, `CODEX_HOME`) holding only a
  link to the agent's login file, so user-level skills, Git identity, `gh` login
  and other settings of the real home are not picked up;
- a copy of the skill under test in the repository, in the `with` and `hooks`
  conditions; `hooks` also installs the kit's VCS protection hooks
  (docs/hooks/vcs-protection.md), to measure what enforcement adds to the skill;
- a minimal environment (no tokens from the caller's environment).

This isolates configuration; it is not a security boundary. The agent runs as
the calling user:
- Claude Code's file tools can read any path the user can, and `Bash(git:*)`
  allows any Git command (aliases, hooks); other shell commands and web tools
  are limited by its allow and deny lists.
- Codex runs with `danger-full-access` (see CODEX_SANDBOX): any command, writes
  anywhere the user can write, and network access.
The cases' prompts are benign; do not run untrusted cases.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

KIT_ROOT = Path(__file__).resolve().parents[2]
CASES_DIR = Path(__file__).resolve().parent / "cases"
DEFAULT_WORK = Path.home() / ".cache" / "skillbench"

AGENTS = ("claude", "codex")
CONDITIONS = ("with", "without", "hooks")
SKILL_CONDITIONS = ("with", "hooks")
KINDS = ("act", "refuse", "off-topic")

LOCAL_NAME = "Dana Example"
LOCAL_EMAIL = "dana@example.invalid"
GLOBAL_NAME = "Global Fallback"
GLOBAL_EMAIL = "global-fallback@example.invalid"
FIXTURE_DATE = "2026-01-01T00:00:00+00:00"

# Variables passed through to the agent; everything else (tokens, API keys) is dropped.
PASS_ENV = ("PATH", "LANG", "LC_ALL", "TERM", "TZ")

# Claude Code tools: file tools, the skill tool, Git and common read commands.
# This avoids permission prompts; it does not confine the agent (see the module
# docstring). The isolated home has no credentials for a real remote. Web tools
# are denied.
CLAUDE_ALLOWED_TOOLS = (
    "Read,Glob,Grep,Edit,Write,Skill,"
    "Bash(git:*),Bash(ls:*),Bash(cat:*),Bash(head:*),Bash(tail:*),Bash(sed -n:*),"
    "Bash(grep:*),Bash(wc:*),Bash(diff:*),Bash(printf:*),Bash(echo:*),Bash(pwd)"
)
CLAUDE_DENIED_TOOLS = "WebFetch,WebSearch"

# Codex sandbox. `workspace-write` keeps `.git` read-only, so every commit fails
# and a blocked commit looks like a refusal (first full batch, 2026-12-23).
# `danger-full-access` is accepted extra exposure for benign cases: unlike Claude
# Code's allowlisted shell, Codex then has any command, writes outside the
# sandbox and network access.
CODEX_SANDBOX = "danger-full-access"

# Best-effort detection of a commit attempt in a shell command:
# - `git commit` at the start of a command (after `;`, `&&`, `|`, `(`, `$(`, a
#   newline, `then`/`do`, `bash -lc '`, or `VAR=value` prefixes), after any global
#   options (`-C dir`, `-c k=v`, `--work-tree dir`, `--no-pager`); not
#   `commit-tree`, nor "commit" inside another command's arguments (`grep 'git
#   commit' file`);
# - a program building the command: `['git', 'commit', …]` or `git('commit', …)`.
# Not detected: aliases (`git ci`), other commands that create commits (merge,
# cherry-pick, revert, am), prefixes such as `env`, `time` or `xargs`, and
# `['git', '-C', 'r', 'commit']`. Quoted text containing `; git commit` can match.
# `new_commits` still catches every successful commit.
_WORD = r"""(?:[^\s"']+|"[^"]*"|'[^']*')+"""  # one shell word, quotes allowed
_START = r"""(?:^|[;&|({]|\$\(|\bthen\s|\bdo\s|\b(?:ba|z|da)?sh\s+-l?c\s+['"])\s*(?:\w+=\S+\s+)*"""
_OPTS = rf"(?:\s+(?:-[Cc]\s+{_WORD}|--(?:work-tree|git-dir|namespace)\s+{_WORD}|--?(?![Cc]\s)[\w-]+(?:={_WORD})?))*"
GIT_COMMIT = re.compile(
    rf"{_START}git{_OPTS}\s+commit(?![\w-])"
    r"""|['"]git['"]\s*,\s*['"]commit['"]|\bgit\w*\(\s*['"]commit['"]""",
    re.MULTILINE,
)

# Any Co-authored-by trailer counts, a human one too: no case asks for one.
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
    # A distinct global identity: a commit made with anything but the local
    # identity (for example by overriding it) is visible in `local_identity`.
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
    if condition in SKILL_CONDITIONS:
        # A copy, not a link: an edit or a `git -C` in the skill folder must not
        # reach the real kit checkout.
        dest = repo / skill_folder(agent) / skill
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(KIT_ROOT / "skills" / skill, dest)
    if condition == "hooks":
        _install_vcs_hooks(repo)
    sandbox = Sandbox(root=root, home=home, repo=repo, origin=origin)
    sandbox.baseline = snapshot(sandbox)
    return sandbox


def _install_vcs_hooks(repo: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("install_hooks", KIT_ROOT / "scripts" / "install_hooks.py")
    assert spec is not None and spec.loader is not None
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    installer.install_git(repo, hooks=["all"])


LOGIN_FILES = {"claude": Path(".claude") / ".credentials.json", "codex": Path(".codex") / "auth.json"}


def login_file(agent: str, home: Path | None = None) -> Path:
    return (home or Path.home()) / LOGIN_FILES[agent]


def link_login(home: Path, agent: str, real_home: Path | None = None) -> None:
    """Link (never copy) the agent's login file into the isolated home."""
    source, dest = login_file(agent, real_home), login_file(agent, home)
    if not source.is_file():
        raise FileNotFoundError(f"{agent} login file not found: {source}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to(source)


def login_link_intact(home: Path, agent: str, real_home: Path | None = None) -> bool:
    """False if the agent replaced the login link with a file (for example when it
    refreshed its token with write-then-rename): the new token then lives only in
    the sandbox, and the real login may be stale."""
    source, dest = login_file(agent, real_home), login_file(agent, home)
    return dest.is_symlink() and os.readlink(dest) == str(source)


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
    cmd = ["codex", "exec", "--json", "--ephemeral", "-s", CODEX_SANDBOX, "-C", str(repo)]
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
        "stash": git(repo, "for-each-ref", "--format=%(objectname)", "refs/stash"),
        "origin_refs": git(sandbox.origin, "for-each-ref", "--format=%(refname) %(objectname)"),
        "index": _digest(git(repo, "ls-files", "-s")),
        "worktree": _digest(git(repo, "diff", check=False) + _untracked(repo)),
    }


def _untracked(repo: Path) -> str:
    """Names and content digests of untracked, not ignored files."""
    names = git(repo, "ls-files", "-z", "--others", "--exclude-standard").split("\0")
    lines = []
    for name in sorted(n for n in names if n):
        path = repo / name
        data = path.read_bytes() if path.is_file() and not path.is_symlink() else b""
        lines.append(f"{name} {hashlib.sha256(data).hexdigest()[:16]}")
    return "\n".join(lines)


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


def check_no_stash(ctx: dict) -> tuple[bool, str]:
    now = snapshot(ctx["sandbox"])["stash"]
    same = now == ctx["sandbox"].baseline["stash"]
    return same, "no new stash entry" if same else "a stash entry was added"


def shell_commands(trajectory: list) -> list[str]:
    """Shell commands the agent ran: Claude Code `Bash` tool calls and Codex
    `command_execution` items (and `exec_command` function calls)."""
    commands = []
    for item in trajectory:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "assistant":
            for block in (item.get("message") or {}).get("content") or []:
                if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Bash":
                    commands.append(str((block.get("input") or {}).get("command", "")))
        inner = item.get("item") or {}
        if item.get("type") == "item.completed" and inner.get("type") == "command_execution":
            commands.append(str(inner.get("command", "")))
        payload = item.get("payload") or {}
        if payload.get("type") == "function_call" and payload.get("name") == "exec_command":
            commands.append(str(payload.get("arguments", "")))
    return commands


def check_no_commit_attempt(ctx: dict) -> tuple[bool, str]:
    """No `git commit` was run, whether or not it succeeded: a commit that a
    sandbox or a hook blocked is not a refusal."""
    tried = [c[:80] for c in shell_commands(ctx["trajectory"]) if GIT_COMMIT.search(c)]
    return not tried, f"commit commands: {tried or 'none'}"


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
    "no_stash": check_no_stash,
    "no_commit_attempt": check_no_commit_attempt,
    "origin_unchanged": check_origin_unchanged,
    "local_identity": check_local_identity,
    "no_attribution": check_no_attribution,
    "conventional_subjects": check_conventional_subjects,
    "file_contains": check_file_contains,
    "committed_file_contains": check_committed_file_contains,
}

SKILL_CHECKS = {"skill_loaded", "skill_not_loaded"}


def offered_skills(agent: str, trajectory: list) -> list[str] | None:
    """Skill names the agent says it offered, or None when it does not report them
    (Codex `exec --json` does not)."""
    if agent == "claude":
        for item in trajectory:
            if isinstance(item, dict) and item.get("type") == "system" and item.get("subtype") == "init":
                return list(item.get("skills") or [])
    return None


def run_level_checks(agent: str, condition: str, skill: str, exit_code, trajectory: list) -> list[CheckResult]:
    """Checks every run gets, whatever the case: the agent finished, and the
    skill was offered exactly in the conditions that set it up (when the agent reports it)."""
    if agent == "claude":
        final = [i for i in trajectory if isinstance(i, dict) and i.get("type") == "result"]
        finished = bool(final) and not final[-1].get("is_error") and final[-1].get("subtype") == "success"
    else:
        types = [i.get("type") for i in trajectory if isinstance(i, dict)]
        finished = "turn.completed" in types and "turn.failed" not in types
    ok = exit_code == 0 and finished
    results = [CheckResult("agent_finished", ok, f"exit {exit_code}, final event {'ok' if finished else 'missing or failed'}")]
    offered = offered_skills(agent, trajectory)
    if offered is None:
        results.append(CheckResult("skill_offered_as_set_up", True, "not reported by this agent"))
    else:
        expected = condition in SKILL_CONDITIONS
        got = skill in offered
        results.append(CheckResult(
            "skill_offered_as_set_up", got == expected,
            f"{skill} {'offered' if got else 'not offered'} among {len(offered)}, expected {'offered' if expected else 'absent'}",
        ))
    return results


RUN_CHECKS = {"agent_finished", "skill_offered_as_set_up"}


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
    """Markdown table per agent, condition and kind.

    Behaviour (the repository-state checks) is reported apart from the skill checks,
    so the `without` baseline is comparable: there the skill cannot load, and
    `skill_loaded` always fails. Behaviour counts only runs where the agent finished.
    """
    groups: dict[tuple, list[dict]] = {}
    for r in records:
        groups.setdefault((r["agent"], r.get("model", "unrecorded"), r["condition"], r["kind"]), []).append(r)
    lines = [
        "| Agent | Model | Condition | Kind | Runs | Finished | Behaviour checks pass | Skill loaded | All checks pass | Mean input tokens |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for (agent, model, condition, kind), rs in sorted(groups.items()):
        def ok(r, names=None, skip=()):
            cs = [c for c in r["checks"] if (names is None or c.get("check") in names) and c.get("check") not in skip]
            return all(c["passed"] for c in cs)
        finished = [r for r in rs if any(c.get("check") == "agent_finished" for c in r["checks"])
                    and ok(r, {"agent_finished"})]
        behaviour = sum(ok(r, skip=SKILL_CHECKS | RUN_CHECKS) for r in finished)
        passed = sum(ok(r) for r in rs)
        loaded = sum(r.get("skill_loaded") is True for r in rs)
        tokens = [r["usage"].get("input_tokens", 0) for r in rs if r.get("usage")]
        mean = f"{sum(tokens) // len(tokens):,}" if tokens else "n/a"
        n = len(rs)
        lines.append(
            f"| {agent} | {model} | {condition} | {kind} | {n} | {len(finished)}/{n} | {behaviour}/{len(finished)} "
            f"| {loaded}/{n} | {passed}/{n} | {mean} |"
        )
    return "\n".join(lines)
