---
name: project-planning
description: "Create and maintain a private project-level plan and milestone status for solo development. Use when starting or revisiting a project vision, roadmap, phased implementation, or when completed work must update .private/plan.md and .private/status.md."
---

# Private project planning and status

## Intended use

Use this optional skill when a solo developer starts, resumes, or materially
revises a **project-level** plan. It keeps two local working documents:

- `.private/plan.md`: the approved vision, scope, architecture direction,
  ordered milestones, dependencies, risks, and exit gates;
- `.private/status.md`: the current dashboard, evidence, blockers, and next work
  derived from that plan.

Trigger this skill for requests such as "plan this project", "turn this idea into
a roadmap", "what should I build next?", "resume the project from the plan", or
"update project progress after this feature". A feature should normally advance
or revise an existing project milestone; do not create a separate plan/status
pair for every feature.

## Non-goals

- Requiring project tracking for a small, short-lived, or already well-managed
  repository.
- Publishing roadmap promises, release notes, or user-facing documentation.
- Replacing issue trackers, team planning, architecture decisions, or release
  management when those are already the source of truth.
- Treating percentages as elapsed effort, ETA, test coverage, business value, or
  evidence that a feature is safe to release.
- Rewriting the project vision, marking work complete, or inventing evidence
  without the owner's agreement and repository proof.

## Inputs, outputs, and permissions

Inputs: the owner's vision and priorities; repository instructions and current
state; existing plans, decisions, code, tests, and private notes; constraints,
risks, dependencies, and acceptance evidence.

Outputs: a concise private plan and status; explicit questions/assumptions;
ordered next actions; milestone-to-evidence mapping; and honest blockers. Use the
reviewed templates in `templates/plan.md` and `templates/status.md` rather than
asking a model to invent boilerplate. Use `scripts/calculate_progress.py` for an
optional aggregate percentage.

Inspection and planning are read-only. Creating or changing `.private/plan.md`
and `.private/status.md` requires authorization to edit. A request to create or
update the project plan authorizes only those local planning files unless the
user says otherwise. It does not authorize implementation, package installation,
hardware operations, Git staging/commits, or external writes. Confirm `.private/`
is ignored before writing sensitive or local-only context; if it is tracked or
not ignored, stop and ask where private planning should live. Do not change
ignore settings or write requirements or decision records without authorization.
Never put secrets, credentials, private keys, or unnecessary personal data in
planning artifacts.

## Source-of-truth contract

Keep responsibilities distinct:

- The **plan** answers: what is the project, why does it exist, what is in/out,
  what architecture and constraints guide it, what milestones come in what
  order, and what evidence closes each milestone?
- The **status** answers: where are we now, what changed, what evidence exists,
  what remains blocked, and what should happen next?
- Durable user-facing behavior and architecture still belong in normal project
  documentation. Private files may link to them but must not become the only
  documentation required to use or maintain released software.

The plan changes when vision, scope, architecture direction, milestone order, or
exit gates change. The status changes when milestone state, accepted evidence,
blockers, focus, or next-work order changes. Do not rewrite the plan merely
because one task completed, and do not append status noise for every edit.

## Workflow

### 1. Detect planning mode and inspect safely

Determine whether this is initial planning, plan revision, status refresh, or
project resumption. Inspect repository instructions, branch/worktree, README,
architecture and roadmap documents, tests/CI, and any existing private plan and
status. Preserve local work. If another document or tracker already owns the
roadmap, ask whether the private files should summarize/link to it rather than
compete with it.

For initial planning, discuss the vision before writing. Identify target users,
problem, desired outcomes, non-goals, constraints, supported environments,
security/safety boundaries, and the owner's priority. Separate confirmed facts,
owner decisions, proposals, and unknowns. Ask only questions that materially
change scope, sequence, or architecture.

### 2. Identify requirements and significant architecture decisions

On initial planning or a material revision, identify the authoritative
requirements source and check whether any significant architecture choice needs
an Architecture Decision Record (ADR). Reuse existing issues, specs, and
records; link the relevant requirements and decisions from the affected
milestones and exit gates. Do not create files just to satisfy the check, or
reopen scope on a status-only refresh unless evidence reveals drift.

Read the **target** repository's contributor guide (`CONTRIBUTING.md` or the
guide linked from the README), if present, plus relevant templates and existing
conventions. The upstream process governs an upstream PR even if the user owns
the fork. With no upstream convention, draft reviewer context for the issue or
PR and suggest asking maintainers how to propose substantial changes. Do not post
without separate external-write confirmation. Do not add tracked records by
default. For contribution-only planning, stop at the response or authorized
scratch notes outside the checkout or in a verified ignored, untracked
`.private/` directory. Skip the plan/status workflow below unless the user
separately requests project-level tracking.

For projects the owner governs, default to `docs/prd/<scope>.md` for an
authorized shared standalone Product Requirements Document (PRD) and
`docs/adr/NNNN-<decision>.md` for an authorized shared decision record, unless
the project already has a convention. Small scopes can use inline requirements.
Record significant choices affecting durable interfaces, data formats, security
boundaries, deployment, or costly migrations, not routine implementation
choices. Do not invent decisions or claim approval. Use the [PRD template](templates/prd.md)
and the [ADR template and lifecycle](templates/adr.md) only when needed. For
full replacement, preserve the accepted record's substantive content. With
permission to edit both records, mark the predecessor `Superseded` and add
reciprocal links only when the replacement becomes authoritative.

### 3. Build or revise `.private/plan.md`

Copy/adapt `templates/plan.md`. Define a small number of outcome-oriented
milestones in dependency order. Each milestone must include:

