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
- Work for every agent and for the user, in plain repositories and linked
  worktrees.
- Deterministic: standard-library Python, no model, no network, no change to
  tracked files.

Protected branches are a fixed list: `main`, `dev`, and `master` for older
repositories (owner decision). Below, "protected branch" means one of these.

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
   *Creation from the remote* (added during implementation): when the branch
   does not exist yet, also allow if `<new>` equals
   `refs/remotes/<remote>/<name>`, where `<remote>` is `checkout.defaultRemote`,
   else the only remote, else `origin`. Git writes the tracking configuration
   only after the ref exists, so without this the first `git switch dev` after
   `origin/dev` appears would be refused. It trusts remote-tracking refs as
   rule 4 does (see the remote-tracking limit below).
   *Implementation notes from review:* `<old>` is the zero ID also for an
   update without an expected old value (`git update-ref <ref> <new>`), so
   existence is read, never inferred from `<old>`; and every ref is read by
   its exact full name (`for-each-ref`, filtered), never with `rev-parse`,
   which would also find a tag named `refs/heads/dev`. Commit messages are read
   as raw objects (`rev-list` and `cat-file --batch`), and any Git error
   refuses the change.
5. Otherwise abort the transaction. The message names the branch and suggests
   `git switch -c <feature-branch>`.

**Attribution in new commits.** Collect the `<new>` IDs of all lines whose
`<ref>` is under `refs/heads/` and whose `<new>` is not the zero ID. The new
commits are those reachable from them and from no existing branch or
remote-tracking ref:
`git --no-replace-objects log --format=%H%x00%B%x01 <new>... --not --branches --remotes`.
In the `prepared` state the refs still hold their values from before the
transaction, so commits already on any local branch are not counted again
(not `--all`, which includes `HEAD`). Tags are not excluded: tag updates are not
checked, so a tagged AI commit would otherwise count as published.
`--no-replace-objects` stops `git replace` from showing a clean message in place
of an AI-attributed one; `vcs-push-guard` reads messages the same way. Refuse
the transaction if any new commit carries AI attribution, by the rules of
`vcs-no-ai-attribution` below.

- It is one `git log` pass per transaction, not one process per commit. The
  safety review measured 0.3 s for a 60,000-commit history that was entirely
  new; usual transactions add a handful of commits.
- An earlier range (`<new> --not <old> --remotes`) was wrong: `pack-refs`,
  `checkout -B`, `branch <new> <existing>` and `rebase --abort` report `<old>`
  as zero, so any unpushed AI-attributed commit on a local branch made `git gc`,
  branch copies and even `rebase --abort` fail.
- `--no-verify` skips `commit-msg` but not this check, so a cherry-pick, `am`,
  rebase or `commit --no-verify` that brings AI attribution into a local branch
  is refused. Rewriting commits that already carry AI attribution (a rebase of
  such a branch, `rebase -i --root`) is refused too: the rewritten copies are
  new. That is the strict decision; the fix is to drop the trailer while
  rewriting.
- `git fetch origin main:main` updates `refs/heads/main` and
  `refs/remotes/origin/main` in one transaction. During `prepared` the
  remote-tracking ref has not moved yet, so rule 4 refuses it and upstream
  commits count as new. The refusal message points to `git pull --ff-only`.

A shell prototype of both checks together (Git 2.39.5; a local branch holding
an unpushed AI-attributed commit made before the install) allowed
`git pack-refs --all`, `git gc`, `git branch backup old`, `git switch -c copy
old`, `git rebase --abort`, a human `Co-authored-by` and `pull --ff-only`, and
refused a commit on `main`, `git commit --no-verify` with an AI
`Co-authored-by`, a detached-`HEAD` AI commit followed by `git branch`, the same
through a tag (`git tag t <c>`, then `git branch y t`) or hidden by
`git replace`, and a rebase of the AI-attributed branch.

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
a protected branch ref (`refs/heads/main`, `dev` or `master`) is itself a
symbolic ref (see "Bypass").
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
- Two ways around the attribution check, both through remote-tracking refs,
  which the check treats as already published:
  - `git update-ref refs/remotes/origin/x <AI commit>`, then
    `git branch y <AI commit>`;
  - an AI commit on a detached `HEAD` with `--no-verify`, then
    `git push --no-verify origin HEAD:refs/heads/feat` (skipping
    `vcs-push-guard`); after a fetch the commit is "on a remote".

  The authoritative counterpart is the CI job that scans pushed commit messages
  for attribution.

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
repositories. The first four rows are disjoint and add up to 101; the last
three are subsets.

| Group | Count | Effect of the hooks |
| --- | --- | --- |
| `origin` on the owner's GitHub account | 63 | the intended target |
| no remote at all | 16 | rule 4 never applies: after the first commit, `main` could never move again |
| clones of other people's projects (GitHub or other hosts) | 11 | not the owner's workflow; two use a hook manager |
| other: 8 `tech_blog` linked worktrees, 2 `vmupro-sdk` submodules, 1 cache folder | 11 | worktrees share their main repository's hooks; submodules belong to another project |
| of the 63: unpushed commits on `main` or `master` | 7 | `vcs-push-guard` would refuse pushing them |
| of the 63: own hooks in a tracked folder (`core.hooksPath=.githooks`) | 1 | the installer refuses |
| no remote, but committed in the last two months | 2 | `elipsa-hello` (today), `rag_retrieval_augmented_gen` |

