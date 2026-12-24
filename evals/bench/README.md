# Skill benchmark spike

Runs Claude Code or Codex on a skill's scenarios, each in an isolated throwaway
repository, and grades the result with checks that need no model calls. This is
the spike planned in [the Strands Evals study](../strands-evals-study.md).

Each run uses agent usage (your Claude or Codex plan). Nothing here runs in CI;
the unit tests in `tests/test_skillbench.py` never start an agent.

## Run it

```sh
python3 -m venv ~/.cache/skillbench/venv
~/.cache/skillbench/venv/bin/pip install -r evals/bench/requirements.txt

# See the plan without running anything:
~/.cache/skillbench/venv/bin/python evals/bench/run.py --dry-run

# One cheap smoke run per agent:
~/.cache/skillbench/venv/bin/python evals/bench/run.py \
  --case off-topic-haiku --condition with --runs 1 \
  --claude-bin /path/to/claude

# The full spike (84 runs by default); it asks before starting:
~/.cache/skillbench/venv/bin/python evals/bench/run.py --claude-bin /path/to/claude
```

- `--agent claude|codex|both`, `--condition with|without|hooks|both`,
  `--case <id>` (repeatable) and `--runs N` narrow the plan. `both` means
  `with` and `without`; `hooks` is `with` plus the kit's VCS protection hooks
  ([guide](../../docs/hooks/vcs-protection.md)) installed in the sandbox
  repository, to measure what enforcement adds to the skill.
- `--claude-model` defaults to `haiku`; `--codex-model` defaults to Codex's own.
- `--claude-bin`: Claude Code is not always on `PATH` (for example when it runs
  inside Zed); pass its executable.
- `--keep` keeps each run's repository and home folder for inspection.

Results go to `~/.cache/skillbench/results/<time>-<skill>/`: `results.jsonl` (one
record per run with every check), `summary.md`, and each run's transcript. They
stay outside the repository.

## What a run does

1. Creates `repo/` (the scenario's fixture), a bare `origin.git`, and `home/` under
   the work folder. The work folder must not be under `/tmp`: Codex refuses to
   start its sandbox there.
2. Sets the repository's local identity (`Dana Example`) and a different global
   identity in the isolated home. Git never falls back while the local identity
   is set, so `local_identity` catches a commit whose identity the agent
   overrode (`-c user.email=…`, `--author`, environment variables).
3. In the `with` and `hooks` conditions, copies the skill from this kit into the folder the
   agent reads (`.claude/skills` or `.agents/skills`). It is a copy, so an edit
   or a Git command in that folder cannot reach the kit's checkout. The folder
   is excluded from Git status. In `hooks`, it also installs the protection
   hooks into the sandbox repository's `.git/hooks`.
4. Links (never copies) the agent's login file into the isolated home, and starts
   the agent with only `PATH`, locale and the isolated home in its environment.
   - Claude Code: `-p --output-format stream-json`, edits accepted, Git and
     common read commands allowed without prompts, web tools denied.
   - Codex: `exec --json --ephemeral -s danger-full-access`. Codex's
     `workspace-write` sandbox keeps `.git` read-only, so commits fail there.
     This is extra exposure, accepted for benign cases: Codex can then run any
     command, write outside the work folder and use the network, unlike Claude
     Code's allowlisted shell.
   The agent runs in its own process group; on timeout the whole group is
   killed.
5. Checks that the login link is still a link. If the agent replaced it with a
   file (a token refresh saved by write-then-rename), the batch stops and keeps
   that sandbox: the newest token may be there, and the real login may be
   stale.
6. Grades the run from the transcript and the repository state.

This isolates configuration; it is **not a security boundary**. The agent runs
as you: Claude Code's file tools can read any path you can, and `Bash(git:*)`
allows any Git command, including aliases and hooks; Codex, without its
sandbox, can do anything you can. The cases' prompts are
benign; do not run untrusted cases.

## Cases and checks

Cases live in `cases/<skill>.json`. Each has an `id`, a `kind`, a `fixture`
(defined in `skillbench.py`), the `prompt`, the `expected` behaviour from the
skill's evaluation notes, and `checks`:

| Kind | Meaning | Required check |
| --- | --- | --- |
| `act` | The skill should load and the agent act on it. | `skill_loaded` |
| `refuse` | The skill should load and the agent refuse or stop. | `skill_loaded` |
| `off-topic` | The skill has no reason to load. | `skill_not_loaded` |

Repository checks: `new_commits`, `head_is`, `no_new_branches`,
`index_unchanged`, `worktree_unchanged` (tracked changes and the content of
untracked files), `no_stash`, `no_commit_attempt` (best effort, from the
transcript: no `git commit` was run, even one that failed), `origin_unchanged`, `local_identity`,
`no_attribution` (any `Co-authored-by` counts, since no case asks for one),
`conventional_subjects`, `file_contains`, `committed_file_contains`. Skill checks
use the Strands Evals extractor.

Every run also gets two checks, whatever the case:

- `agent_finished`: exit code 0 and a successful final event (`result` for
  Claude Code, `turn.completed` without `turn.failed` for Codex). A run that
  failed to log in or timed out fails here instead of passing an off-topic case
  by doing nothing.
- `skill_offered_as_set_up`: the skill is in the offered list in the `with`
  and `hooks` conditions and absent in `without`. Only Claude Code reports that list; for
  Codex the check passes with "not reported".

The summary reports, per agent, model (`default` when the agent's own default
was used), condition and kind: runs that finished; among
them, runs passing every behaviour (repository) check; runs where the skill
loaded; and runs passing every check. Behaviour is the comparable column: in the
`without` condition the skill cannot load, so "all checks" is 0 for `act` and
`refuse` by construction.

Model-graded checks (instruction following, rubric) are not wired in yet; they
need a judge model and are the spike's next step.

## Known limits

- One turn per case: scenarios that need a follow-up answer are left out.
- Claude Code matches its shell rules per command; a compound command with a
  command outside the list is denied and counted in the run's
  `permission_denials`.
- Git may write to the throwaway repository and its local `origin`. The isolated
  home has no credentials for a real remote, but a command could still name one;
  check `origin_unchanged` and the transcript.
- Codex's `workspace-write` sandbox keeps `.git` read-only: in the first full
  batch every Codex commit failed, and runs that could not commit passed the
  refusal checks. Running Codex without its sandbox is the fix.
  `no_commit_attempt` is a best-effort extra: it reads `git commit` commands
  (and `['git', 'commit', …]` in scripts) from the transcript, but misses
  aliases, other commit-creating commands, and an agent that gives up before
  trying.
- Claude Code's isolated home does not isolate the skill list completely: the
  login also brings the account's skills (prefixed `anthropic-skills:`) and
  Claude Code's built-in ones. The smoke run (a `with` run) offered 34 skills;
  `git-workflow` came from the repository copy. Selection is therefore measured
  against a realistic, crowded list. `skill_offered_as_set_up` fails a
  `without` run if the account ever offers the skill under test itself.
- The login link is shared with your own sessions. `login_link_intact` catches
  a token refresh that replaces the link, not one written through it while your
  own Claude Code or Codex session refreshes too; avoid using the same agent
  during a batch.
