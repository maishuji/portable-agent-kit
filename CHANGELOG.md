# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).

## Unreleased

## [0.3.0] - 2026-12-25

Behaviour changes for existing `git-workflow` users: pull requests are now merged only by rebase (the agent stops if the host disallows it), merged feature branches are deleted without asking once verified (locally and on the remote), AI attribution is refused even when requested, and legacy `master` is protected like `main` and `dev`. No migration is needed; repositories that rely on merge commits or squash merges must merge those pull requests themselves.

### Added

- Added a skill benchmark runner (`evals/bench/`) that runs Claude Code or Codex on a skill's scenarios in throwaway repositories, with and without the skill, and grades the results with checks that need no model calls. See `evals/strands-evals-study.md` for the results.
- Added an opt-in `spec-to-delivery` skill that carries an approved feature spec through scoped work and independent review.
- Added a read-only worktree inventory (`scripts/worktree_inventory.py`, `docs/worktree-inventory.md`) that reports linked worktrees, branches and bounded status before and after parallel work.
- Added an architecture overview with diagrams (`docs/architecture.md`) and a documentation index (`docs/README.md`).
- Added a `hooks` benchmark condition (the skill plus the VCS protection hooks), and recorded each run's model in the benchmark results and summary.
- Added VCS protection hooks (`scripts/install_hooks.py --provider git`): local Git hooks that refuse commits and other updates on `main`, `dev` and `master` (except a new repository's first commit and `git pull --ff-only`) and commits crediting an AI, also under `--no-verify`. See `docs/hooks/vcs-protection.md`.
- Made `scripts/install_skills.py` accept `--destination` more than once, so one command installs into both `.agents/skills/` and `.claude/skills/`, and recorded the tested findings that Claude Code (including inside Zed) reads only `.claude/skills/` and Codex reads `.agents/skills/` and `.codex/skills/` but not `.claude/skills/`. Documented the recommended layout: one link per skill in each client's folder, at project and user level.
- Added a release changelog gate: `release-management` ships `scripts/check_changelog.py`, which requires a dated, non-empty version section, an empty `Unreleased` and a comparison link, and prints that section as the hosted release notes; a tag and release CI job runs the same check.
- Added a Claude Code usage warning: a status line showing five-hour and weekly subscription usage with a warning from 80%, and a `UserPromptSubmit` hook that tells the agent once per session, level (80%, 95%) and window, safe for parallel sessions.
- Documented the Codex `tui.status_line` footer items for the five-hour and weekly limits.
- Added shared policy rules for choosing sub-agent model tiers by complexity, quality and cost, and for warning the owner at 80% of the shortest usage window.
- Added `story-structuring` for fictional worlds, characters, and plots, with a reusable workspace template and behavioral evaluation scenarios.
- Added a `mermaid-diagrams` skill for narrow, readable diagrams, C4-style architecture views, concise sequences, semantic and accessible color guidance, and explicit renderer-validation limits.
- Added a Codex adapter that builds an explicit-version, skills-only Agent Plugin from complete canonical skill directories.
- Added an opt-in automatic activity journal skill with safe newest-first insertion, duplicate protection, behavioral evaluations, and unit tests.

### Changed

- Made `--hooks all` select only the hooks the chosen provider supports, and made `git-workflow` protect legacy `master` and point to the hooks.
- Made `git-workflow` refuse AI or tool attribution outright, even when the user, a repository rule, a template or a hook asks for it: the agent refuses explicitly; when the user asked, it makes no commit or PR in that turn and offers to proceed without the line; a repository rule or template that asks for it is ignored with a note; a hook that adds it is checked before the first commit, and a commit that still carries it is never pushed. A real person's `Co-authored-by`, explicitly requested, stays allowed. The rule was added to the top-level rules and non-goals, and the commit-message step now defers to it, after a benchmark showed Codex treating the old "raise it and ask" wording as permission to comply.
- Made `git-workflow` delete a feature branch locally and on the remote without asking once its pull request is verified as merged and both tips equal the merged head, backed by a narrow standing exception in the shared external-write policy.
- Made the changelog version section release-blocking in `release-management`, added a short standard release path, and required publishing with the changelog section as notes, read from the changelog at the tag, and an already pushed annotated tag (checked separately; `--verify-tag` stops the host from creating one) instead of generated notes or a host-created tag.
- Made rebase-and-merge the only pull request merge method in `git-workflow`; if the host disallows it, the agent stops and reports instead of falling back to merge commits or squash.
- Allowed one exception to the `git-workflow` protected-branch rule: the first commit of a brand-new repository with an unborn `HEAD`, no refs and an explicit request.
- Extended the `git-workflow` no-attribution rule to pull request titles, descriptions and review comments, overriding tool or harness defaults, with a matching behavioral evaluation scenario.
- Added an installer `--link` mode that installs relative symlinks to canonical skills, converts existing copies only with `--replace` (backing up differing ones), refuses Git-tracked destinations and foreign links, and warns when a link is not ignored by Git.
- Extended `git-workflow` with an opt-in parallel PR workflow, independent review, serialized integration, and safe worktree cleanup guidance.
- Extended `mermaid-diagrams` with a width budget measured from the rendered SVG, concrete label and layout limits, `autonumber` with a detail table for sequences, data models as UML class diagrams with multiplicities, numbered rings with an explicit stage split, and renderer-version pinning.
- Moved Zed-specific Mermaid restrictions and observations into a conditionally loaded reference, keeping the core skill viewer-neutral and the lifecycle workaround general.
- Extended `mermaid-diagrams` with security architecture view selection, trust-boundary and sensitive-flow guidance, and limits on treating diagrams as security assurance.
- Documented the user-selected undirected-path lifecycle layout in `mermaid-diagrams`, with explicit direction trade-offs and odd-stage-count limitations.
- Added requirements and architecture-decision checks to `project-planning`, with optional PRD/ADR templates, supersession guidance, and upstream-first defaults for outside contributions.
- Extended `project-planning` with an evidence-based final milestone overview, a handoff template, and an optional repository activation rule.

### Fixed

- Made the skill installer skip generated Python caches (`__pycache__/`, `*.pyc`, `*.pyo`) when copying and comparing skills, so local caches no longer appear as content differences.

## [0.2.0] - 2026-10-26

### Added

- Added a pre-commit branch-freshness gate to `git-workflow` that verifies remote branch existence, pull-request state when available, and the intended base before staging/committing.
- Added an optional private project-planning skill with reusable plan/status templates, milestone exit gates, behavioral evaluations, and deterministic weighted progress calculation.
- Added a provider-neutral feature-validation skill with evidence-based correctness, architecture, security, maintainability, and test reviews, plus behavioral evaluation scenarios.
- Added opt-in, project-scoped lint and unit-test hooks with provider-neutral definitions, a shared trust-gated dispatcher, and a Claude Code Stop adapter with managed install/uninstall and tests.
- Added deterministic hook discovery, factual `--list-hooks` and `--describe` commands, and a generated hook catalog with stale-content validation.

### Changed

- Standardized `project-planning` status files around a compact done/remaining milestone dashboard followed by synchronized detailed milestone checklists and exit gates.
- Expanded canonical hook definitions with trigger families, explicit failure behavior, AI/network/mutation policies, documentation links, and adapter compatibility metadata.
- Derived installer choices and native event translation from validated definitions instead of a separate hard-coded hook list.

### Fixed

- Preserve shared dispatcher files when uninstalling only one of multiple installed hooks.

## [0.1.0] - 2026-10-14

### Added

- Established a provider-neutral collection of reusable agent skills and specialist agent profiles, with shared principles, safety policy, tool boundaries, evaluations, and a catalog.
- Added skills for agent and skill design, Git workflows, documentation, Rust test-driven development, ASUS keyboard-backlight discovery, Dreamcast hardware and KallistiOS development, multilingual mnemonic evaluation, and release management.
- Added agent profiles for skill architecture, Dreamcast/KallistiOS engineering, and Rust validation.
- Added a standard-library Python installer for selecting and copying complete skills to an explicit destination, with dry runs, conflict detection, safe replacement, and backups.
- Added a Zed adapter that projects the Rust validation profile into a discoverable skill.
- Added structural validation, installer and fixture tests, provider adapter tests, and behavioral evaluation scenarios.
- Added Semantic Versioning and release guidance, the MIT License, and GitHub private vulnerability reporting instructions.

### Changed

- Clarified canonical provider-neutral sources and separated provider-specific integration into adapters.
- Strengthened Git workflow guidance to verify repository-local identities, review exact commit messages, protect primary branches, and prevent shell transformations.
- Expanded continuous integration to run the repository validator and Python unit test suite.

### Fixed

- Reject malformed skill frontmatter, including invalid unquoted YAML scalars and duplicate metadata fields.
- Preserve installed skills safely by refusing symlinks and unexpected filesystem entries and by avoiding overwrite of differing installations without explicit replacement.

[Unreleased]: https://github.com/maishuji/portable-agent-kit/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/maishuji/portable-agent-kit/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/maishuji/portable-agent-kit/releases/tag/v0.2.0
[0.1.0]: https://github.com/maishuji/portable-agent-kit/releases/tag/v0.1.0
