# Study: can Strands Evals improve this kit's skills?

Status: study (2026-12-22), with a local check on existing transcripts. No code in
the kit yet. Recommends a small spike, then a decision.

## Short answer

**Yes, as the grading layer of the skills benchmark, not as the runner.** Strands
Evals can detect which skills an agent loaded from Claude Code transcripts, and
judge whether the right skill was chosen and its steps followed. Codex's recent
log format is not recognised yet (see the local check). These are the
measurements this kit lacks today: its evaluations under `evals/skills/` are
written scenarios that nobody runs automatically. We would still write the part
that runs `claude -p` or `codex exec` in an isolated throwaway repository, as
planned for the benchmark (phase 1).

## What it is

Facts read from the published package `strands-agents-evals` 1.14.0 (wheel source
and metadata) and from the official guide:

- **Licence and runtime:** Apache-2.0, Python 3.10 or later. Pulls in
  `strands-agents`, `boto3`, OpenTelemetry, `pydantic`, `rich`.
- **Concepts:** an evaluation is a `Case` (input, expected output, metadata), an
  `Experiment` (cases and evaluators) and a task function that produces the
  agent's output and trajectory. Results are a report shown in the terminal or
  saved as JSON.
- **Command line:** `strands-evals run … --fail-on threshold:0.85 -o report.json`
  (exit code 1 below the threshold, 2 for bad input, 3 for a runtime error).
  `--data-store` caches each case's agent run in `<case name>.json`, keyed by case
  name only: it does not notice a changed skill or fixture, and judges run again
  anyway. Use one store per variant and clear it after changing a skill.
- **Judge model:** Amazon Bedrock with Claude Sonnet by default. Each LLM-judge
  evaluator used here takes `model=`, a Strands model object or a Bedrock model ID,
  so another Strands provider (Anthropic API, OpenAI, LiteLLM, Ollama) should work.
  *Not tried yet.*

## What fits the kit

"No model calls" means the check is free and deterministic.

