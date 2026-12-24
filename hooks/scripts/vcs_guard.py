#!/usr/bin/env python3
"""Git hooks that protect main/dev/master and refuse AI attribution.

Standard library only; no network, no model, no change to the repository.
Design: docs/design/vcs-protection-hooks.md. Usage, from the managed wrappers:

    vcs_guard.py reference-transaction <state>   (ref updates on stdin)
    vcs_guard.py pre-commit
    vcs_guard.py commit-msg <message-file>
    vcs_guard.py pre-push <remote> <url>          (pushed refs on stdin)

Exit code 0 allows the operation; 1 refuses it, with the reason on stderr.
"""

from __future__ import annotations

import re
import subprocess
import sys

PROTECTED = ("main", "dev", "master")
PROTECTED_REFS = tuple(f"refs/heads/{name}" for name in PROTECTED)
GUARD_ID = "vcs-protected-branch-guard"
EARLY_ID = "vcs-protected-branch-early"
PUSH_ID = "vcs-push-guard"


def is_zero(object_id: str) -> bool:
    """All zeros: a missing ref, in SHA-1 or SHA-256 repositories.

    The reference-transaction wrapper written by the installer makes the same
    test in shell (`grep '^[0-9a-f]+ 0+ '`); keep the two in step.
    """
    return bool(object_id) and set(object_id) == {"0"}


# AI identities, matched precisely so that real people pass (design note,
# "vcs-no-ai-attribution"). A wrongly refused person is fixed here, in a
# reviewed change: there is deliberately no per-repository allowlist.
AI_EMAILS = {"noreply@anthropic.com", "noreply@openai.com"}
AI_EMAIL_PATTERNS = (
    re.compile(r"\+copilot@users\.noreply\.github\.com$", re.IGNORECASE),
)
BOT_NAME = re.compile(r"\[bot\]", re.IGNORECASE)
AI_PRODUCT_NAMES = re.compile(
    r"\b(claude code|claude (?:opus|sonnet|haiku|fable)|chatgpt|gpt-?\d|github copilot"
    r"|copilot agent|cursor agent|devin ai|openai codex|codex agent|gemini code assist)\b",
    re.IGNORECASE,
)
# Bare names that mean an AI when the trailer carries no email, or carries the
# vendor's address.
AI_BARE_NAMES = {"claude", "codex", "chatgpt", "copilot", "gemini", "cursor", "devin", "aider"}
AI_VENDOR_DOMAINS = ("anthropic.com", "openai.com", "github.com", "google.com", "cursor.com", "cognition.ai")
# Every GitHub user's private address; only the `+Copilot` form above is an AI.
PERSONAL_DOMAINS = ("users.noreply.github.com",)
# A name such as "Claude Opus 5.5" or "Codex Agent": an AI name followed only by
# these words or version numbers.
MODEL_WORDS = {
    "agent", "ai", "assistant", "assist", "bot", "cli", "code", "model",
    "opus", "sonnet", "haiku", "fable", "mini", "pro", "flash", "ultra",
}
# "with" names a tool; "by" only after "generated", since "Written by Claude
# Shannon" is a person.
CREDIT_LINE = re.compile(
    r"^\s*(?:🤖\s*)?(?:generated\s+(?:with|by|using)|(?:co-?)?(?:created|made|written|built)\s+(?:with|using))\s+\[?"
    r"(?:claude(?: code)?|chatgpt|openai|codex|github copilot|copilot|gemini|cursor|devin|aider)\b",
    re.IGNORECASE | re.MULTILINE,
)
TRAILER = re.compile(r"^([A-Za-z0-9][A-Za-z0-9-]*)\s*:\s*(.+?)\s*$")
# Trailer keys that credit someone; only their values are checked, so that
# "Refs: Claude Code hook schema" stays allowed.
IDENTITY_KEY = re.compile(
    r"^(?:co-[a-z-]+|[a-z-]*-(?:by|with)|ai(?:-[a-z]+)?|assistant|agent|model|tool|authors?)$",
    re.IGNORECASE,
)
IDENTITY = re.compile(r"^(?P<name>.*?)\s*<(?P<email>[^>]*)>\s*$")


