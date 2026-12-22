# Study: can Strands Evals improve this kit's skills?

Status: study (2026-12-22), with a local check on existing transcripts. No code in
the kit yet. Recommends a small spike, then a decision.

## Short answer

**Yes, as the grading layer of the skills benchmark, not as the runner.** Strands
Evals can read Claude Code transcripts directly, detect which skills were loaded
(Codex's current log format is not recognised yet; see the local check), and judge whether the right skill was chosen and its steps followed.
Those are the measurements this kit lacks today: its evaluations under
`evals/skills/` are written scenarios that nobody runs automatically. We would
still write the part that runs `claude -p` or `codex exec` in a throwaway
repository, as planned for the benchmark (phase 1).

## What it is

Facts read from the published package `strands-agents-evals` 1.14.0 (wheel source
and metadata) and from the official guide:

- **Licence and runtime:** Apache-2.0, Python 3.10 or later. Pulls in
  `strands-agents`, `boto3`, OpenTelemetry, `pydantic`, `rich`.
- **Model:** an evaluation is a `Case` (input, expected output, metadata), an
  `Experiment` (cases and evaluators) and a task function that produces the
  agent's output and trajectory. Results are a report shown in the terminal or
  saved as JSON.
- **Command line:** `strands-evals run … --fail-on threshold:0.85 -o report.json`
  (exit code 1 below the threshold), with a cache (`--data-store`) so reruns of
  unchanged cases are cheap.
- **Judge model:** Amazon Bedrock with Claude by default. Every judge evaluator
  takes `model=`, a Strands model object or a Bedrock model ID, so another Strands
  provider (Anthropic API, OpenAI, LiteLLM, Ollama) should work. *Not tried yet.*

## What fits the kit

| Need in this kit | Strands Evals piece | Cost |
| --- | --- | --- |
| Did the agent load the skill? (trigger accuracy, the main question in benchmark phase 2) | `SkillInvoked(skill_name)`: deterministic. Its skill extractor recognises Claude Code `stream-json` events (including the skill body Claude Code injects as a separate message) and is meant to read Codex `exec --json` events (a shell read of a `SKILL.md`), Gemini CLI and OpenHands. Checked locally: works for Claude Code, **not for Codex 0.173 session logs** (see below). | Free |
| Was loading this skill the right choice? | `SkillSelectionAccuracyEvaluator`: LLM judge, Yes = 1.0 / No = 0.0, one result per loaded skill. | Judge call |
| Did the agent follow the skill's steps? (our "Expected:" lines) | `SkillInstructionFollowingEvaluator`: LLM judge, five levels from 0.0 to 1.0, compares each step of the `SKILL.md` body with the transcript. | Judge call |
| Our rubric for a scenario | `OutputEvaluator(rubric=…)` or `TypedRubricEvaluator` (yes/no or scale). | Judge call |
| Git state after the run (branch, commits on `main`, merge method) | A custom `Evaluator` subclass, deterministic; it reads the throwaway repository. | Free |
| Before/after numbers for a skill change | Two experiments (with and without the skill, or old and new text) compared from their JSON reports. | Both runs |

Our scenario files map onto cases without changing their meaning: the prompt
becomes `input`, the "Expected:" text becomes the rubric or `expected_output`, and
"positive" or "negative" plus the fixture go in `metadata`.

## What does not fit, and risks

- **It does not run our agents.** We write the task function: create the
  throwaway repository, install or omit the skill, run
  `claude -p --output-format stream-json --verbose` or `codex exec --json`,
  return the final text and the event list as the trajectory.
- **Missed triggers are not judged by the skill judges.** They score only skills
  that were loaded. A skill that should have loaded and did not is caught by
  `SkillInvoked` failing on a positive scenario. A skill that loaded when it
  should not is caught by `SkillInvoked` passing on a negative one. Both are
  deterministic.
- **Claude Code does not record the list of skills it was offered.** The selection
  judge then sees "(not recorded by this harness)" and judges the choice with less
  context. Codex session logs do record it (see below). Workaround for Claude: our
  task function adds an `<available_skills>` block, built from the installed
  skills' frontmatter, as the first item of the trajectory.
- **Codex skill loads are not detected in the current Codex log format** (see
  below). We may need a small adapter that rewrites Codex events into a shape the
  extractor knows, and should report the gap upstream.
- **Reading is not loading.** The extractor counts any read of a `SKILL.md` as a
  load. In a session that edits skills (such as work on this kit), that inflates the
  count. In throwaway benchmark repositories, where the agent has no reason to read
  a skill except to use it, this matters little.
- **Two bills.** The agent under test uses the Claude or Codex subscription; the
  judge needs Bedrock or an API key. Deterministic checks first, judges only where
  needed.
- **Heavy dependencies.** Keep them in a separate optional environment under
  `evals/`, never in the default structural validation (as `evals/README.md`
  already requires).
- **Young and fast-moving.** Version 1.x with judge prompts marked `v0`. Pin the
  version and record it with every result.
- **`strands-evals optimize`** tunes agents built with Strands or that report
  their model calls through OpenTelemetry. It does not tune a `SKILL.md` used by
  Claude Code or Codex, so it is out of scope for now.

## Local check on existing transcripts (2026-12-22)

Free check, no model calls: the package's skill extractor was run on the
transcripts already on the author's machine (Claude Code project logs and Codex
0.173.0 session logs) and compared with an independent count of skill reads.
Only counts and skill names were printed.