The seven repositories with unpushed commits on a protected branch are all
dormant (last commits from 2025-08 to 2026-03), 1 to 78 commits ahead. Six
repositories have AI-attributed commits somewhere in their history; whether
those are pushed was not scanned, which is why the preflight below counts
unpushed ones per branch.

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

Option 2. Both reviews agreed on it; the workflow review's refinements are
adopted.

**Phase 1, pilot: `portable-agent-kit` and `tech_blog`.** `tech_blog` is the
heaviest daily Git user (8 linked worktrees, committed yesterday), so the pilot
exercises worktrees, not only the simplest repository. No active repository of
the owner's uses `master` (the latest was committed in 2026-09), so `master` is
covered by the tests instead. Both pilot repositories first pass the phase 2
preflight (its dry run), so for example unpushed AI-attributed branches in
`tech_blog` are reworded before the install. Phase 2 starts only when all of
these hold, and
the result is recorded in the implementation PR:

- at least 7 days **and** at least 5 pull requests merged with
  rebase-and-merge, each followed by `pull --ff-only`;
- no false refusal;
- each of these observed at least once: a feature-branch rebase onto an
  updated `main`; `git gc` (or `gc --auto`); a commit from a linked worktree;
  `gh pr merge --delete-branch`; a deliberate commit on `main`, refused; a
  Claude Code commit with its default co-author line, refused with a clear
  message.

**Phase 2, bulk.** A separate, explicit, idempotent command over a folder: it
installs, updates hooks after kit changes, leaves up-to-date installs alone,
and has a bulk `--uninstall` for rollback. It can be re-run after new clones.
It runs first as `--dry-run` for the owner to read, most recently active
repositories first. A repository is installed only when every check passes;
otherwise it is skipped with a reason code:

- `origin` is on the owner's GitHub account (forks with an extra `upstream`
  remote qualify; their upstream history is on a remote, so it is not scanned);
- Git 2.28 or newer;
- every existing protected branch has its same-named remote branch as upstream
  (otherwise rule 4 never applies; fix with `git branch -u origin/<name>`);
- no protected branch has commits its upstream lacks;
- no local branch has unpushed AI-attributed commits (after the install such a
  branch could not be rebased or pushed until its messages are rewritten);
- the hooks directory is inside the Git directory and holds no foreign hook,
  and no hook manager is configured;
- it is the main repository, not a linked worktree or a submodule
  (`--git-dir` equal to `--git-common-dir`, and no superproject).

The dry run prints, per repository: path, action (install, update,
already installed, skip), reason code, Git version, protected branches and how
far each is ahead of its upstream, last commit date, linked worktrees sharing
the hooks, unpushed AI-attributed commits per branch, and the hooks directory
with any foreign hook or hook manager. It ends with totals per action and
reason; at most about 55 installs are expected (63, less the 7 ahead and
`talk`, and less any skipped for a missing upstream or unpushed AI-attributed
commits). A
`--json` form is optional.

**Skipped repositories:**

- the 7 with unpushed commits on a protected branch: fixed one by one when the
  owner next works in them (move the commits to a branch with
  `git switch -c <branch>`, then `git branch -f <protected>
  <protected>@{upstream}` from that branch, for example
  `git branch -f main main@{upstream}`, which rule 4 allows), then re-run the
  command;
- repositories without a remote: the full guard would freeze `main`. The dry
  run lists them with their last commit date and suggests pushing the active
  ones (today `elipsa-hello` and `rag_retrieval_augmented_gen`) to a private
  GitHub repository, which makes them qualify. An attribution-only profile for
  repositories without a remote is a possible later addition;
- clones of other people's projects, submodules and the cache folder.

**New repositories and clones:** `git-workflow`'s new-repository steps gain
"install the hooks after `git init`" (in the implementation PR); the
initial-commit exception lets the first commit through. Re-running the bulk
command covers new clones.

**Refusal messages** each say what to do:

- commit on a protected branch: nothing was committed and the changes are still
  staged; `git switch -c <branch>`, then commit again;
- attribution in a new commit: nothing was committed; commit again without the
  line (not `git commit --amend`, which would rewrite the previous commit);
- attribution in commits that already exist (a refused rebase or branch
  update): the commits and the offending lines, and how to reword them
  (`git rebase -i` with `reword`, dropping the line);
- push to a protected branch: that hosted branch protection is the real gate
  and changes arrive through pull requests;
- `fetch origin main:main`: use `git pull --ff-only`.

**Owner action, not the installer's:** turning off Claude Code's default
co-author line (a setting whose name depends on the Claude Code version, for
example `includeCoAuthoredBy`) keeps refusals rare.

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
  human co-authors, including "Claude Martin", allowed; `core.commentChar` and
  `--cleanup=verbatim`;
- both guard checks together, with an unpushed AI-attributed commit on a local
  branch: `pack-refs`, `gc`, branch copy, `checkout -B` and `rebase --abort`
  allowed; new AI commits refused by every path above; `fetch origin main:main`
  refused with the `pull --ff-only` hint; a tagged and a `git replace`-hidden
  AI commit refused; performance on a large history;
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
4. Which repositories get the hooks: delegated by the owner; decided in
   "Rollout" after the analysis and two independent reviews (safety and daily
   workflow).

Follow-up: `git-workflow` protects only `main` and `dev`; adding `master` there
keeps the skill and the hooks consistent.
