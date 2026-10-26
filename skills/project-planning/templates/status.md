# <Project> — milestone status — YYYY-MM-DD

Last updated: **YYYY-MM-DD**. Read the current dashboard first; historical entries
are newest first and describe the state at that date, not today's remaining work.

Plan: [`.private/plan.md`](plan.md)

Branch/checkpoint: `<branch>` / `<commit-or-not-recorded>`

Privacy: `.private/` is ignored by Git; do not force-add this file.

## Current focus: <milestone or outcome>

**Estimated overall project progress: <calculated-done>% done / <calculated-remaining>% remaining.**

**Required milestone gates closed: <closed> of <total>.**

<One short readiness paragraph: what works now, what does not, and whether the
project is deployable/releasable. Do not infer readiness from the percentage.>

### How to read the percentages

Percentages are coarse planning estimates, not effort, ETA, coverage, business
value, or permission to release. Use one stable rubric:

- `0%`: not started;
- `25%`: groundwork or prototype only;
- `50%`: core behavior tested, major integration absent;
- `75%`: largely integrated, named acceptance gate still open;
- `100%`: the complete named exit gate passed.

Calculation: `<equal weights | explicit weights and rationale>`. Generate the
overall done/remaining values with `calculate_progress.py` from the dashboard
scores. Optional/deferred milestones excluded from the calculation must be named
explicitly. Exit gates and evidence remain authoritative.

### Milestone dashboard

| ID | Milestone | Weight | Done | Remaining | Implemented / evidence | Still required before completion |
| --- | --- | ---: | ---: | ---: | --- | --- |
| M1 | <outcome> | 1 | 0% | 100% | <verified evidence or "Not started"> | <open exit gate> |
| M2 | <outcome> | 1 | 0% | 100% | <verified evidence or "Not started"> | <open exit gate> |

For every included row, `Done + Remaining = 100%`. A `100%` row must say that no
required item remains within that milestone; cross-milestone or optional work must
be identified separately rather than hidden.

## Latest completed work and validation

- <Outcome, observed validation, and relevant limitation.>

## Blockers and unknowns

- <Blocker/unknown, owner, and resolution condition; or "None recorded".>

## Next work, in dependency order

1. <First executable unblocked action.>

## Detailed milestones

Keep one subsection per dashboard row, in the same ID/order. Checkboxes describe
work slices; they do not replace the binary exit gate or percentage calculation.

### M1 — <Milestone name> · <Not started | In progress | Blocked | Complete>

**Outcome:** <User/project capability produced by this milestone.>

**Done:** <done>% · **Remaining:** <remaining>% · **Weight:** <weight>

- [ ] <Concrete work or decision>
- [ ] <Validation or integration evidence>
- [ ] <Operational, security, migration, hardware, or user acceptance when needed>

**Evidence:** <Observed tests, artifacts, decisions, or "None yet".>

**Exit gate:** <Binary completion condition from plan.md.>

**Exit-gate state:** <Not met | Partially met | Met> — <concise reason>.

### M2 — <Milestone name> · <Not started | In progress | Blocked | Complete>

**Outcome:** <User/project capability produced by this milestone.>

**Done:** <done>% · **Remaining:** <remaining>% · **Weight:** <weight>

- [ ] <Concrete work or decision>
- [ ] <Validation or integration evidence>

**Evidence:** <Observed tests, artifacts, decisions, or "None yet".>

**Exit gate:** <Binary completion condition from plan.md.>

**Exit-gate state:** <Not met | Partially met | Met> — <concise reason>.

## Change journal — newest first

### YYYY-MM-DD — <Outcome>

- Delivered:
- Validation observed:
- Milestone movement:
- Remaining gate:
- Side effects / limitations:

## Update convention

- Keep this section order stable: summary, dashboard, current evidence, detailed
  milestones, then history.
- Keep dashboard and detailed milestone IDs, names, percentages, weights, state,
  evidence, and exit gates synchronized with each other and with `plan.md`.
- Update only when evidence, milestone state, blockers, focus, or next-work order
  changes; do not add noise for every edit.
- Derive the overall percentage from displayed scores/weights; never maintain a
  contradictory manual number.
- Never mark a milestone `100%` or `Complete` while its required exit gate is open.
- Add journal entries newest first; archive old entries when scanning degrades.
- Do not store secrets or force-add this private file to Git.