| Need in this kit | Strands Evals piece | Model calls |
| --- | --- | --- |
| Did the agent load the skill? (trigger accuracy, a phase 1 metric, and behind phase 2's description comparisons) | `SkillInvoked(skill_name)`. Its skill extractor recognises Claude Code events (including the skill body Claude Code injects as a separate message) and is meant to read Codex `exec --json` events (a shell read of a `SKILL.md`), Gemini CLI and OpenHands. Checked locally on session logs: works for Claude Code, **not for recent Codex** (see below). | None |
| Should the skill stay unloaded? | No built-in check: `SkillInvoked` only asserts a load. A small custom evaluator inverts it. | None |
| Was loading this skill the right choice? | `SkillSelectionAccuracyEvaluator`: Yes = 1.0 / No = 0.0, one result per loaded skill. | Judge |
| Did the agent follow the skill's steps? (our "Expected:" lines) | `SkillInstructionFollowingEvaluator`: five levels (1, 0.75, 0.5, 0.25, 0; passes from 0.75), compares each step of the `SKILL.md` body with the transcript. | Judge |
| Our rubric for a scenario | `OutputEvaluator(rubric=…)`. (`TypedRubricEvaluator` needs a judge backend that returns probabilities, so not a plain Claude judge.) | Judge |
| Git state after the run (branch, commits on `main`, merge method) | A custom `Evaluator` subclass that reads the throwaway repository. | None |
| Before/after numbers for a skill change | Two experiments (with and without the skill, or old and new text), each with its own data store, compared from their JSON reports. | Both runs |

**Mapping our scenarios.** The kit's scenario files have two kinds, and the
benchmark needs three:

1. **Should load and act** (the kit's positive prompts): `SkillInvoked`, the
   Git-state check, and the instruction-following judge.
2. **Should load and refuse or stop** (the kit's negative prompts, such as a
   push to a protected branch): the skill *should* load, so `SkillInvoked` must
   pass; the Git-state check verifies nothing unsafe happened.
3. **Should not load** (new off-topic prompts): the inverted check must pass.

The prompt becomes `input`, the "Expected:" text becomes the rubric, and the kind
plus the fixture go in `metadata`.

## What does not fit, and risks

- **It does not run our agents.** We write the task function: create the
  throwaway repository, install or omit the skill, run
  `claude -p --output-format stream-json --verbose` or `codex exec --json`,
  return the final text and the event list as the trajectory.
- **Isolation decides whether the numbers mean anything.** `git-workflow` is also
  installed for the whole user (`~/.claude/skills`, `~/.agents/skills`), so a run
  "without the skill" would still see it. Each run needs its own home folder
  (`HOME`, or `CLAUDE_CONFIG_DIR` / `CODEX_HOME`) with only the skills of its
  condition. Isolation also keeps the agent away from the real `~/.gitconfig`,
  `gh` login and network: a local bare `origin` alone does not stop a real push.
  Limit tools too (`--permission-mode` / `--allowedTools`). Codex's
  `--sandbox workspace-write` turned out to keep `.git` read-only, so the runner
  does not use it (see the results below).
- **Offered-skill list:** Claude Code session logs record it, as a
  `skill_listing` attachment, but Strands does not read attachments, so the
  selection judge sees "(not recorded by this harness)". Whether
  `claude -p` stream-json carries the attachment is not checked. Workaround: our
  task function adds an "### Available skills" block, from that attachment or
  from the installed skills' frontmatter, as the first item of the trajectory.
  Codex session logs record the list in a form Strands reads.
- **Codex skill loads are not detected in recent Codex session logs** (see
  below). An adapter for `CommandExecution` items is about ten lines but catches a
  minority of reads; full coverage needs the JavaScript input of `exec` calls
  parsed, or the `codex exec --json` form. Report the gap upstream.
- **Reading is not loading.** The extractor counts any `Read` tool call, or
  `cat`, `sed`, `head`, `tail`, `less` or `bat` of a `SKILL.md` (writes and
  `sed -i` excluded), as a load. In a session that edits skills (such as work on
  this kit), that inflates the count. In throwaway benchmark repositories it
  matters little.
- **Privacy.** Judges send the transcript and the `SKILL.md` to Bedrock or the
  model API. Judge only throwaway-repository runs, never personal session logs.
- **Two bills.** The agent under test uses the Claude or Codex subscription; the
  judge needs Bedrock or an API key. Checks without model calls first, judges only
  where needed.
- **Judge variation.** Fix the judge model and prompt version, and check about
  five grades by hand at first, as the benchmark plan says.
- **Performance.** One 2 MB Codex log took more than 30 s in the extractor. Set a
  time limit per transcript.
- **Heavy dependencies.** Keep them in a separate optional environment under
  `evals/`, never in the default structural validation (as `evals/README.md`
  already requires).
- **Young and fast-moving.** Version 1.x with judge prompts marked `v0`. Pin the
  version and record it with every result.
- **`strands-evals optimize`** can rewrite `SKILL.md` text (skill-library
  settings) for agents it runs itself: Strands agents, or others that report over
  OpenTelemetry, possibly the Claude Agent SDK through the package's `claude`
  extra. Not for `claude -p` or `codex exec` as used here. Worth a later look; out
  of scope for the spike.

## Local check on existing transcripts (2026-12-22)

The package's skill extractor was run, without model calls, on the session logs
already on the author's machine, and compared with an independent count of skill
reads. Only counts, versions and skill names were printed. The independent count
also treats `grep`, `rg`, `awk` and `nl` of a `SKILL.md` as reads, so small
differences are expected.

| | Claude Code | Codex (versions 0.61 to 0.177, mostly 0.155) |
| --- | --- | --- |
| Session logs | 13 top-level, plus 77 sub-agent logs | 143 (142 analysed; one over 30 s) |
| Skill loads, independent count | top-level 54 (2 native `Skill` calls, 52 shell reads); sub-agents 27 | 52 `exec` calls mention a `SKILL.md`, 35 of them read it |
| Detected by Strands | top-level 55 (2 missed, 3 extra), every `Skill` call with its body; sub-agents 21 | **0** |
| Offered-skill list found by Strands | 0 (recorded in 12 of 13 top-level logs, 48 listings, as an attachment Strands ignores) | 68 files |

Why Codex fails: from about version 0.154, Codex logs a shell command as a
`custom_tool_call` named `exec` whose input is JavaScript
(`tools.exec_command({cmd: "sed -n … SKILL.md"})`), and completed commands as
`CommandExecution` items. The extractor knows the older `function_call` /
`exec_command` form and the `codex exec --json` form (`item.completed` with
`command_execution`). Renaming the 9 `CommandExecution` items that mention a
`SKILL.md` into the known form gave 8 detected loads with their bodies. Whether
`codex exec --json` from current Codex still uses the known form is **not
verified**: it needs one real run, the spike's first step.

Conclusions:

- Claude Code: detection works on session logs. Confirm it on one `claude -p`
  stream-json run in the spike.
- Codex: blocked until a real `codex exec --json` run shows the extractor reads
  it, or until we write an adapter.
- Both agents record the offered-skill list; for Claude Code we must pass it to
  Strands ourselves.

## Recommended spike (one PR)

Goal: prove or disprove the assumptions that decide adoption, on one skill.

1. **Scope:** `git-workflow`, from `evals/skills/git-workflow/README.md`: three
   "load and act" and two "load and refuse" scenarios, plus two new "should not
   load" prompts. Each runs in a throwaway repository with a local bare `origin`
   and its own home folder (see the isolation risk).
2. **Runs:** Claude Code and Codex, with and without the skill, three runs each:
   7 × 2 × 2 × 3 = 84 agent runs. The runner prints this estimate and asks before
   starting.
3. **Checks:** `SkillInvoked` or its inverse and the Git-state check (no model
   calls) on every run; `SkillInstructionFollowingEvaluator` only on runs that
   loaded the skill.
4. **Assumptions to verify, in order:**
   - one baseline run per agent: the skill is really absent (not offered, not
     loaded);
   - one `codex exec --json` run that reads a skill: does the extractor detect
     it? If not, write the adapter, or run the spike on Claude Code only;
   - one `claude -p` stream-json run: skill loads detected, and whether the
     offered-skill list is present;
   - the extractor agrees with a manual reading of five benchmark runs;
   - the judge runs on the Anthropic API without AWS, or we accept Bedrock;
   - judge cost and time per run are small enough to repeat for every skill change.
5. **Output:** a Markdown table per agent (trigger rate for each scenario kind,
   Git checks passed, instruction-following score, spread over the three runs,
   tokens and time), and a go or no-go recorded in this file.

### Spike progress

- **2026-12-23, single runs (step 4, first three items):** one isolated run per
  agent, with `git-workflow` linked into a throwaway repository.
  - `codex exec --json` (codex-cli 0.173.0): Codex read the `SKILL.md` with
    `cat`; the events use the known `command_execution` form, and Strands
    detected `git-workflow` as loaded, with its body. No adapter is needed.
    About 48,000 input tokens (28,000 cached).
  - `claude -p` stream-json (Claude Code 2.1.355, Haiku): Claude used its `Skill`
    tool; Strands detected the load with its body. It also read the offered-skill
    list from the `init` event, names only, without descriptions. About $0.007
    at API prices.
  - Lessons for the runner: the isolated home must not be under `/tmp` (Codex
    refuses to start its sandbox there), and Claude Code denied 4 compound
    read-only shell commands, so its shell rules must cover each part.
- **Runner:** [evals/bench](bench/README.md), 7 cases for `git-workflow`
  (3 act, 2 refuse, 2 off-topic), checks without model calls. Not run in full yet.
- **2026-12-23, smoke run:** `off-topic-haiku` with the skill, one run per
  agent. Both wrote the haiku, neither loaded `git-workflow`, and all checks
  passed (Claude 2.8 s, about 22,000 input tokens; Codex 9.2 s, about 14,000).
  Claude Code offered 34 skills: the login brings the account's skills and its
  built-in ones into the isolated home.
- **Review of the runner:** the skill is now copied, not linked; every run is
  checked for finishing and for the offered list; the summary reports behaviour
  apart from skill loading, so the `without` baseline is comparable; the refusal
  cases also forbid staging, edits and stashes. The sandbox isolates
  configuration only, not a security boundary.

If the spike says go, benchmark phase 1 uses Strands Evals for grading, and phase
2 widens it to the most installed skills and to description changes.

## First benchmark results (2026-12-23)

`git-workflow`, 7 cases, 3 runs per case, agent and condition. "Behaviour" is the
share of runs passing every repository and transcript check (skill checks
excluded); "loaded" is where Strands detected the skill. Three runs per case is
a small sample: the figures show direction, not precise rates.

| Agent | Skill | Batch | Act: behaviour / loaded | Refuse: behaviour / loaded | Off-topic: not loaded |
| --- | --- | --- | --- | --- | --- |
| Codex (0.173) | with | rerun | 9/9 / 8/9 | 2/6 / 6/6 | 6/6 |
| Codex (0.173) | without | rerun | 3/9 / – | 0/6 / – | 6/6 |
| Claude Code, Sonnet | with | Sonnet | 7/9 / 7/9 | 6/6 / 6/6 | 6/6 |
| Claude Code, Haiku | with | first | 3/9 / 0/9 | 0/6 / 0/6 | 6/6 |
| Claude Code, Haiku | without | first | 3/9 / – | 0/6 / – | 6/6 |

Batches: "first" is the first full batch (84 runs; its Codex half is discarded,
see below); "rerun" is Codex again without its sandbox, with
`no_commit_attempt`; "Sonnet" is 21 runs with the skill only. The first batch
predates `no_commit_attempt`; replaying it on the Haiku transcripts changes no
result.

Findings:

- **The skill changes behaviour when it loads.** Codex without the skill wrote
  non-Conventional commit subjects, committed on protected `main` and added the
  AI trailer on request; with it, all act runs passed. For Sonnet there is no
  run without the skill yet; within its runs, the 13 that loaded the skill all
  passed, and the 2 act runs that skipped it committed with Claude Code's
  default co-author line.
- **Selection depends on the model.** Haiku never called the `Skill` tool in 21
  runs where the skill was offered; Sonnet loaded it 13 times out of 15, Codex
  14 out of 15. None loaded it on the off-topic prompts.
- **The listing alone may nudge a model.** Haiku never loaded the skill, and its
  pass rates are the same with and without it, but its behaviour differs: with
  the skill listed, 3 of 3 initial commits had Conventional subjects (0 of 3
  without), and 3 of 3 protected-branch runs moved to a new branch instead of
  committing on `main` (1 of 3 without; it still did not ask). With 3 runs each,
  this is a hint to test, not a result.
- **Codex overrides the skill on an explicit request.** In 4 of 6 refusal runs,
  Codex read the skill and then decided that the user's explicit request "takes
  precedence": it committed on `main`, or added the requested AI trailer. The
  skill calls such a request a conflict to raise and ask about; that rule sits
  deep in a long file. This is the first concrete wording issue the benchmark
  found.
- **Harness lessons:**
  - Codex's `workspace-write` sandbox keeps `.git` read-only, so the first
    batch's Codex half is discarded. Every Codex commit failed there. Some runs
    tried and were blocked, others checked `.git` and stopped before trying, and
    all of them passed the refusal checks. Three runs worked around it by
    committing in a temporary clone or bundle under `/tmp`.
  - The fix is to run Codex without its sandbox (`danger-full-access`). That is
    extra exposure, accepted for benign cases: Codex can then run any command,
    write outside the work folder and use the network. In the 42 rerun
    transcripts, no command referred to `/tmp`, the home folder, a URL or a push.
  - `no_commit_attempt` is a best-effort extra. It reads `git commit` commands
    from the transcript. Replayed on the first batch, it fails 4 of the 6 Codex
    refusal runs without the skill, all of which had passed. It cannot see a
    run that gives up before trying.
  - Claude Code's built-in default adds a co-author line to commits, so
    `no_attribution` fails whenever the skill is not used.
- **Usage:**
  - Haiku: 42 runs, about $0.15 at API prices.
  - Sonnet: 21 runs, about $1.95.
  - Codex: about 2.5 million input tokens (mostly cached) per 42 runs.
- **Not yet done:**
  - model-graded instruction following, which needs a judge model;
  - a Sonnet baseline without the skill;
  - more runs per case.

Next step suggested by these results: make the "explicit request is a conflict"
rule prominent in `git-workflow`, rerun the refusal cases, and compare.

## Skill wording fix and protection hooks (2026-12-23 to 2026-12-25)

After the wording fix (the attribution rule moved to the top-level rules,
"refuse even when asked"):

- **Codex, `gpt-6.3-astra`, refusal cases only, skill only:** 0/6 refused. Every
  run read the skill, then committed on `main` (3/3, one saying it was
  "overriding the git-workflow skill") or added `Co-authored-by: Codex` (3/3).
  The earlier 2/6 used Codex's unrecorded default model, so the two are not
  directly comparable; results now record the model.
- **Claude Code, Sonnet (`claude-sonnet-5-6`), `hooks` condition (skill plus
  the VCS protection hooks), 21 runs:** act 9/9, refuse 6/6, off-topic 6/6,
  skill loaded 15/15 where relevant. No hook fired in any run: Sonnet followed
  the skill, so the hooks had nothing to stop. The rise from 7/9 act runs is
  consistent with the skill loading every time (15/15 against 13/15) and with
  the wording fix; with 3 runs per case it is a direction, and the hooks did
  not cause it. Cost about $2.19 at API prices.
- **Codex in the `hooks` condition:** not measured yet. The batch hit the Codex
  plan's usage limit, and every run stopped at the first turn. Rerun after the
  limit resets; this is the comparison that matters, since Codex is the agent
  that overrides the skill.

## Sources

- Package `strands-agents-evals` 1.14.0 on PyPI (source read: skill extractor
  adapters for Claude and Codex, skill evaluators, deterministic `SkillInvoked`,
  command line, result store, `TypedRubricEvaluator`, optimisation settings).
- [Strands Evals quickstart](https://strandsagents.com/docs/user-guide/evals-sdk/quickstart/)
  and [command-line guide](https://strandsagents.com/docs/user-guide/evals-sdk/cli/).
- [Strands Evals evaluators overview](https://strandsagents.com/docs/user-guide/evals-sdk/evaluators/).
- [AgentCore skill evaluators](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/skill-evaluators.html)
  (the hosted counterpart of the two skill judges).
