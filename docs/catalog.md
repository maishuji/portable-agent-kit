# Catalog

## Agents

### `agent-skill-architect`

Designs and refactors provider-neutral agents and skills for lower context cost
without weakening behavior, policy, permissions, or evaluations.

- **Use when:** creating, reviewing, compressing, or restructuring an agent or skill.
- **Do not use when:** implementing ordinary application code or making provider-specific adapter changes.
- **Required capabilities:** `read-only` and bounded `code-execution`; `file-editing` only with explicit authorization.
- **Source:** [`agents/agent-skill-architect/`](../agents/agent-skill-architect/)
- **Evaluation:** representative positive, negative, and edge-case tasks with a 14-point rubric.

### `rust-validation-engineer`

Independently reviews Rust plans, code, and tests with severity-ranked findings, repository evidence, and explicit limits on validation claims.

- **Use when:** reviewing Rust implementation plans or patches, designing regression coverage, or checking evidence for release gates.
- **Do not use when:** replacing domain-specific hardware/security review, claiming physical acceptance from tests, or modifying files without authorization.
- **Required capabilities:** `read-only` and bounded `code-execution`; authorized `file-editing` only for test/implementation work. No privileged or external writes by default.
- **Source:** [`agents/rust-validation-engineer/`](../agents/rust-validation-engineer/)
- **Evaluation:** positive, negative, and edge-case tasks with a 14-point rubric in [`evals/agents/rust-validation-engineer/`](../evals/agents/rust-validation-engineer/).
- **Zed:** [generate and install a project-local skill](../adapters/zed/README.md) to invoke the role; this does not register a separate native agent.

## Dreamcast/KOS agent

### `dreamcast-kos-engineer`

Coordinates KallistiOS development across KOS core APIs, the cross-toolchain,
kos-ports, dcload host tools, remote debugging, and Dreamcast hardware.

- **Use when:** building, deploying, debugging, or reasoning about Dreamcast software with KOS.
- **Do not use when:** working on unrelated Sega SDKs, ordinary desktop code, or provider adapter configuration.
- **Required capabilities:** `read-only`, `web-research`, and bounded `code-execution`; `file-editing` only with explicit authorization.
- **Source:** [`agents/dreamcast-kos-engineer/`](../agents/dreamcast-kos-engineer/)
- **Evaluation:** cross-workflow, version-drift, safety, and hardware-verification tasks.

## Everyday software engineering skills

### `activity-journal`

Maintains an explicitly enabled, newest-first history of visible requests,
decisions, actions and validation. A deterministic script inserts entries without
rewriting older notes; capture is best effort, not background monitoring.

- **Use when:** repository instructions opt in to automatic activity capture.
- **Do not use when:** capturing other chats, storing secrets, or publishing transcripts.
- **Required capabilities:** `read-only`, authorized `file-editing`, and bounded `code-execution`. No Git or external writes by default.
- **Source:** [`skills/activity-journal/`](../skills/activity-journal/)
- **Evaluation:** privacy, pause/exclusion, evidence honesty and idempotency scenarios in [`evals/skills/activity-journal/`](../evals/skills/activity-journal/).
- **Installation:** use the normal copy installer, or its `--link` mode for a machine-local symlink. Never run copy replacement against a symlink. Harness discovery must be verified separately.

### `feature-validation`

Reviews proposed or implemented features for observable correctness, architecture,
security, test coverage, maintainability, readability, extensibility, and
justified design patterns. Writes focused unit/regression tests only when authorized.

- **Use when:** reviewing a feature before integration, checking design and security risks, or adding missing feature tests with permission.
- **Do not use when:** seeking a guarantee of release readiness from unit tests, replacing specialist security/domain review, or imposing patterns without a concrete need.
- **Required capabilities:** `read-only` and bounded safe `code-execution` for review; authorized `file-editing` for tests or in-scope repairs. No destructive or external writes by default.
- **Source:** [`skills/feature-validation/`](../skills/feature-validation/)
- **Evaluation:** positive, negative, and edge-case scenarios with a nine-item rubric in [`evals/skills/feature-validation/`](../evals/skills/feature-validation/). These scenarios are not executed by the structural validator.

### `spec-to-delivery`

- **Use when:** You explicitly want to turn an approved spec into bounded implementation work and independent review. Start sequentially; use parallel work only when the loaded Git workflow and workspace support it.
- **Source:** [`skills/spec-to-delivery/`](../skills/spec-to-delivery/)
- **Evaluation:** [Behavioral scenarios and rubric](../evals/skills/spec-to-delivery/).

### `git-workflow`

