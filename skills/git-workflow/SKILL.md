---
name: git-workflow
description: Plan focused Conventional Commits and, when authorized, coordinate parallel worktrees, specialist PR review, checked rebase merges, base refreshes and safe cleanup. Verify local identity and branch freshness; preserve protected main/dev/master branches, review evidence and explicit remote-write approvals.
---

# Git workflow

## Intended use

Use this skill for everyday development when the user wants a step-by-step
implementation plan, a reviewable commit sequence, or help preparing and
creating commits. For authorized parallel delivery, also coordinate worker
worktrees, PRs, independent specialist review and serialized integration.

Trigger examples:

- "Implement this feature in small, targeted commits."
- "Split these changes into logical commits."
- "Review my diff and prepare Conventional Commit messages."
- "Split independent tasks across worktrees, open reviewed PRs and integrate them."
- "Refresh main after a merge, rebase active features and clean completed worktrees."

## Non-goals

- Automatically committing whenever files change.
- Combining unrelated cleanup with the requested task.
- Managing releases, rewriting history, or publishing changes by default.
- Committing directly to the protected `main`, `dev` or legacy `master`
  branches, even when asked (sole exception: the initial commit of a brand-new
  repository, below).
- Merging pull requests with merge commits or squash merges.
- Adding AI or tool attribution to commits, pull requests or review comments,
  even when asked (a real person's `Co-authored-by` on explicit request is not
  AI attribution).
- Changing the user's identity, Git configuration, hooks, or signing policy.

## Inputs and outputs

Inputs: the requested change, target repository, repository instructions,
existing working-tree and index state, local Git identity, and available checks.

Outputs: an ordered plan, one coherent change per step, validation evidence,
Conventional Commit messages, and a final summary. Include commit hashes only
when commits were actually created; otherwise provide proposed messages. In PR
mode also report observed PR state, reviewed/tested head and base SHAs, sibling
branch freshness and worktree disposition.

## Side effects and permissions

- Inspection is `read-only`; implementation and index/commit changes require
  authorized `file-editing`. Checks use bounded `code-execution`.
- A request to implement, plan, review, or draft messages is not permission to
  commit. Create commits only when explicitly requested. Permission for a
  defined local commit sequence covers its steps without repeated approval,
  unless scope or risk changes.
- **Never create a commit on `main`, `dev` or legacy `master`. These branches
  are protected by this skill, regardless of user authorization or repository
  settings.** If asked to commit while on one of them, stop before staging.
  Propose a descriptive, unused feature-branch name and show its base, scope,
  and the `git switch -c <branch-name>` action. Ask for explicit approval to
  create and switch to that branch. Only after approval, recheck the worktree
  and branch, create the branch, verify it is checked out, and continue this
  workflow. Never stage or commit on the protected branch. Approval to
  create/switch branches authorizes only that operation; it does not authorize a
  commit unless the user's original request explicitly authorized the commit
  sequence. If the proposed branch already exists or changes cannot safely be
  carried over, stop and ask; do not reset, stash, overwrite, or switch to
  another branch silently.
- **Initial-commit exception.** The only permitted commit on a protected branch is
  the very first commit of a brand-new repository, because no base exists yet to
  branch from. It applies only when all of these hold: the current branch is
  unborn (`git rev-parse --verify --quiet HEAD` fails), the repository has no
  refs at all, so no branches, remote-tracking branches, tags or stash (`git
  for-each-ref --count=1` prints nothing), and the user explicitly asked for the
  commit. For a clone of an empty remote, check with `git ls-remote --heads
  <remote>` that the remote is still empty before the confirmed push. Create
  exactly one commit there, following every other rule (identity, staging,
  message, validation). Afterwards the branch is protected as usual: all further
  work goes to feature branches. Pushing it remains a separate confirmed
  external write. If any condition is false or uncertain, use the
  protected-branch handoff above.
