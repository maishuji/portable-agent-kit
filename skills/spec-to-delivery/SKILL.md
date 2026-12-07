---
name: spec-to-delivery
description: Turn an approved feature specification into bounded, evidence-based implementation and independent review. Use when a user asks to plan and deliver a feature from a spec; preserve owner authority over scope and approval.
disable-model-invocation: true
---

# Spec to delivery

## Purpose and limits

Use this opt-in workflow to carry an approved feature spec through planning,
implementation, and independent validation. The default is sequential work in the
current authorized workspace. Do not treat this skill as authorization to edit,
run risky commands, write externally, use Git, commit, or merge; obtain permission
under the applicable project and user instructions.

The spec owner decides requirements, resolves ambiguity, and approves any spec
change. This workflow grants no new approval power to an implementer, reviewer,
agent, tool, or budget. Never silently reinterpret or expand an approved spec.

## Inputs and handoff

Read `templates/handoff.md` and produce a compact handoff before implementation.
Record the approved objective and non-goals, observable acceptance criteria,
write ownership and dependencies, evidence available, and a bounded effort/time
budget. Mark unknowns explicitly. If a necessary decision is missing, ask the
owner; do not convert an assumption into acceptance criteria.

## Workflow

1. **Frame the request.** Confirm which spec and revision are approved, identify
   the owner and requested delivery, and distinguish requirements from proposals.
   If approval or scope is unclear, stop before implementation and ask.
2. **Make the handoff.** State objective, non-goals, and observable pass/fail
   criteria. Bound implementation write ownership to named files or modules, list
   dependencies and excluded areas, and record available evidence, evidence gaps,
   and the budget. The budget limits work; it never waives review or safety gates.
3. **Review the plan against risk.** Inspect repository instructions and relevant
   architecture. Check scope, dependencies, interfaces, security/data boundaries,
   failure modes, migration/compatibility, and validation strategy in proportion
   to risk. For a cross-cutting, high-risk, or disputed plan, ask a separate
   read-only reviewer to challenge the plan before delegation. Give them the
   spec, proposed split, and relevant constraints; ask for blockers and a simpler
   alternative. Record how material disagreements were resolved or take them to
   the owner. Stop if a necessary review is unavailable. Reuse an existing spec,
   issue, or `project-planning` artifact rather than duplicating requirements.
4. **Implement sequentially.** Work only inside the agreed write boundary. Validate
   each meaningful step with the smallest safe relevant checks. Record actual
   commands/results and distinguish tests run from checks proposed. Preserve
   unrelated user work. If evidence becomes stale, requirements conflict, scope
   must expand, or a decision is needed, stop the affected work and return the
   question or spec change to the owner.
5. **Freeze the review target.** Identify the exact base and head revisions for
   review. If revisions are unavailable or the workspace is uncommitted, provide
   a frozen, complete local diff and identify its base; do not describe a moving
   worktree as frozen. Include the approved criteria and relevant validation
   evidence. Any target change invalidates the review and requires a fresh review.
6. **Request independent feature validation.** Have a distinct reviewer use the
   `feature-validation` skill to review the exact frozen base/head or local diff
   against the handoff, repository contracts, and evidence. The implementer must
   not present self-review as independent review. Address findings within scope,
   then freeze and review the changed target again. If independent review is
   unavailable, report the gate as unmet; do not claim delivery is fully reviewed.
7. **Hand off honestly.** Report changed paths, criteria met or not met, exact
   validation and review evidence, unresolved risks, budget status, and any owner
   decisions needed. Do not imply approval, merge, or release unless separately
   authorized and actually completed.

## Stale evidence and stop conditions

Evidence is stale when it no longer describes the reviewed target or relevant
context: for example, code changes after review, base movement, changed
requirements, failed/replaced validation, or changed dependency/interface
assumptions. Mark affected evidence stale and rerun checks or review as needed.
Do not use a prior review to approve a new diff. A changed requirement goes to the
spec owner for decision and approval before implementation proceeds.

When the budget is exhausted, stop implementation and report completed work,
remaining criteria, evidence, and the next decision. Never skip plan checks,
tests, independent review, required authorization, or safety gates to fit budget.
The owner may explicitly authorize a revised budget or narrower scope.

## Optional parallel work

Sequential execution is the supported default. Parallelize only if `git-workflow`
is explicitly loaded for the task, its current instructions explicitly support
parallel integration, and the required isolation is verified before delegation.
Assign non-overlapping write ownership and explicit dependency/merge order. If any
condition is missing or cannot be verified, stay sequential. Do not rely on an
uncommitted parallel reference by path or treat parallel completion as review;
independent feature validation of the final frozen target remains required.
