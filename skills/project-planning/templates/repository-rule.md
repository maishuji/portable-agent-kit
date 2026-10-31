# Optional project-planning activation rule

With the owner's authorization, copy the paragraph below into the repository's
existing agent instruction file (for example AGENTS.md). Do not replace existing
instructions or copy this explanatory heading. Installation alone does not enable
this rule; the harness must load the instruction file and support skill loading.

When a request advances or materially reassesses a project with an approved
`.private/plan.md` and `.private/status.md`, use the `project-planning` skill.
Read the plan and current status before choosing work. After authorized work,
reconcile affected status entries with observed evidence and include a compact
milestone overview in the final response: milestone ID/name, done, remaining, and
state/open exit gate. Use the status as the single source, identify the reporting
scope, preserve unknown scores, and distinguish proposals from approved milestones.
Report movement only against a recorded comparable baseline and name the next
unblocked action. Do not force a reassessment for trivial edits or commit/push-only
requests. Do not invent progress, change approved scope, publish private planning,
or treat this rule as authorization to implement, commit, push, or edit files
outside the user's request. Verify the private location is ignored before writing.