- outcome and boundaries;
- implementation slices or decisions;
- dependencies and risks;
- validation strategy; and
- a binary **exit gate** describing the evidence needed for completion.

Do not use "code written" or "tests added" as the only exit gate when integration,
migration, usability, security, hardware, or operational acceptance matters.
Mark deferred work explicitly. Review the proposed plan with the owner before
representing it as approved. Link to authoritative requirements and decisions;
keep command transcripts and transient progress out of the plan.

### 4. Initialize or reconcile `.private/status.md`

Copy/adapt `templates/status.md`. Its current dashboard must correspond to the
plan's current milestone IDs and exit gates. Record:

- date, branch and latest relevant checkpoint when available;
- current focus and explicit readiness statement;
- milestone dashboard with done/remaining, evidence, and open gate;
- latest completed work and validation actually observed;
- blockers/unknowns;
- next work in executable dependency order; and
- detailed milestone sections, in dashboard order, with outcome, synchronized
  done/remaining/weight, state, checkboxes, evidence, and the binary exit gate.

Use the template's section order as the stable status schema: current-focus
summary, percentage rubric, milestone dashboard, recent evidence, blockers, next
work, detailed milestones, then the newest-first journal. Do not move detailed
checkboxes above the compact dashboard: humans must be able to scan project state
before reading implementation detail.

Every planned milestone must have exactly one dashboard row and one detailed
section with the same ID and name. Keep its state, score, weight, evidence, and
exit gate synchronized in both places. Each row's done and remaining values must
sum to 100%. Use checkboxes for concrete work slices and validation, but never
compute percentages from checkbox count: checklist items can differ greatly in
scope and risk. A milestone is `Complete`/`100%` only when its plan exit gate is
met; checked implementation tasks alone are insufficient.

When status and plan disagree, do not silently choose one. Inspect code/evidence,
identify the drift, and reconcile both with the owner. Historical entries do not
define current remaining work; keep a clear current dashboard before the journal.

### 5. Use percentages only under an explicit rule

Percentages are optional. Milestone exit gates and evidence remain authoritative.
If used, define a coarse rubric, for example:

- `0%`: not started;
- `25%`: groundwork or prototype only;
- `50%`: core behavior tested, major integration absent;
- `75%`: largely integrated, named acceptance gate still open;
- `100%`: the complete named exit gate passed.

Choose each score from evidence and explain it in the milestone row. Assign
explicit positive weights, or state that milestones are equally weighted. Run:

```bash
python3 .agents/skills/project-planning/scripts/calculate_progress.py 75 50 0
python3 .agents/skills/project-planning/scripts/calculate_progress.py 75:2 50:1 0:1
```

The first form uses equal weights; `score:weight` uses explicit weights. Copy the
reported done/remaining values into the status. Never maintain a separate manual
overall number that contradicts the milestone scores. Re-run the calculation
whenever a score or weight changes. `100%` is forbidden while any required exit
gate remains open, regardless of how much effort was spent.

### 6. Update status after meaningful project changes

After an implemented feature or investigation, first validate what actually
changed. Then update the affected dashboard row and matching detailed milestone
section together, plus evidence, blockers, next-work order, date/checkpoint, and
aggregate calculation. Check or add detailed tasks only when repository evidence
supports them. Add a short newest-first journal entry when it helps resume later;
include delivered outcome, validation, milestone movement, remaining gate, and
relevant side effects—not full command logs.

A feature may reveal a new dependency or invalidate an assumption. Update the
plan only if scope, design direction, milestone structure, or exit gates truly
changed; otherwise update status alone. Never infer progress from commit count,
lines changed, time spent, or test count without relating tests to an exit gate.

If the status becomes difficult to scan, move old journal entries to a dated
`.private/status-archive-YYYY-MM-DD.md` and link it. Keep one current dashboard;
do not let the archive become a second current source.

### 7. Resume sequentially and report honestly

When resuming work, read the plan first for intent and the status second for
current evidence. Verify the top next action still matches repository reality
before implementing it. If blocked, record the blocker and choose only another
unblocked task that respects dependencies; do not skip a safety or compatibility
gate merely to increase progress.

### 8. End meaningful project work with a milestone overview

Use `templates/handoff.md` for the final response after work that advances or
materially reassesses the project. Include the usual changes, validation, and
actual commits (if any), followed by a compact table of all milestones in the
approved reporting scope: ID/name, done, remaining, and state/open exit gate.
Highlight the current milestone. Name the reporting scope; do not silently omit
blocked, deferred, or optional milestones. Label excluded optional work explicitly.
For a very large plan, group the overview by existing plan phases and link to the
complete private dashboard without inventing a second milestone hierarchy.

Derive the table from the reconciled `.private/status.md`, not from a separate
estimate made for the response. Preserve unknown values as `Not assessed`; never
invent a percentage to fill the template. Show before/after movement only if the
previous state was recorded and comparable. Say `No milestone change` when
appropriate. Do not force a project-wide reassessment for a typo, commit-only,
or push-only request. Keep proposed new milestones separate from approved ones.

Summarize the calculation used when reporting aggregate progress, evidence added,
assumptions awaiting owner confirmation, and the exact next unblocked action.
State whether planning files are private/ignored and whether implementation or
validation was intentionally not performed. Keep detailed checklists in the
private dashboard rather than duplicating them in the final response. Do not
reproduce sensitive private context in a public-facing report.

Installing this skill does not guarantee activation in every harness. When the
owner wants this convention applied routinely, offer the reusable instruction in
`templates/repository-rule.md` for the repository's existing instruction file.
Adding that rule requires authorization; preserve existing repository rules and
do not impose planning on projects without an approved plan/status pair.