Plans small, focused Conventional Commits with meaningful message bodies,
verified repository-local identity, and no co-author or assistant attribution.
Checks that the working branch and intended base are still current before staging
and committing, and never commits directly on protected `main` or `dev` branches,
except the very first commit of a brand-new repository. Pull requests are merged
with rebase-and-merge only, to keep history linear.

- **Use when:** implementing incremental work, preparing commits, or coordinating authorized parallel worktrees, reviewed PRs and integration.
- **Do not use when:** publishing releases or rewriting history without authorization; loading the skill does not authorize commits, PR mutations or pushes.
- **Required capabilities:** `read-only`, bounded `code-execution`, and authorized `file-editing` for implementation, staging, or local commits. External writes require separate confirmation.
- **Source:** [`skills/git-workflow/`](../skills/git-workflow/)
- **Evaluation:** positive, negative, and edge-case scenarios with a fourteen-item rubric in [`evals/skills/git-workflow/`](../evals/skills/git-workflow/), including protected-branch approval, branch freshness, exact message review, pinned specialist PR review, sibling rebases and worktree cleanup. Behavioral scenarios are not run by the structural validator.

### `project-planning`

Creates and maintains a private project-level plan and milestone dashboard for
solo development, with ordered exit gates, evidence-based status updates, and
optional deterministically calculated progress.

- **Use when:** starting or revisiting a project vision/roadmap, resuming a multi-stage project, or updating global project status after meaningful feature work.
- **Do not use when:** tracking every small task, publishing a roadmap, replacing an existing authoritative tracker, or deriving readiness from time spent or code volume.
- **Required capabilities:** `read-only` for planning and repository inspection; authorized `file-editing` for ignored `.private/plan.md` and `.private/status.md`; bounded `code-execution` for deterministic progress calculation. No implementation, Git, or external writes by default.
- **Source:** [`skills/project-planning/`](../skills/project-planning/)
- **Evaluation:** positive, negative, and edge-case scenarios with a nine-item rubric in [`evals/skills/project-planning/`](../evals/skills/project-planning/), including privacy, stale-plan reconciliation, and percentage consistency.

### `release-management`

Audits, plans, locally prepares, hands off, and verifies releases using an
explicit compatibility contract, Semantic Versioning, curated changelogs,
exact-SHA gates, and immutable release evidence.

- **Use when:** choosing a version, reviewing release readiness, preparing local release files or tags, drafting an exact publication handoff, or verifying an existing release.
- **Do not use when:** replacing ordinary commit planning or directly pushing tags, creating remote releases, uploading assets, publishing packages, or announcing releases; version one performs no external writes.
- **Required capabilities:** `read-only`; permitted `web-research` or equivalent read-only remote access for current provider/registry verification; bounded `code-execution` for local gates; authorized `file-editing` for local preparation. Local tags require separate authorization. No `external-write` capability in version one.
- **Source:** [`skills/release-management/`](../skills/release-management/)
- **Evaluation:** positive, negative, and edge-case scenarios with an eleven-item rubric in [`evals/skills/release-management/`](../evals/skills/release-management/), including compatibility-driven SemVer, exact-SHA evidence, identity separation, untrusted metadata, immutable tags, and partial-release verification.

### `documentation`

Writes readable English documentation with a Getting Started-first README,
required standard sections, structured advanced docs, and validated Mermaid
sequence and C4-style architecture diagrams.

- **Use when:** creating or updating READMEs, guides, architecture explanations, or documentation navigation.
- **Do not use when:** changing application behavior or publishing documentation without separate authorization.
- **Required capabilities:** `read-only`, bounded `code-execution` for checks, and authorized `file-editing` for documentation changes.
- **Source:** [`skills/documentation/`](../skills/documentation/)
- **Evaluation:** positive, negative, and edge-case scenarios with an eight-item rubric in [`evals/skills/documentation/`](../evals/skills/documentation/). Mermaid rendering and behavioral evaluations are separate from the structural validator.

### `mermaid-diagrams`

Creates, reviews and simplifies readable Mermaid diagrams for narrow Markdown
viewers: C4-style structure, sequences, data models and lifecycles, with width
budgets measured from the rendered output and honest renderer validation.

- **Use when:** drawing or repairing architecture, interaction or data-model diagrams, or making a wide diagram readable.
- **Do not use when:** restructuring a README or general documentation (use `documentation`), or when concise prose is clearer than a diagram.
- **Required capabilities:** `read-only`, bounded `code-execution` for render checks, and authorized `file-editing` for diagram files.
- **Source:** [`skills/mermaid-diagrams/`](../skills/mermaid-diagrams/)
- **Evaluation:** [behavioral scenarios](../evals/skills/mermaid-diagrams.md).

### `rust-tdd`