class Refusal(Exception):
    """An operation the hooks refuse, with the message shown to the user."""


def git(*args: str, check: bool = False, stdin: str | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip() if result.returncode == 0 else ""


# ---- Attribution --------------------------------------------------------------


def is_ai_identity(value: str) -> bool:
    """Whether a trailer value (usually `Name <email>`) names an AI."""
    value = value.strip()
    if AI_PRODUCT_NAMES.search(value):
        return True
    if BOT_NAME.search(value):
        return True
    match = IDENTITY.match(value)
    if match is None:
        name, email = (value, "") if "@" not in value else ("", value.lower())
    else:
        name, email = match.group("name").strip(), match.group("email").strip().lower()
    if email in AI_EMAILS or any(p.search(email) for p in AI_EMAIL_PATTERNS):
        return True
    domain = email.rsplit("@", 1)[-1] if email else ""

    def within(domains: tuple[str, ...]) -> bool:
        return any(domain == d or domain.endswith("." + d) for d in domains)

    vendor = within(AI_VENDOR_DOMAINS) and not within(PERSONAL_DOMAINS)
    words = name.lower().split()
    if name.lower() in AI_BARE_NAMES and (not email or vendor):
        return True
    # "Claude Opus 5.5 <claude@anthropic.com>", "Codex Agent", but not
    # "Claude Dupont" or "Devin Smith <devin@google.com>".
    rest = words[1:]
    if (
        words
        and words[0] in AI_BARE_NAMES
        and rest
        and all(w in MODEL_WORDS or re.fullmatch(r"[\d.]+", w) for w in rest)
        and (not email or vendor)
    ):
        return True
    return False


def trailer_lines(message: str) -> list[tuple[str, str]]:
    """Credit-type `Key: value` lines anywhere after the subject.

    Deliberately wider than Git's trailer parser (last paragraph, trailing
    comments skipped, ...), so that no layout hides a trailer Git would read.
    """
    result = []
    for line in message.splitlines()[1:]:
        match = TRAILER.match(line)
        if match and IDENTITY_KEY.match(match.group(1)):
            result.append((match.group(1), match.group(2)))
    return result


def attribution_problems(message: str) -> list[str]:
    """Lines of a commit message that credit an AI or a tool."""
    problems = [f"{key}: {value}" for key, value in trailer_lines(message) if is_ai_identity(value)]
    problems += [m.group(0).strip() for m in CREDIT_LINE.finditer(message)]
    return problems


def strip_comments(message: str, comment_char: str) -> str:
    """Drop comment lines and the scissors section, as Git's default cleanup does."""
    lines = []
    for line in message.splitlines():
        if line.startswith(f"{comment_char} ------------------------ >8 ------------------------"):
            break
        if line.startswith(comment_char):
            continue
        lines.append(line)
    return "\n".join(lines)


def new_commit_problems(tips: list[str], exclude: list[str]) -> list[tuple[str, list[str]]]:
    """AI-attributed commits reachable from `tips` but from none of `exclude`.

    One `git log` pass; `--no-replace-objects` so `git replace` cannot hide a message.
    """
    if not tips:
        return []
    # Tips through stdin, deduplicated: a transaction may carry many thousand
    # refs. Git 2.39 takes no options on stdin, so the exclusions stay on the
    # command line, between two `--not`.
    revs = "\n".join(dict.fromkeys(tips)) + "\n"
    shas = git(
        "--no-replace-objects", "rev-list", "--not", *exclude, "--not", "--stdin",
        check=True, stdin=revs,
    ).split()
    found = []
    for sha, body in commit_messages(shas):
        problems = attribution_problems(body)
        if problems:
            found.append((sha, problems))
    return found


def commit_messages(shas: list[str]) -> list[tuple[str, str]]:
    """Raw messages read with `cat-file --batch`, so no byte in a message can
    break the parsing."""
    if not shas:
        return []
    result = subprocess.run(
        ["git", "--no-replace-objects", "cat-file", "--batch"],
        input=("\n".join(shas) + "\n").encode(),
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git cat-file failed: {result.stderr.decode(errors='replace').strip()}")
    data, pos, messages = result.stdout, 0, []
    for _ in shas:
        end = data.index(b"\n", pos)
        header = data[pos:end].split()
        if len(header) != 3:
            raise RuntimeError(f"unexpected cat-file output: {header!r}")
        size = int(header[2])
        body = data[end + 1 : end + 1 + size]
        pos = end + 1 + size + 1
        if header[1] == b"commit":
            _headers, _, message = body.partition(b"\n\n")
            messages.append((header[0].decode(), message.decode("utf-8", errors="replace")))
    return messages


def describe_attribution(found: list[tuple[str, list[str]]], hook_id: str = GUARD_ID) -> str:
    lines = [f"refused: AI or tool attribution in a commit (portable-agent-kit, {hook_id})."]
    for sha, problems in found[:5]:
        lines.append(f"  {sha[:12]}: " + "; ".join(problems))
    if len(found) > 5:
        lines.append(f"  … and {len(found) - 5} more")
    lines += [
        "AI agents, models, assistants, bots and tools are never credited, even on request.",
        "A new commit was not made: commit again without the line (not --amend, which",
        "rewrites the previous commit). Existing commits: reword them with",
        "`git rebase -i` (`reword`), dropping the line.",
    ]
    return "\n".join(lines)


# ---- Protected branches -------------------------------------------------------


def ref_value(ref: str) -> str:
    """The value of exactly `ref`, or '' if that ref does not exist.

    Never `rev-parse`, which would also find `refs/tags/<ref>`.
    """
    out = git("for-each-ref", "--format=%(objectname) %(refname)", ref, check=True)
    for line in out.splitlines():
        value, _, name = line.partition(" ")
        if name == ref:  # the pattern also matches `<ref>/...`
            return value
    return ""


def repository_has_refs() -> bool:
    return bool(git("for-each-ref", "--count=1", check=True))


def upstream_tip(branch: str) -> str:
    """Tip of the branch's same-named remote branch, or '' if it has none."""
    remote = git("config", f"branch.{branch}.remote")
    merge = git("config", f"branch.{branch}.merge")
    if not remote or remote == "." or merge != f"refs/heads/{branch}":
        return ""
    ref = f"refs/heads/{branch}"
    upstream = ""
    for line in git("for-each-ref", "--format=%(refname) %(upstream)", ref, check=True).splitlines():
        name, _, value = line.partition(" ")
        if name == ref:
            upstream = value
    if not upstream.startswith("refs/remotes/"):
        return ""
    return ref_value(upstream)


def creation_remotes() -> list[str]:
    """Remotes a new protected branch may be created from: `checkout.defaultRemote`,
    else the only remote, else `origin`."""
    remotes = git("remote").split()
    default = git("config", "checkout.defaultRemote")
    if default:
        return [default] if default in remotes else []
    if len(remotes) == 1:
        return remotes
    return ["origin"] if "origin" in remotes else []


def protected_update_allowed(new: str, ref: str) -> bool:
    """Rules 1-4 of the guard, in order (design note), plus creation from the remote."""
    if is_zero(new):  # deletion; also pack-refs removing the loose ref
        return True
    current = ref_value(ref)
    if new == current:  # no change; pack-refs create
        return True
    # `old` is all zeros also for an update without an expected old value
    # (`git update-ref <ref> <new>`), so existence is read, not assumed.
    if not current and not repository_has_refs():  # initial commit
        return True
    branch = ref[len("refs/heads/"):]
    tip = upstream_tip(branch)
    if tip and new == tip:
        return True
    # Creation from a same-named remote branch (`git switch dev`): Git writes
    # the tracking configuration only after the ref exists, so rule 4 cannot
    # see an upstream yet.
    if not current:
        for remote in creation_remotes():
            if new == ref_value(f"refs/remotes/{remote}/{branch}"):
                return True
    return False


def protected_refusal(ref: str, hook_id: str = GUARD_ID) -> str:
    branch = ref[len("refs/heads/"):]
    return "\n".join(
        [
            f"refused: `{branch}` is protected (portable-agent-kit, {hook_id}).",
            f"Work reaches `{branch}` only through a merged pull request, then `git pull --ff-only`.",
            "If this was a commit: nothing was committed and the changes are still staged;",
            "run `git switch -c <feature-branch>`, then commit again.",
            f"To update `{branch}` from the remote, use `git pull --ff-only`",
            f"(not `git fetch origin {branch}:{branch}`).",
        ]
    )


def reference_transaction(state: str, lines: list[str]) -> None:
    if state != "prepared":
        return
    tips = []
    for line in lines:
        parts = line.split()
        if len(parts) != 3:
            continue
        _old, new, ref = parts
        if not ref.startswith("refs/heads/"):
            continue
        if ref in PROTECTED_REFS and not protected_update_allowed(new, ref):
            raise Refusal(protected_refusal(ref))
        # Newer Git also reports symbolic-ref updates, as `ref:<target>`
        # values; they point at a ref, not at a new commit.
        if not is_zero(new) and not new.startswith("ref:"):
            tips.append(new)
    # In `prepared`, refs still hold their values from before the transaction.
    found = new_commit_problems(tips, ["--branches", "--remotes"])
    if found:
        raise Refusal(describe_attribution(found))


def pre_commit() -> None:
    for ref in PROTECTED_REFS:
        if git("symbolic-ref", "-q", ref):
            raise Refusal(
                f"refused: `{ref}` is a symbolic ref; protected branches must be plain branches "
                f"(portable-agent-kit, {EARLY_ID})."
            )
    head = git("symbolic-ref", "-q", "HEAD")
    if head in PROTECTED_REFS:
        unborn = not git("rev-parse", "-q", "--verify", "HEAD")
        if unborn and not repository_has_refs():
            return  # initial commit of a new repository
        raise Refusal(protected_refusal(head, EARLY_ID))


def commit_msg(path: str) -> None:
    with open(path, encoding="utf-8", errors="replace") as handle:
        message = handle.read()
    comment = git("config", "core.commentChar") or "#"
    if comment == "auto":
        comment = "#"
    problems = attribution_problems(strip_comments(message, comment))
    if problems:
        raise Refusal(
            "refused: AI or tool attribution in the commit message (portable-agent-kit, "
            "vcs-no-ai-attribution):\n  "
            + "\n  ".join(problems)
            + "\nNothing was committed: commit again without the line. AI agents, models,"
            "\nassistants, bots and tools are never credited, even on request."
        )


def pre_push(remote: str, lines: list[str]) -> None:
    tips = []
    for line in lines:
        parts = line.split()
        if len(parts) != 4:
            continue
        _local_ref, local_sha, remote_ref, remote_sha = parts
        if remote_ref in PROTECTED_REFS and not (is_zero(remote_sha) and not is_zero(local_sha)):
            branch = remote_ref[len("refs/heads/"):]
            raise Refusal(
                f"refused: pushing to `{branch}` on {remote} (portable-agent-kit, {PUSH_ID}).\n"
                "Changes reach protected branches through pull requests. Only creating a branch\n"
                "the remote does not have yet is allowed\n"
                "(the first push of a new repository, or a new `dev`)."
            )
        if not is_zero(local_sha):
            tips.append(local_sha)
    found = new_commit_problems(tips, ["--remotes"])
    if found:
        raise Refusal(describe_attribution(found, PUSH_ID))


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: vcs_guard.py <git-hook-event> [args]", file=sys.stderr)
        return 2
    event, args = argv[0], argv[1:]
    try:
        if event == "reference-transaction":
            reference_transaction(args[0] if args else "", sys.stdin.read().splitlines())
        elif event == "pre-commit":
            pre_commit()
        elif event == "commit-msg":
            if not args:
                print("usage: vcs_guard.py commit-msg <message-file>", file=sys.stderr)
                return 2
            commit_msg(args[0])
        elif event == "pre-push":
            pre_push(args[0] if args else "origin", sys.stdin.read().splitlines())
        else:
            print(f"vcs_guard.py: unknown event {event!r}", file=sys.stderr)
            return 2
    except Refusal as refusal:
        print(str(refusal), file=sys.stderr)
        return 1
    except (RuntimeError, OSError, ValueError) as error:
        # Fail closed: an unchecked change is refused, not allowed.
        print(f"refused: the portable-agent-kit VCS guard could not check this change: {error}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