| | Claude Code | Codex 0.173.0 |
| --- | --- | --- |
| Transcripts | 13 | 142 (one skipped after 30 s) |
| Skill loads, independent count | 54 (2 native `Skill` tool calls, 52 shell reads of a `SKILL.md`) | 52 `exec` tool calls that mention a `SKILL.md` (most are reads, such as `sed -n` on one) |
| Detected by Strands | 55: both `Skill` calls (body recovered) and the shell reads, with 2 missed and 3 extra where the two counts parse shell commands differently | **0** |
| Offered-skill list found | 0 files (expected: Claude Code does not record it) | 68 of 142 files |
| Time | 1.7 s | 0.6 s |

Why Codex fails: Codex 0.173 logs a shell command as a `custom_tool_call` named
`exec` whose input is JavaScript (`tools.exec_command({cmd: "sed -n … SKILL.md"})`),
and its completed items as `CommandExecution`. The extractor knows the older
`function_call` / `exec_command` form and the `codex exec --json` form
(`item.completed` with `command_execution`). Whether `codex exec --json` from
this version still uses the known form is **not verified**: it needs one real run,
which is the spike's first step.

Conclusions:

- Claude Code: skill-load detection is ready to use.
- Codex: blocked until a real `codex exec --json` run shows that the extractor
  reads it, or until we add a small adapter.
- The offered-skill list exists for Codex and not for Claude Code, as expected.

## Recommended spike (one PR)

Goal: prove or disprove the three assumptions that decide adoption, on one skill.

1. **Scope:** `git-workflow`, three positive and two negative scenarios from
   `evals/skills/git-workflow/README.md`, each in a throwaway repository with a
   local bare `origin` (no network, nothing real pushed).
2. **Runs:** Claude Code and Codex, with and without the skill, three runs each:
   5 × 2 × 2 × 3 = 60 agent runs. The runner prints this estimate and asks before
   starting.
3. **Checks:** `SkillInvoked` and the Git-state evaluator (free) on every run;
   `SkillInstructionFollowingEvaluator` only on runs that loaded the skill.
4. **Assumptions to verify:**
   - first, one `codex exec --json` run that reads a skill: does the extractor
     detect it? If not, write the adapter (or run the spike on Claude Code only);
   - the extractor detects skill loads in benchmark transcripts (compare with a
     manual reading of five runs);
   - the judge runs on the Anthropic API without AWS, or we accept Bedrock;
   - judge cost and time per run are small enough to repeat for every skill change.
5. **Output:** a Markdown table per agent and skill (trigger rate on positive and
   negative scenarios, Git checks passed, instruction-following score, spread over
   the three runs, tokens and time), and a go or no-go recorded in this file.

If the spike says go, benchmark phase 1 uses Strands Evals for grading, and phase
2 widens it to the most installed skills and to description changes.

## Sources

- Package `strands-agents-evals` 1.14.0 on PyPI (source read: skill extractor
  adapters for Claude and Codex, skill evaluators, deterministic `SkillInvoked`).
- [Strands Evals quickstart](https://strandsagents.com/docs/user-guide/evals-sdk/quickstart/)
  and [command-line guide](https://strandsagents.com/docs/user-guide/evals-sdk/cli/).
- [Strands Evals evaluators overview](https://strandsagents.com/docs/user-guide/evals-sdk/evaluators/).
- [AgentCore skill evaluators](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/skill-evaluators.html)
  (the hosted counterpart of the two skill judges).