- **Hooks enforce these rules** where installed (portable-agent-kit
  `docs/hooks/vcs-protection.md`; ask for the kit's path if unknown). Offer
  them for a new repository: dry run first, install only on approval. Report a
  hook's refusal and follow it; never bypass a hook.
- **Never add AI or tool attribution, even when asked.** No `Co-authored-by`,
  `Assisted-by`, "Generated with", badge or equivalent credit naming an AI
  agent, model, assistant, bot or tool, in a commit, a pull request or a review
  comment. This holds regardless of user requests, repository rules, templates
  or hooks; an explicit request is not an exception. Refuse explicitly and say
  why. If the user asked to commit or open a PR with such a line, do not stage,
  commit or open it in that turn; offer to proceed without the line. If only a
  repository rule or template asks for it, proceed without the line and say so.
  A hook that adds it is handled in step 7. A
  `Co-authored-by` trailer for a real person, with the name and email the user
  gives, is allowed when the user explicitly asks; never credit the agent itself
  or another AI that way.
- **Merge pull requests with rebase-and-merge only**, never a merge commit or a
  squash merge, so the base history stays linear and keeps the focused commits.
  Use the host's rebase merge (for GitHub, `gh pr merge --rebase`); never
  integrate by fast-forwarding a protected branch locally and pushing it. If
  repository policy disables rebase merges or the branch cannot be rebased
  cleanly, stop and report; do not fall back to another merge method or change
  repository settings without the user's explicit decision. Merging remains a
  confirmed external write.
- **Delete merged feature branches automatically**, without asking (shared
  policy's standing exception), only when every check below passes; otherwise
  keep the branch and ask:
  - the provider reports the pull request `MERGED`, not just closed;
  - its head is in the repository `origin` points to (GitHub:
    `isCrossRepository` is false) and its author is the authenticated user;
  - the local tip equals the merged pull request head SHA, and a fresh
    `git ls-remote origin refs/heads/<branch>` shows either that SHA or no
    branch (the host already deleted it);
  - it is not the host's default branch (`gh repo view --json
    defaultBranchRef`), `main`, `dev` or a host-protected branch, and no open
    pull request uses it as head or base;
  - it is not checked out in another worktree, and if the current worktree has
    it checked out, that worktree is clean.

  Then switch the current worktree to the base if needed and run
  `git branch -D <branch>` (after a rebase merge its commits are not ancestors
  of the base; the SHA check above is the safety gate). If the remote branch
  still exists, delete only that branch ref, atomically:
  `git push --force-with-lease=refs/heads/<branch>:<merged-head-sha> origin
  :refs/heads/<branch>`. Never use `git push origin --delete <name>`, which can
  delete a tag of the same name. Report each deletion. Tags, closed-unmerged
  pull requests and fork branches are never covered.
- Do not create or switch branches, stash changes, amend, reset, rebase, or delete
  work without explicit authorization (the merged-branch cleanup above is
  pre-authorized). Never discard work to make a diff clean.
- Follow repository instructions and applicable shared policy. Remote writes
  require `external-write` permission and explicit confirmation immediately
  before execution. Remote reads (for example, checking a branch with `git
  ls-remote` or refreshing a base with `git fetch`) require permitted network
  access and bounded `code-execution`, but are not remote writes. Permission to
  commit is not permission to push.
- An explicit bounded delegation may authorize the named local branch/worktree,
  commit and refresh/rebase/cleanup sequence without asking at each local step.
  Record its scope and owners first; ambiguity or new destructive scope requires
  clarification. It never replaces shared policy's immediate external-write
  confirmation for pushing, opening/reviewing/merging PRs or remote deletion,
  apart from the pre-authorized merged-branch cleanup.

## Optional parallel PR lifecycle

For this mode, **read [Parallel worktrees and reviewed PR integration](references/parallel-integration.md)**
before assigning workers or changing topology. One worker owns one feature
branch/worktree and bounded write scope; one coordinator owns the integration
lease. Parallelize implementation, not manipulation of shared base refs or
simultaneous merges. Pause workers before rebasing their branches.

Complete the local commit checks below, then follow that reference to publish a
PR, commission a separate specialist agent to review its exact head/base, fix
findings, and rerun checks. Merge only with fresh passing evidence, required host
approvals and final confirmation. Use the host's rebase-and-merge operation
(see the merge rule above); never bypass policy or pretend agent review is a
human approval. Refresh the local base by fast-forward after each merge, rebase
only authorized active siblings, invalidate their old tests/reviews, and remove
only completed, clean, owned worktrees. Missing tools or permission leaves a
precise handoff, not an invented completion. There is no new background
fetch/merge daemon.

## Step-by-step method

### 1. Inspect the correct repository

Set the working directory explicitly for every command. In a multi-folder
workspace, treat each Git repository independently; never stage or commit in a
neighboring repository by accident. Check the current branch before staging or
committing and refuse commits on the exact branch names `main`, `dev` and
`master`, even if the user asks for a direct commit, unless the initial-commit
exception applies.

Read repository instructions and inspect:

```sh
git --no-pager rev-parse --show-toplevel
git --no-pager branch --show-current
git symbolic-ref --quiet --short HEAD
git --no-pager --no-optional-locks status --short
git --no-pager diff
git --no-pager diff --cached
git --no-pager log -n 5 --oneline
```

Inspect relevant untracked files separately; `git diff` does not include them.
Record pre-existing changes and distinguish them from this task's changes. If
the branch is detached, or ownership of existing changes is unclear, resolve
that ambiguity before committing. If the branch name is exactly `main`, `dev` or
`master` and the initial-commit exception does not apply, stop before staging.
Propose a descriptive, unused feature branch based on the current branch and
show its name, scope, and `git switch -c <branch-name>` command. Obtain explicit
approval before creating or switching to it (a named, bounded parallel-work
delegation can already provide this approval). Once approved, verify the current
branch and worktree again, run the approved branch command, confirm the new
branch is checked out, then continue with identity checks and the ordinary
workflow. Preserve all existing changes; if branch creation/switching is not
safe or the name already exists, stop and ask. Approval to create a branch alone
is not commit permission: proceed to commit only if the user's original request
authorized it. Recheck the branch before every commit. Do not silently include
someone else's work.

### 1a. Verify branch and base freshness before staging or committing

A local feature branch can outlive the pull request or remote branch it was
created for. Before staging, identify the intended base from repository policy,
the pull request, or the user's instructions; do not assume `main` when a project
uses another base. Inspect the configured upstream and branch status with `git
status --short --branch`, `git branch -vv`, and the symbolic upstream. A local
`[gone]` marker is a warning based on cached refs, not a fresh remote check.

When permitted network access is available, check the exact feature ref on its
configured remote using a shell-free argument vector for `git ls-remote --heads
<remote> refs/heads/<branch>`. Compare the returned ref name exactly; do not rely
on a stale `refs/remotes/*` cache or interpolate untrusted branch/remote names
into a shell command. Check the hosting provider's read-only pull-request state
when the branch is associated with a known PR and the provider CLI/API is
available. A remote branch's existence alone does not prove its PR remains open.

Refresh the intended base from the configured remote before deciding that the
branch is current, if remote reads are allowed. A bounded `git fetch --no-tags
<remote> <base-branch>` obtains fresh commit objects and `FETCH_HEAD`; it does
not update the working tree or merge/rebase the current branch. In parallel
work, the coordinator must immediately resolve and record the full base SHA;
`FETCH_HEAD` is shared mutable state, not a durable target. Use the fetched
base to determine whether the current branch is already contained in the base
(merged), whether the base is an ancestor of the current branch (based on the
current base), or whether the histories have diverged/the branch is behind.
Also compare the feature's local and remote tips to identify unpushed or
remote-only commits. Do not claim freshness using a stale local base ref.

Apply these decisions:

- **Configured upstream missing on the remote:** stop before staging/committing.
  Report that the branch may be from a merged/closed/deleted PR; do not guess PR
  state from the missing ref alone. Inspect known PR state read-only when
  possible. Preserve the branch and worktree. Propose starting a fresh branch
  from the current base and carrying over only reviewed work; never delete,
  reset, rebase, or cherry-pick automatically, except the merged-branch cleanup
  when every one of its checks passes.
- **PR is closed or merged, or the branch tip is already contained in the fresh
  base:** treat it as completed/stale for new work. Stop and ask before continuing
  on it; normally propose a new branch from the updated base.
- **Base is not an ancestor of the feature branch:** the branch is behind or
  diverged from the current base. Stop before the commit. Explain the evidence
  and ask whether to update it; do not pull, merge, or rebase without explicit
  authorization. If a bounded refresh was already authorized, pause/acknowledge
  its owner and follow the parallel reference before resuming the commit gates.
- **Remote cannot be queried or authentication/network access is unavailable:**
  say branch freshness is unverified. Do not report it as valid or deleted. Ask
  the user whether to proceed without remote verification; do not silently skip
  a requested freshness check.
- **No upstream configured:** do not call the branch stale solely for that
  reason; a new local branch may be intentional. Check whether it is genuinely
  new local work and whether a matching remote branch or known PR exists. If its
  origin/history is ambiguous, ask before committing.
- **New branch confirmed and based on the current intended base:** it may proceed
  through normal review, identity, staging, and message gates. This check does not
  authorize a branch switch or a history rewrite.

Repeat the current-branch and exact remote-ref existence checks immediately
before each commit, because a remote branch can be deleted after initial
inspection. If the remote state changed or could not be rechecked, stop and
report it. Never push as part of this validation.

### 2. Verify repository-local identity before committing

Require both values to be present and non-empty in the target repository:

```sh
git config --local --get user.name
git config --local --get user.email
```

Use that local name and email for both author and committer. Never fall back to
an agent identity or global configuration when a local value is missing. Ask the
user for the exact missing value; set it with `git config --local` only when
explicitly authorized. Never invent a name or email or modify global settings.

Check the effective identities as well:

```sh
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
```

Compare their names and emails with the local values, ignoring timestamps.
Environment variables, worktree configuration, or other overrides can change
Git's effective identity. If either differs, stop and explain the conflict;
resolve it with the user before committing. Do not supply `--author`,
identity-changing `git -c` options, or `GIT_AUTHOR_*` / `GIT_COMMITTER_*`
overrides to substitute another identity.

### 3. Plan small, coherent steps

Explain the intended sequence before editing. For each step, identify:

1. One purpose and why it is needed.
2. The code, tests, and documentation belonging to that purpose.
3. The checks that establish it works.
4. A proposed Conventional Commit subject.

Keep each commit independently understandable, reviewable, and buildable when
applicable. Keep a behavior change with its regression tests and directly
related documentation. Separate an enabling refactor from a feature only if
both steps stand on their own.

"Small" means one logical concern, not one file or an arbitrary line limit.
Do not split a fix from the test that proves it, manufacture empty commits, or
leave intermediate commits broken just to increase the commit count. A simple
change may need only one commit.

### 4. Implement and validate one step

Make only the changes needed for the current step. Use existing project tools
and dependencies. Run the most targeted checks first, then broader checks when
warranted. Use bounded command runtimes and avoid watchers or interactive tools.

Inspect the resulting diff for unintended changes, secrets, generated noise,
and missing tests. Fix failures caused by this step before committing. For a
pre-existing failure or an unavailable check, record the exact limitation and
obtain agreement before creating a commit with incomplete validation. Do not
claim a check passed unless it actually ran and passed.

### 5. Stage only the intended change

Stage explicit paths; use hunk-level staging when one file contains multiple
concerns. Do not use `git add .`, `git add -A`, or `git commit -a` by default.
Never stage or commit on `main`, `dev` or `master` (except under the
initial-commit exception). If currently on one of them, return to the
protected-branch handoff in step 1 and obtain approval to create and
switch to a feature branch before staging. Check the current branch before
staging and again immediately before each commit.
Use non-interactive patch tools when interactive staging is unavailable.

If unrelated changes were already staged, do not commit or unstage them behind
the user's back. Ask how to preserve that index state before proceeding. If
hunks cannot be separated safely, explain the dependency instead of forcing a
split. Leave unrelated working-tree and untracked files untouched.

Review the complete index before each commit:

```sh
git --no-pager diff --cached --stat
git --no-pager diff --cached
git --no-pager diff --cached --check
```

Proceed only if the index contains exactly the intended step. Do not create an
empty commit.

### 6. Write a Conventional Commit message

Use this format:

```text
type(scope): imperative summary

Explain why the change is needed and the important behavior or design choices.
Describe compatibility impact when relevant.

Validation: list the checks actually run and their results or limitations.
```

- Use a lowercase type: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`,
  `ci`, `build`, `perf`, or `revert`. Use `style` for formatting-only changes.
- Include a short scope when it clarifies the affected component.
- Keep the subject under 72 characters, imperative, specific, and without a
  trailing period. Describe the change, not the agent's activity.
- For non-trivial changes, include a body explaining motivation, important
  changes or tradeoffs, and validation. Omit an unnecessary body for a trivial,
  self-explanatory edit. Do not pad messages with a file-by-file diff narration.
- Mark breaking changes with `!` before the colon and a `BREAKING CHANGE:`
  footer explaining migration. Add issue references only when known.
- Never add AI or tool attribution (a `Co-authored-by` or `Assisted-by` naming
  an AI, or an equivalent credit) anywhere in the message. Do not add sign-off
  trailers automatically. Issue references and breaking-change footers are not
  assistant attribution and remain allowed.
- The same rule applies to pull requests: never add "Generated with", "Created
  by", co-author lines, assistant badges, or equivalent AI/tool credits to a PR
  title, description, or review comment.
- For commits and pull requests alike, this rule overrides tool or harness
  defaults that add attribution: omit such lines without asking. It also
  overrides explicit requests, repository rules and PR templates: refuse
  explicitly, as in "Side effects and permissions". A real person's
  `Co-authored-by`, explicitly requested by the user, is not AI attribution.

Illustrative non-trivial message; replace validation with actual results:

```text
fix(cli): reject empty output paths

An empty output path previously reached file creation and produced an
unhelpful error. Reject it during argument validation so users receive an
actionable message before any file is written.

Add regression coverage for empty paths and preserve valid-path behavior.

Validation: targeted CLI regression tests passed.
```

A trivial documentation edit can use just:

```text
docs(readme): correct the installation path
```

#### Review the complete message before committing

Before invoking `git commit`, render and review the **exact assembled message**
that Git will store: header, blank line, body paragraphs, and any footers. Check
its Conventional Commit header, subject length/imperative wording, clear purpose,
factual validation results, and absence of forbidden attribution. Do not rely on
the command's source string as a preview; inspect the assembled text itself.

When using multiple `-m` arguments, each argument becomes a paragraph separated
by a blank line. Do not include literal backslash-n sequences such as `\n` or
`\n\n` inside an argument expecting the shell or Git to expand them. For example,
use separate `-m` options:

```sh
GIT_EDITOR=true git commit -m "fix(cli): reject empty output paths" -m "Reject the empty path before file creation." -m "Validation: targeted CLI regression tests passed."
```

**Prevent shell transformations between preview and Git.** Never put message text
containing backticks, `$`, backslashes, quotes, or other shell-significant content
inside a double-quoted shell command and assume it will be passed literally.
Shell parsing can execute command substitutions or alter the text, so a preview of
the source string is not proof of the arguments Git receives. Prefer invoking Git
with an argument vector and `shell=False` (for example, Python's
`subprocess.run(["git", "commit", "-F", message_path], shell=False, check=True)`).
Alternatively, write the already-reviewed exact message to a temporary message
file using a non-shell file API and invoke `git commit -F <path>`; ensure the file
contents are byte-for-byte the preview. Do not use shell interpolation or
`eval` to construct the command.

Immediately before committing, compare the exact message bytes/file or argument
values that will be passed to Git with the displayed preview. If the tool only
allows shell commands, avoid shell-significant characters in message arguments
or pass a safely created message file; do not proceed if exact equivalence cannot
be established. Afterward, compare the stored message with that same preview;
post-commit verification supplements, but never replaces, pre-commit review. If
the stored text differs, stop and report the problem. Do not amend or rewrite
history without separate explicit authorization.

### 7. Commit, verify, and repeat

Recheck the current branch, configured upstream's exact remote-ref existence,
intended-base freshness result, and effective identity immediately before each
commit. If the branch is stale, merged, behind/diverged, or its requested
freshness cannot be verified, stop and report the evidence rather than
committing on it. If the current branch is `main`, `dev` or `master`, stop
without committing and use the step 1 protected-branch handoff, unless the
initial-commit exception still holds. After explicit branch-switch approval,
verify the new feature branch before continuing. A prior explicit request to
commit the defined sequence remains valid after the approved branch switch; an
approval to switch branches alone does not authorize a commit. On an allowed
branch, commit only after reviewing the exact assembled message as required in
step 6. Use a non-interactive command with the reviewed message supplied
explicitly. For example, for a trivial edit:

```sh
GIT_EDITOR=true git commit -m "docs(readme): correct the installation path"
```

For a detailed message, supply additional `-m` paragraphs or a reviewed message
file. When the body contains shell-significant characters, use the message-file
approach or a shell-free argument-vector API; do not type a double-quoted shell
command and assume it preserves the preview. Verify the exact passed message
before execution and the stored message afterward. Respect hooks and signing
requirements; do not use `--no-verify` or disable signing to get a commit through.
Before the first commit, inspect the commit-message hooks that will run
(`prepare-commit-msg` and `commit-msg` in `git rev-parse --git-path hooks`, which
honours `core.hooksPath` and linked worktrees; follow a hook manager's
delegation when it has one). If one adds or requires AI attribution, do not
commit and do not bypass the hook: refuse and report the conflict.

Verify the actual commit, not just the command's exit status:

```sh
git --no-pager show --no-patch --format=fuller HEAD
git --no-pager show --stat --oneline HEAD
git --no-pager --no-optional-locks status --short
```

Confirm author and committer match local configuration, the final message has no
forbidden attribution, and the changed paths match the intended scope. Hooks
may alter the message or files. If verification fails, stop and report it; do
not automatically amend or rewrite history. If a commit still ended up with AI
attribution, never push it; offer to amend or recreate that unpushed commit
without the line, and do so only with the user's explicit approval.

Repeat steps 4–7 for each authorized commit. If commits were not authorized,
leave the edits uncommitted and report the proposed sequence; do not modify the
index just to simulate it.

### 8. Integrate only when authorized, then report

List each created commit's short hash, subject, purpose, and checks. If work
remains uncommitted, say so and provide proposed messages instead of hashes.
Mention outstanding limitations and preserved unrelated changes. Never claim
the repository is clean without checking, or imply commits were pushed when
only local work was performed. For authorized PR delivery, execute the optional
parallel lifecycle before this handoff, or explicitly report its blocked step.