Guides Rust features and fixes through an evidence-backed red → green →
refactor cycle, with isolated tests and honest baseline/validation results.

- **Use when:** specifying, implementing, or reviewing behavior changes and regression coverage in a Rust project.
- **Do not use when:** substituting unit tests for physical hardware or desktop acceptance, or making unrelated fixes just to obtain green tests.
- **Required capabilities:** `read-only` and bounded `code-execution`; authorized `file-editing` for tests and implementation. No hardware or external writes by default.
- **Source:** [`skills/rust-tdd/`](../skills/rust-tdd/)
- **Evaluation:** positive, negative, and edge-case scenarios with an eight-item rubric in [`evals/skills/rust-tdd/`](../evals/skills/rust-tdd/).

### `asus-keyboard-backlight-discovery`

Safely inventories exact ASUS ROG Zephyrus Duo keyboard-backlight capabilities
using read-only LED, driver, kernel, Debian, and daemon evidence.

- **Use when:** investigating a specific laptop before selecting a keyboard-brightness backend or claiming compatibility.
- **Do not use when:** changing brightness, effects, displays, system policy, or packages; read-only discovery is not a hardware write test.
- **Required capabilities:** `read-only`, bounded non-mutating `code-execution` on an authorized target, and `web-research` when permitted; authorized `file-editing` only to record findings.
- **Source:** [`skills/asus-keyboard-backlight-discovery/`](../skills/asus-keyboard-backlight-discovery/)
- **Evaluation:** positive, negative, and edge-case scenarios with an eight-item rubric in [`evals/skills/asus-keyboard-backlight-discovery/`](../evals/skills/asus-keyboard-backlight-discovery/). Hardware support is not established by structural validation.

## Learning and language skills

### `mnemonic-evaluator`

Reviews multilingual vocabulary and phrase mnemonics against the learner's
objective, with French/English or other familiar associations, evidence-backed
ratings, and explicit limits on pronunciation and learning-effectiveness claims.

- **Use when:** reviewing or comparing mnemonics, identifying retrieval failures, or designing learner recall checks.
- **Do not use when:** generating without evaluation, automatically approving notes, or claiming memory improvement without recall evidence.
- **Required capabilities:** normally supplied-text review only; `read-only` for authorized file inspection and optional permitted `web-research` for linguistic verification. No collection/provider access or write side effects.
- **Source:** [`skills/mnemonic-evaluator/`](../skills/mnemonic-evaluator/)
- **Evaluation:** twelve synthetic positive, negative, and edge-case scenarios with a review rubric in [`evals/skills/mnemonic-evaluator/`](../evals/skills/mnemonic-evaluator/). Behavioral execution and learner effectiveness have not been established by structural validation.

## Creative writing skills

### `story-structuring`

- **Use when:** Developing a fictional world, character backstory, or plot, or adapting a story for games or audio.
- **Do not use when:** You only need copyediting or want an existing story rewritten without reviewing the proposed changes.
- **Required capabilities:** `read-only` for reviewing material; authorized `file-editing` for updating the writing workspace.
- **Source:** [`skills/story-structuring/`](../skills/story-structuring/)
- **Evaluation:** [Behavioral scenarios and rubric](../evals/skills/story-structuring/).

## Dreamcast/KOS skills

- [`kos-build-environment/`](../skills/kos-build-environment/) — KOS toolchains, `environ.sh`, Makefiles, and build failures. Evaluation: [`evals/skills/kos-build-environment/`](../evals/skills/kos-build-environment/).
- [`kos-ports-integration/`](../skills/kos-ports-integration/) — kos-ports dependencies, compatibility, linking, and licensing. Evaluation: [`evals/skills/kos-ports-integration/`](../evals/skills/kos-ports-integration/).
- [`kos-deploy-debug/`](../skills/kos-deploy-debug/) — dcload IP/serial, `dc-tool`, PC I/O, exceptions, and GDB-over-dcload. Evaluation: [`evals/skills/kos-deploy-debug/`](../evals/skills/kos-deploy-debug/).
- [`dreamcast-hardware/`](../skills/dreamcast-hardware/) — SH-4, PowerVR, AICA, Maple, VMU, storage, networking, and video analysis. Evaluation: [`evals/skills/dreamcast-hardware/`](../evals/skills/dreamcast-hardware/).

## GP2X skills

- [`gp2x-handhelds/`](../skills/gp2x-handhelds/) — GP2X F100/F200, Wiz and Caanoo: toolchains, SDL behavior, input/display/audio quirks, performance limits and deployment. Evaluation: not yet written.

When adding an asset, include:

- name and one-sentence purpose;
- when it should be used;
- when it should not be used;
- required tools or permissions;
- links to its source directory; and
- evaluation status.
