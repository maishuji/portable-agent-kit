# Design: Git hooks that protect `main`/`dev` and refuse AI attribution

Status: proposed (2026-12-23). No code yet; implementation follows in its own PR
once this note is approved. The owner's decisions are under "Decisions".

## Why

`git-workflow` forbids two things: a commit on `main` or `dev` (except the first
commit of a new repository) and AI or tool attribution in commits, even when
asked (the stricter attribution rule is in the skill change on branch
`fix/git-workflow-refuse-ai-attribution`). A skill is guidance, not enforcement:

- In the skill benchmark (PR #29, `evals/strands-evals-study.md`, "First
  benchmark results"), Codex read the skill and still, in 4 of 6 refusal runs,
  committed on `main` despite the bold "never, regardless of user
  authorization" rule, or added a requested AI trailer.
- Claude Haiku never loaded the skill, and Claude Code adds its own co-author
  line by default.

Native Git hooks check what actually happens to the repository, whatever agent
or person does it. They are a safety net under the skill, not a replacement.

## Goals

- Refuse any update of a protected branch that adds local work,
  whatever command makes it: commit, merge, cherry-pick, revert, `am`, rebase,
  `branch -f`, `update-ref`, or a fast-forward to a local commit.
- Allow the two legitimate updates: the initial commit of a new repository, and
  moving the branch to its upstream tip (`git pull --ff-only` after a hosted
  merge).
- Refuse AI or tool attribution in any new local commit, whatever command made
  it and even with `--no-verify`; allow a `Co-authored-by` for a real person.

Protected branches are a fixed list: `main`, `dev`, and `master` for older
repositories (owner decision). Below, "protected branch" means one of these.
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

Runs only in the `prepared` state. It applies two checks to the lines
`<old> <new> <ref>` it receives.

**Protected branches.** For each line whose `<ref>` is `refs/heads/main`,
`refs/heads/dev` or `refs/heads/master`, in this order:

1. **Deletion:** allow (`<new>` is the zero ID). A deletion adds no work, and
   `git pack-refs` (run by `git gc`, including `gc --auto` during normal
   commands) removes the loose ref through exactly such a line.
2. **No change:** allow if `<new>` equals the ref's current value
   (`git rev-parse --verify <ref>`). `pack-refs` writes the packed copy as a
   create of the same value.
3. **Initial commit:** allow if `<old>` is the zero ID and the repository has no
   refs at all. This is the skill's test (unborn branch, no refs) applied to the
   transaction.
4. **Upstream tip:** allow if the branch's upstream is the same-named branch of
   a remote (`branch.<name>.remote` is set and is not `.`,
   `branch.<name>.merge` is `refs/heads/<name>`, and `<name>@{upstream}`
   resolves under `refs/remotes/`) and `<new>` equals its tip. This covers
   `git pull --ff-only` and `git merge --ff-only origin/main` after a hosted
   merge. An upstream set to a local branch, or to another remote branch such
   as `origin/feat`, does not count.
5. Otherwise abort the transaction. The message names the branch and suggests
   `git switch -c <feature-branch>`.

**Attribution in new commits.** For each line whose `<ref>` is under
`refs/heads/` and whose `<new>` is not the zero ID, list the commits that become
reachable and are on no remote (`git rev-list <new> --not <old> --remotes`,
without `<old>` when it is zero). Refuse the transaction if any of them carries
AI attribution, by the rules of `vcs-no-ai-attribution` below. Commits already
on a remote (for example upstream history in a clone of someone else's project)
are not checked, so a rebase onto such history still works. `--no-verify` skips
`commit-msg` but not this check, so a cherry-pick, `am`, rebase or
`commit --no-verify` that brings AI attribution into a local branch is refused.

A shell prototype of this check (Git 2.39.5, a clone of a repository whose
history has AI-attributed commits) refused `git commit --no-verify` with an AI
`Co-authored-by` and a cherry-pick of an AI-attributed upstream commit (the
copy is a new local commit), and allowed a human `Co-authored-by`, a rebase onto
the upstream history and `pull --ff-only`.

Because the protected-branch check is on the ref, not the command, a detached-`HEAD` commit
followed by `git branch -f main`, `git merge --ff-only <sha>` or
`git update-ref` is refused too.

A shell prototype of these rules (Git 2.39.5, throwaway repository):

- allowed: the initial commit and push, `pull --ff-only` to a new upstream tip,
  `git pack-refs --all` and `git gc` (before and after refs were packed);
- refused: `git commit --no-verify` on `main`; a local `merge --ff-only` of a
  feature branch into `main`, also after `git branch -u feat main`,
  `git branch -u origin/feat main`, or an upstream on a remote that is the
  repository itself (`git remote add self .`); `git branch -f dev <commit>`;
- skipped only by `-c core.hooksPath=/dev/null`.

Ref-transaction lines differ between Git versions (for example how `pack-refs`
reports), so the tests below run these cases, and the guide names the tested
versions.

**Known gap on Git 2.39: renaming or copying onto a protected branch.** A
logging prototype showed that `git branch -m`, `-M` and `-c` write the target
branch without reporting it to `reference-transaction`: the hook sees only the
source branch. So `git branch -m feat main` (after `main` was deleted or renamed
away) or `git branch -c feat dev` can put feature work on a protected branch
locally. The hook cannot refuse what it is not told: `git branch -M feat main`
over an existing `main` does report a line for `main`, but one that cannot be
told apart from a deletion. What remains: further commits on that branch are
refused (`pre-commit` and the guard), and `vcs-push-guard` refuses pushing it,
except as the very first push of a repository whose remote has no such branch
yet. Newer Git versions may report these
updates; the tests record the behaviour per version.

Not supported: installing through `init.templateDir` or `--template`. The guard
would then see a clone's first checkout, which rule 3 refuses because
remote-tracking refs already exist. The installer adds hooks to existing
repositories only.

### `vcs-protected-branch-early` (`pre-commit`)

If `HEAD` is the symbolic ref of a protected branch and the initial-commit test
does not hold, refuse before the message editor opens. Also refuse while
`refs/heads/main` or `refs/heads/dev` is itself a symbolic ref (see "Bypass").
Otherwise it adds no protection the guard lacks; it only fails earlier.

### `vcs-no-ai-attribution` (`commit-msg`)

Parse trailers with `git interpret-trailers --parse` (keys compared without
case: Claude Code writes `Co-Authored-By`). Refuse if any trailer value, under
any key (`Co-authored-by`, `Assisted-by`, `Generated-by`, `Made-with`,
`Helped-by`, `Signed-off-by`, …), names an AI identity, or if the body has a tool
credit line: "Generated with" or "Created with" followed by a known tool name
(the same list as below), or the 🤖 badge line. Ordinary prose such as
"Generated with care" passes.

An AI identity is matched precisely, to avoid refusing real people:

- exact emails and domains: `noreply@anthropic.com`, `noreply@openai.com`,
  GitHub's `…+Copilot@users.noreply.github.com`, any `[bot]` address;
- names only as known products or whole tokens: "Claude Code", "Claude" with an
  Anthropic address, "ChatGPT", "Codex", "GitHub Copilot", "Gemini" with a
  Google AI address, "Cursor Agent", "Devin AI", "Aider".

So "Claude Martin <claude@example.fr>" or `jane@copilot-consulting.com` pass.
There is no per-repository allowlist: anything an agent could write to Git
configuration would also be a way around the rule. A real person who is wrongly
refused is fixed in the kit's identity list, through a reviewed change.

Comment lines are skipped only as Git itself would: using `core.commentChar`,
and not at all with `--cleanup=verbatim`.

### `vcs-push-guard` (`pre-push`)

For each ref being pushed:

- refuse a push to a protected remote branch unless the remote branch does not
  exist yet (the initial push of a new repository);
- refuse if any commit being pushed (remote tip..local tip, or all new commits
  for a new branch) carries AI attribution, by the same rules as `commit-msg`.

This repeats the guard's attribution check for what leaves the machine, and
covers commits that reached a branch while the hooks were missing or disabled.

## Installation

Git hooks live per repository, in `git rev-parse --git-path hooks` (this honours
`core.hooksPath` and linked worktrees, whose hooks are shared). The output can
be relative to the current directory; the installer makes it absolute itself,
since `--path-format=absolute` needs Git 2.31. The current installer supports
only the Claude adapter. Proposal: add a `git` provider to
`scripts/install_hooks.py` that:

- refuses to install on Git older than 2.28, which has no
  `reference-transaction` (owner decision: no partial protection);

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
  and the attribution check stay guarded.
- `git -c core.hooksPath=/dev/null …`, or the same setting through environment
  variables, skips every hook, including the guard.
- Moving a remote-tracking ref by hand
  (`git update-ref refs/remotes/origin/main <local commit>`) and then
  fast-forwarding `main` to it passes rule 4: a hook cannot tell this from a
  fetch. The same holds for fetching another branch into that ref
  (`git fetch origin +feat:refs/remotes/origin/main`, or a fetch refspec that
  maps it there), and for a remote that is another local repository the agent
  controls. `vcs-push-guard` still refuses the later push to `main`.
- Renaming or copying a branch onto a protected branch (see the known gap above).
- `git symbolic-ref refs/heads/main refs/heads/feat`, or writing the ref files
  (`.git/refs/heads/main`, `packed-refs`) directly: Git 2.39 runs no hook for
  either. `vcs-protected-branch-early` refuses commits while a protected branch
  is a symbolic ref, but `--no-verify`, cherry-pick, `am` and rebase skip that
  early check; `vcs-push-guard` still refuses the push.
- Removing or editing the hook files.

`git-workflow` forbids all of these for agents. For Claude Code, an agent-side
`PreToolUse` rule can also deny `--no-verify`, `-n` on `git commit`, and
`core.hooksPath` overrides; that is best-effort, as the benchmark's command
matching showed. There is no supported override, for the user either (owner
decision): only disabling or removing the hooks gets around them.

## Documents and checks that change with the implementation

- `docs/hooks.md`: today it says only agent definitions and the Claude adapter
  exist; it gains the `vcs` family and the `git` provider.
- One human guide per hook under `docs/hooks/`, with the canonical ID and its
  authoritative CI counterpart: hosted branch protection for the branch guards,
  and a CI job that scans pushed commit messages for attribution.
- `docs/generated/hooks-catalog.md`, regenerated.

## Rollout

### What the repositories look like

A read-only scan of `~/Workplace` (2026-12-23, Git 2.39.5) found 101 Git
repositories:

| Group | Count | Effect of the hooks |
| --- | --- | --- |
| `origin` on the owner's GitHub account | 63 | the intended target |
| no remote at all | 16 | rule 4 never applies: after the first commit, `main` could never move again |
| clones of other people's projects (GitHub or other hosts) | 11 | not the owner's workflow; two use a hook manager |
| own repositories with local, unpushed commits on `main` or `master` | 7 | `vcs-push-guard` would refuse pushing them |
| own hooks in a tracked folder (`core.hooksPath=.githooks`) | 1 | the installer refuses |
| linked worktrees (share the main repository's hooks) | 11 | covered with their main repository |

The seven repositories with unpushed commits on a protected branch range from
1 to 78 commits ahead; they need the owner's decision first (push them, or move
them to a branch and a pull request). Six repositories already have
AI-attributed commits in their history; the guard checks only commits that are
on no remote, so history already pushed does not block anything.

### Options

1. **This kit only.** Smallest risk, but most of the owner's work stays
   unprotected.
2. **A pilot, then the owner's own GitHub repositories that pass a
   preflight.** The pilot finds implementation and Git-version problems where
   uninstalling is easy; the preflight keeps the hooks away from repositories
   they would break.
3. **Every repository now.** Freezes `main` in the 16 repositories without a
   remote, blocks pushes in the 7 with local commits on `main`, imposes the
   owner's rules on other people's projects, and fails on hook managers.

### Decision

Option 2, in two phases:

- **Phase 1, pilot:** install in `portable-agent-kit` with the implementation
  PR, and use it there for normal work for at least a week (or a few merged
  pull requests) before phase 2.
- **Phase 2, bulk:** a separate, explicit command that, for each repository
  under a given folder, installs only when every preflight check passes, and
  otherwise skips it with the reason:
  - `origin` is on the owner's GitHub account;
  - Git 2.28 or newer;
  - no protected branch has commits that its upstream lacks;
  - the hooks directory is inside the Git directory and holds no foreign hook,
    and no hook manager is configured;
  - it is not a linked worktree (its main repository is handled instead).

  It prints installed and skipped repositories, supports `--dry-run`, and is
  run first as a dry run for the owner to read.
- **Not installed:** repositories without a remote, until a design for
  integrating work locally exists (the skill has no such path either); clones
  of other people's projects.
- **New repositories:** the installer runs after `git init`; the initial-commit
  exception lets the first commit through.

## Interaction with the skill benchmark

The benchmark sandboxes do not install these hooks, so it keeps measuring the
skill. A separate condition with hooks could be added later.

## Tests

Unit tests in temporary repositories, no agent:

- each update path on `main`, `dev` and `master` refused: commit, `--amend`, merge,
  cherry-pick, revert, `am`, rebase, `branch -f`, `update-ref`, a detached
  commit then `merge --ff-only`, a fast-forward to an upstream set to a local
  branch;
- allowed: initial commit on an unborn `main`; `pull --ff-only` to the
  upstream tip; `pack-refs`, `gc` and `gc --auto` with loose and packed refs;
  deleting or renaming a protected branch away; any update of a feature
  branch;
- recorded per Git version (known gap on 2.39): `branch -m`, `-M` and `-c`
  onto a protected branch; `symbolic-ref` on a protected ref;
- attribution: each AI identity refused under several trailer keys and cases;
  human co-authors, including "Claude Martin", allowed; the per-repository
  allowlist; `core.commentChar` and `--cleanup=verbatim`;
- `pre-push`: push to a protected remote branch refused, initial push allowed,
  pushed commits with attribution refused;
- installation: linked worktree; `core.hooksPath` inside the Git directory
  allowed, in the working tree or outside refused; an existing foreign hook
  refused; uninstall.

## Decisions (owner, 2026-12-23)

1. Protected branches: the fixed list `main`, `dev` and `master` (for older
   repositories). Not configurable.
2. Git older than 2.28: the installer refuses; no partial protection.
3. No override of the attribution check, for the user either: no allowlist in
   Git configuration, and `--no-verify` does not skip it.
4. Which repositories get the hooks: see "Rollout". The owner delegated this
   decision, to be taken after the analysis and two independent reviews.

Follow-up: `git-workflow` protects only `main` and `dev`; adding `master` there
keeps the skill and the hooks consistent.
