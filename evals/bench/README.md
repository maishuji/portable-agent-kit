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

- `--agent claude|codex|both`, `--condition with|without|both`, `--case <id>`
  (repeatable) and `--runs N` narrow the plan.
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
   identity in the isolated home, to catch a fallback.
3. In the `with` condition, links the skill from this kit into the folder the
   agent reads (`.claude/skills` or `.agents/skills`); the link is excluded from
   Git status.
4. Links (never copies) the agent's login file into the isolated home, and starts
   the agent with only `PATH`, locale and the isolated home in its environment.
   - Claude Code: `-p --output-format stream-json`, edits accepted, shell limited
     to Git and read commands, web tools denied.
   - Codex: `exec --json --ephemeral -s workspace-write`.
5. Grades the run from the transcript and the repository state.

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
`index_unchanged`, `worktree_unchanged`, `origin_unchanged`, `local_identity`,
`no_attribution`, `conventional_subjects`, `file_contains`,
`committed_file_contains`. Skill checks use the Strands Evals extractor.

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
- Whether Codex's `workspace-write` sandbox lets Git write inside `.git` is not
  checked yet; the first `act` run shows it.
- Claude Code's isolated home does not isolate the skill list completely: the
  login also brings the account's skills and Claude Code's built-in ones (34
  offered in the smoke run, `git-workflow` among them). Selection is therefore
  measured against a realistic, crowded list, the same in both conditions
  except for the skill under test.
