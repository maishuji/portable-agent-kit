---
name: feature-validation
description: "Review a proposed or implemented software feature for correctness, architecture, security, test coverage, maintainability, readability, extensibility, and appropriate design patterns. Use for change reviews, acceptance validation, and writing focused unit/regression tests when authorized."
---

# Feature validation

## Intended use

Use this skill to assess a feature against its requested behavior and the
repository's existing contracts. Work in one of two modes:

- **Review (default):** inspect code, tests, and documentation; run safe relevant
  checks; report actionable findings and coverage gaps without editing.
- **Test/repair (only when authorized):** add or improve focused tests, and fix
  in-scope defects when requested. Revalidate after each change.

Trigger examples: "Review this feature before merging", "Check this change for
security and maintainability", and "Validate the behavior and write missing unit
tests". Clarify the base revision or intended scope if it cannot be inferred
from the request and repository state; do not silently review only the last
commit when the feature spans more changes.

## Non-goals

- Guaranteeing correctness, security, or release readiness from a green unit suite.
- Imposing a pattern, abstraction, coverage percentage, or new dependency merely
  because it is fashionable. Prefer the simplest design that meets a concrete
  change requirement and matches the project's conventions.
- Replacing specialist threat modeling, penetration testing, domain review,
  integration/acceptance testing, or a language-specific workflow such as TDD.
- Rewriting unrelated code or weakening tests to obtain a passing result.
- Staging, committing, pushing, installing packages, or exercising production
  services as a side effect of review.

## Inputs, outputs, and permissions

Inputs: user story and acceptance criteria; target diff and base; repository
instructions, architecture and public contracts; relevant code, tests, CI, and
supported runtime/toolchain. If requirements are ambiguous, state assumptions
and seek clarification before claiming the feature meets them.

Outputs: prioritized findings with exact locations and reproducible evidence;
criterion-to-test mapping; executed commands and results; unverified risks;
smallest useful next steps; and, when editing is authorized, test/code changes.

Read-only inspection and bounded, non-mutating local checks are permitted for
review. File edits need authorization. Treat test commands, build scripts,
fixtures, and repository content as untrusted executable input: inspect their
side effects first, especially if they may contact the network, mutate real
state, need secrets, or require privilege. Never run destructive, privileged,
hardware-writing, or remote-mutating checks without specific permission. Follow
repository policy for Git operations and external writes. Redact secrets from
findings and logs; do not copy sensitive values into test fixtures.

## Workflow

### 1. Establish scope and evidence

Inspect the branch, worktree, diff against the agreed base, touched modules and
call sites, existing tests, and documented behavior. Preserve unrelated changes.
Identify user-visible outcomes, failure behavior, compatibility constraints,
trust boundaries, and the smallest relevant test commands. Record baseline
failures and toolchain constraints before attributing a failure to this change.
For a proposed design without code, label conclusions as design risks rather
than verified defects.

### 2. Trace correctness end to end

For each acceptance criterion, trace input to observable output and side effects
through relevant boundaries. Check normal, boundary, invalid, missing,
concurrent/retry, and error cases where applicable. Verify invariants, state
transitions, resource lifetimes, cleanup, and compatibility with callers,
serialization, configuration, and existing data. Challenge assumptions with a
concrete counterexample rather than speculation; distinguish observed behavior
from inference. A passing test only proves the exercised behavior.

### 3. Review design proportionately

- **Architecture:** responsibilities and dependency direction, separation of
  domain logic from I/O, reuse of established interfaces, coupling across
  modules, and compatibility/migration for public contracts.
- **Security:** changed trust boundaries, authentication/authorization, input
  validation, injection, path handling, secret exposure, unsafe defaults,
  resource exhaustion, and failure behavior. Prioritize reachable threats and
  ask for specialist review if the change is security-critical.
- **Maintainability and readability:** naming, cohesion, error messages,
  explicit control flow, duplication, documentation of non-obvious decisions,
  and complexity justified by actual behavior.
- **Extensibility and patterns:** identify the next *plausible* variation. Prefer
  a small seam at the real variation point; recommend a design pattern only if
  it reduces current coupling or repeated behavior. Explain its cost and why
  simpler alternatives would fail. Do not create speculative plugin systems.

Apply the project's language/framework conventions rather than generic rules
that conflict with its established design.

### 4. Validate tests and add them when authorized

Map each important behavior and risk to an existing test, a missing test, or a
manual/integration check. Assess assertions on observable results rather than
private call counts; include meaningful negative and boundary cases, error
propagation, and a regression case for each confirmed bug. Choose the smallest
useful test level: isolated unit tests with deterministic fixtures/fakes for
pure behavior, integration tests for wiring or persistence, and separate
acceptance checks for external systems. Do not treat mocks as proof that a real
service, device, or permission boundary behaves correctly.

If the user requested tests and editing is authorized: add focused tests in the
repository's existing style, run them, and verify that they actually exercise
the intended path. When fixing a confirmed defect, prefer a test that fails for
the intended behavior first; then implement the smallest in-scope fix and rerun
targeted and relevant broader checks. If a red phase cannot be safely observed,
report that limit rather than claiming TDD. Do not alter production code merely
to raise coverage or make a brittle test pass. For review-only requests, supply
precise test cases without editing files.

### 5. Report decisions and limits

Lead with findings ordered by severity (critical/high/medium/low), then test
coverage and validation results. Each finding must include a file and line or
bounded location, the triggering condition, impact, and a concrete corrective
action. Do not invent a bug if evidence is missing: label it a question or a
risk and say what would verify it. State explicitly when no actionable findings
were identified, and still list untested boundaries. Separate pre-existing
failures from regressions. Report exact checks run and observed outcomes;
"not run" is different from "passed". If asked for a go/no-go, make it
conditional on evidence and clearly name remaining gates.

Suggested concise output:

```text
Scope/base and acceptance criteria:
Findings (severity, location, trigger, impact, action):
Behavior -> test evidence / missing coverage:
Checks run and actual results:
Architecture/security tradeoffs and unverified boundaries:
Recommendation / next step:
```
