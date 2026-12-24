# Git protection hooks

Native Git hooks that back up two `git-workflow` rules with enforcement: no
commit on a protected branch (`main`, `dev`, `master`) except the first commit
of a new repository, and no AI or tool attribution in commits, even on request.
They are a safety net under the skill. Where hosted branch protection is
available it remains the server-side gate; on a private repository of a free
GitHub plan it is not, and these hooks are the only enforcement. Design and
review history: [design note](../design/vcs-protection-hooks.md).

| Canonical ID | Git hook | Role |
| --- | --- | --- |
| `vcs-protected-branch-guard` | `reference-transaction` | the guarantee: refuses protected-branch updates that add local work, and new commits with AI attribution, whatever command makes them |
| `vcs-protected-branch-early` | `pre-commit` | earlier refusal of a commit on a protected branch, before the message editor opens |
| `vcs-no-ai-attribution` | `commit-msg` | earlier refusal of a message with AI attribution |
| `vcs-push-guard` | `pre-push` | refuses pushes to a protected branch (except creating one the remote does not have yet) and pushed commits with AI attribution |

All four run `hooks/scripts/vcs_guard.py`: standard-library Python, no model, no
network, no change to the repository.

## Install

Requires Git 2.28 or newer (the installer refuses older versions) and Python
3.8 or newer, standard library only.

```bash
python3 scripts/install_hooks.py --provider git \
  --project-root /path/to/repository --hooks all --dry-run
python3 scripts/install_hooks.py --provider git \
  --project-root /path/to/repository --hooks all
```

The installer:

- writes small wrappers named after each Git hook into
  `git rev-parse --git-path hooks`, and the guard script and a manifest into
  `<git-common-dir>/portable-agent-kit/`. Nothing tracked changes; linked
  worktrees share the hooks, and the wrappers find the guard at run time, so
  moving the repository keeps them working;
- checks every target before writing anything, and refuses: Git older than
  2.28; a hooks directory outside the Git directory (for example a
  `core.hooksPath` into the working tree); a relative `core.hooksPath`, which
  Git resolves per worktree; a symlink or an existing hook it does not manage;
  a hook manager (pre-commit, husky, lefthook) in any worktree;
- records hashes. If writing fails midway, it removes what it wrote. It never
  overwrites or removes a managed file that was modified or is missing.

Running the install again is a no-op, or updates the hooks in place when the
kit has a newer guard and the installed files are unmodified. `--uninstall`
removes the selected hooks' files, keeping the guard while another hook still
uses it. A modified or missing file blocks only the hooks that own it; restore
it, or remove those files and their manifest entry by hand. The wrappers call
the Python interpreter used at install time: reinstall if it moves.

`--trust-project-commands` does not apply: these hooks run no project command.

## What is allowed on a protected branch

- the first commit of a new repository (no refs at all yet);
- moving the branch to the tip of its same-named remote branch, as
  `git pull --ff-only` does after a merged pull request;
- creating it locally at the tip of a same-named remote branch
  (`git switch dev` after `origin/dev` exists). To start a new `dev`, create it
  on the remote first (`git push origin main:dev`, allowed while the remote has
  no `dev`), then fetch and switch. The remote used is `checkout.defaultRemote`,
  else the only remote, else `origin`: in a fork whose `master` exists only on
  `upstream`, run `git config checkout.defaultRemote upstream` first;
- Git's housekeeping (`pack-refs`, `gc`), deleting the branch, renaming it away.

Everything else that would move it is refused: commits (also with
`--no-verify`), merges, cherry-picks, reverts, `am`, rebases, `branch -f`,
`update-ref`, and fast-forwards to local commits.

## Attribution

A credit trailer (`Co-authored-by`, `Assisted-by`, `Signed-off-by`, any
`*-by` or `*-with` key, `AI`, `Agent`, `Model`, `Tool`, …) is refused when its
value names an AI: known addresses (`noreply@anthropic.com`,
`noreply@openai.com`, GitHub Copilot's no-reply address), any `[bot]` name or
address, product and model names ("Claude Code", "Claude Opus", "ChatGPT",
"GPT-6", "GitHub Copilot", …), a bare AI name ("Claude", "Codex", …) without
an email, or a name starting with one at the vendor's address ("Codex Agent
<codex@openai.com>"). Such lines are found anywhere after the subject, not only
in the last paragraph, so no layout hides one that Git would read as a trailer.
Body lines such as "Generated with Claude Code", "Made with Cursor" or the 🤖
badge are refused too. Mentions are not credit: "Refs: Claude Code schema" or
"Written by Claude Shannon" pass, and so does a real person, including one
named Claude with their own address. There is no allowlist to configure: a
person wrongly refused is fixed in `vcs_guard.py` through a reviewed change.

The guard reads raw commit objects (so no byte in a message can hide a line),
and fails closed: if Git cannot answer, the change is refused. It checks only
commits that are on no local branch or remote yet, so history that is already
published, or already on a local branch, does not block anything. Rewriting a
commit that carries AI attribution creates a new one and is refused: drop the
line while rewriting.

## Bypass and limits

- `git -c core.hooksPath=/dev/null …`, or removing the hook files, disables the
  hooks. `--no-verify` skips the early hooks and `pre-push`, but not the guard.
- On Git 2.39, renaming or copying a branch onto a protected branch, writing
  ref files, `info/grafts` or `shallow` directly, and moving remote-tracking
  refs by hand are not seen; see the design note's "Bypass" section.
- A commit reachable only from a tag counts as new.
- Cost: every ref update starts a small shell wrapper; Python runs only for a
  `prepared` transaction that creates or moves a ref (about 50 ms). Deletions,
  including `gc` pruning loose refs, stay in the shell (about 5 ms each).

## Authoritative counterparts

Where the host offers them (public repositories, or paid plans for private
ones): branch protection or rulesets on `main`, `dev` and `master`, and a CI job
that scans pushed commit messages for attribution.
