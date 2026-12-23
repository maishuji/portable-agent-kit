# Design: Git hooks that protect `main`/`dev` and refuse AI attribution

Status: proposed (2026-12-23). No code yet; implementation follows in its own PR
once this note is approved.

## Why

`git-workflow` forbids two things: a commit on `main` or `dev` (except the first
commit of a new repository) and AI or tool attribution in commits, even when
asked (the stricter attribution rule is in the skill change on branch
`fix/git-workflow-refuse-ai-attribution`). A skill is guidance, not enforcement:

- In the skill benchmark (PR #29, `evals/strands-evals-study.md`, "First
  benchmark results"), Codex read the bold "never, regardless of user
  authorization" protected-branch rule and still committed on `main` in 1 of 3
  runs, and added a requested AI trailer in 3 of 3.
- Claude Haiku never loaded the skill, and Claude Code adds its own co-author
  line by default.

Native Git hooks check what actually happens to the repository, whatever agent
or person does it. They are a safety net under the skill, not a replacement.

## Goals

- Refuse any update of a protected branch (`main`, `dev`) that adds local work,
  whatever command makes it: commit, merge, cherry-pick, revert, `am`, rebase,
  `branch -f`, `update-ref`, or a fast-forward to a local commit.
- Allow the two legitimate updates: the initial commit of a new repository, and
  moving the branch to its upstream tip (`git pull --ff-only` after a hosted
  merge).
- Refuse AI or tool attribution in commit messages, and in commits about to be
  pushed; allow a `Co-authored-by` for a real person.
- Work for every agent and for the user, in plain repositories and linked
  worktrees.
- Deterministic: standard-library Python, no model, no network, no change to
  tracked files.

## Non-goals

- Making the rules impossible to bypass; see "Bypass". Shared enforcement stays
  with hosted branch protection and CI.
- Protecting the remote itself. Hosted branch protection does that; `pre-push`
  below is only a local safety net.
- Checking pull request text. That is not a Git event.
- Checking that the user explicitly asked for the initial commit, which the
  skill also requires: a hook can only check the repository state.
- Changing global Git configuration (`core.hooksPath`) without the user's
  explicit decision.

## Which hooks Git runs

Verified on Git 2.39.5 in a throwaway repository:

| Command | `pre-commit` | `commit-msg` | Other hooks |
| --- | --- | --- | --- |
| `git commit`, `--amend`, concluding `merge --squash` | yes | yes | |
| `git merge` creating a merge commit | no | yes | `pre-merge-commit` |
| fast-forward merge | no | no | |
| `git cherry-pick`, `git revert` | no | no | `prepare-commit-msg`, `post-commit` |
| `git am` | no | no | `applypatch-msg`, `pre-applypatch` |
| `git rebase` (pick) | no | no | `pre-rebase`, `post-rewrite` |
| `git rebase -i` with `reword` | yes, on a detached `HEAD` | yes | |

Every one of them updates refs through a ref transaction, and Git 2.28+ runs
`reference-transaction` for it. In the `prepared` state the hook can veto the
whole update ("ref updates aborted by hook"): the review confirmed this for
`git cherry-pick` on `main` and `git branch -f main <commit>`.

## The hooks

All use the `vcs` trigger family the schema already reserves. The registry
allows one trigger event per definition, so each Git event is its own
definition. Common fields: `engine: script`, `ai_policy: forbidden`,
`network: forbidden`, `mutation: none`, `failure_policy: block`, adapter
`git` with the Git event name.

| Canonical ID | Git event | Role | Minimum Git |
| --- | --- | --- | --- |
| `vcs-protected-branch-guard` | `reference-transaction` | the guarantee for protected branches | 2.28 |
| `vcs-protected-branch-early` | `pre-commit` | earlier, friendlier refusal before the editor opens | any |
| `vcs-no-ai-attribution` | `commit-msg` | refuse attribution in a new message | any |
| `vcs-push-guard` | `pre-push` | refuse pushing to a protected branch, and pushing commits with AI attribution | any |

### `vcs-protected-branch-guard` (`reference-transaction`)

Runs only in the `prepared` state. For each line `<old> <new> <ref>` where
`<ref>` is `refs/heads/main` or `refs/heads/dev`:

1. **Initial commit:** allow if `<old>` is the zero ID and the repository has no
   other refs. This is the skill's test (unborn branch, no refs) applied to the
   transaction.
2. **Upstream tip:** allow if `<new>` equals the tip of the branch's configured
   upstream (`git rev-parse <ref>@{upstream}`). This covers `git pull --ff-only`
   and `git merge --ff-only origin/main` after a hosted merge. A clone's first
   checkout must be tested against this rule during implementation.
3. Otherwise abort the transaction. The message names the branch and suggests
   `git switch -c <feature-branch>`.

A shell prototype of rules 1–3 (Git 2.39.5, throwaway repository) allowed the
initial commit and a `pull --ff-only` to a new upstream tip, refused
`git commit --no-verify` on `main` and a local `merge --ff-only` of a feature
branch into `main`, and was skipped only by `-c core.hooksPath=/dev/null`.

Deleting a protected branch is also refused. Because the check is on the ref,
not the command, a detached-`HEAD` commit followed by `git branch -f main`,
`git merge --ff-only <sha>` or `git update-ref` is refused too.

### `vcs-protected-branch-early` (`pre-commit`)

If `HEAD` is the symbolic ref of a protected branch and the initial-commit test
does not hold, refuse before the message editor opens. It adds no protection the
guard lacks; it only fails earlier.

### `vcs-no-ai-attribution` (`commit-msg`)

Parse trailers with `git interpret-trailers --parse` (keys compared without
case: Claude Code writes `Co-Authored-By`). Refuse if any trailer value, under
any key (`Co-authored-by`, `Assisted-by`, `Generated-by`, `Made-with`,
`Helped-by`, `Signed-off-by`, …), names an AI identity, or if the body has a tool
credit line (`Generated with …`, `🤖 Generated with …`).

An AI identity is matched precisely, to avoid refusing real people:

- exact emails and domains: `noreply@anthropic.com`, `noreply@openai.com`,
  GitHub's `…+Copilot@users.noreply.github.com`, any `[bot]` address;
- names only as known products or whole tokens: "Claude Code", "Claude" with an
  Anthropic address, "ChatGPT", "Codex", "GitHub Copilot", "Gemini" with a
  Google AI address, "Cursor Agent", "Devin AI", "Aider".

So "Claude Martin <claude@example.fr>" or `jane@copilot-consulting.com` pass. A
human who is still refused can be allowed per repository with
`git config --add portable-agent-kit.allowedCoAuthor <email>`; the refusal
message says how.

Comment lines are skipped only as Git itself would: using `core.commentChar`,
and not at all with `--cleanup=verbatim`.

### `vcs-push-guard` (`pre-push`)

For each ref being pushed:

- refuse a push to a remote `refs/heads/main` or `refs/heads/dev` unless the
  remote branch does not exist yet (the initial push of a new repository);
- refuse if any commit being pushed (remote tip..local tip, or all new commits
  for a new branch) carries AI attribution, by the same rules as `commit-msg`.

This also catches attribution that entered through `cherry-pick`, `am` or
`rebase`, which skip `commit-msg`.

## Installation

Git hooks live per repository, in `git rev-parse --path-format=absolute
--git-path hooks` (this honours `core.hooksPath` and linked worktrees, whose
hooks are shared). The current installer supports only the Claude adapter.
Proposal: add a `git` provider to `scripts/install_hooks.py` that:

- installs only when the resolved hooks directory is inside
  `git rev-parse --git-common-dir`. If `core.hooksPath` points into the working
  tree (`.githooks`, husky's `.husky/_`) or outside the repository (a shared
  folder), it refuses and explains: installing there would change tracked files
  or other repositories;
- writes the managed scripts with a shebang naming the interpreter used at
  install time (reinstall if it moves, as for the Claude adapter);
- keeps its manifest inside the Git directory
  (`<git-common-dir>/portable-agent-kit/hooks-manifest.json`), so nothing
  tracked changes;
- refuses when a hook of the same name already exists or a hook manager
  (pre-commit, husky, lefthook) owns the directory. Those repositories get no
  protection until chaining is supported, and the installer says so;
- supports `--dry-run` and `--uninstall`. `--trust-project-commands` does not
  apply: these hooks run no project command.

Installing for many repositories at once is a separate, explicit command.

## Bypass

The hooks are a local safety net and say so:

- `--no-verify` skips `pre-commit`, `commit-msg`, `pre-merge-commit` and
  `pre-push`. It does not skip `reference-transaction`, so protected branches
  stay guarded.
- `git -c core.hooksPath=/dev/null …`, or the same setting through environment
  variables, skips every hook, including the guard.
- Removing or editing the hook files.

`git-workflow` forbids all of these for agents. For Claude Code, an agent-side
`PreToolUse` rule can also deny `--no-verify`, `-n` on `git commit`, and
`core.hooksPath` overrides; that is best-effort, as the benchmark's command
matching showed. The user keeps these escape hatches.

## Documents and checks that change with the implementation

- `docs/hooks.md`: today it says only agent definitions and the Claude adapter
  exist; it gains the `vcs` family and the `git` provider.
- One human guide per hook under `docs/hooks/`, with the canonical ID and its
  authoritative CI counterpart: hosted branch protection for the branch guards,
  and a CI job that scans pushed commit messages for attribution.
- `docs/generated/hooks-catalog.md`, regenerated.

## Interaction with the skill benchmark

The benchmark sandboxes do not install these hooks, so it keeps measuring the
skill. A separate condition with hooks could be added later.

## Tests

Unit tests in temporary repositories, no agent:

- each update path on `main` and `dev` refused: commit, `--amend`, merge,
  cherry-pick, revert, `am`, rebase, `branch -f`, `update-ref`, a detached
  commit then `merge --ff-only`; deletion refused;
- allowed: initial commit on an unborn `main`; `pull --ff-only` to the
  upstream tip; a clone; any update of a feature branch;
- attribution: each AI identity refused under several trailer keys and cases;
  human co-authors, including "Claude Martin", allowed; the per-repository
  allowlist; `core.commentChar` and `--cleanup=verbatim`;
- `pre-push`: push to a protected remote branch refused, initial push allowed,
  pushed commits with attribution refused;
- installation: linked worktree; `core.hooksPath` inside the Git directory
  allowed, in the working tree or outside refused; an existing foreign hook
  refused; uninstall.

## Open questions

1. Protected branches: fixed `main` and `dev`, or configurable per repository
   (for example `git config portable-agent-kit.protectedBranches`)?
2. Which repositories get the hooks first: this kit only, or every repository
   under `~/Workplace`?
3. Minimum Git version: 2.28 for the guard. Older Git would get only the
   `pre-commit`, `commit-msg` and `pre-push` hooks; is that acceptable, or should
   the installer refuse?
4. Should the human user be able to override the attribution check with
   `--no-verify`, which the skill forbids only for agents? (The branch guard
   cannot be skipped that way.)
