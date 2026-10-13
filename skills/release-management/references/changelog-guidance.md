# Changelog guidance

Use this guide with the release workflow in [`../SKILL.md`](../SKILL.md). A changelog is a curated record of notable user-facing differences between releases, not a copy of Git history.

## Choose the changelog shape

| Repository shape | Policy |
| --- | --- |
| One repository released as one coherent unit | Keep one root `CHANGELOG.md`. |
| Independently versioned packages with distinct consumers | Keep per-package changelogs, or use an established release-intent tool that generates equivalent package histories. Do not also maintain a conflicting root release history. |
| Public library, CLI, plugin, reusable automation, or externally consumed API | Keep a curated changelog at the applicable release-unit level. |
| Continuously deployed internal application with no consumer-selected versions | A changelog may be omitted when deployment notes and migration notices already reach the same users and remain discoverable. |
| Prototype with no releases or users | A formal changelog may wait; begin recording breaking changes once others consume snapshots. |

Do not create one changelog per component when all components ship in lockstep. Record the chosen release units before choosing the changelog layout.

## Curation policy

Follow a concise [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)-style policy:

- Keep `Unreleased` at the top and newest releases first.
- Use only non-empty `Added`, `Changed`, `Deprecated`, `Removed`, `Fixed`, and `Security` sections.
- Describe user impact, required action, and migration in plain language.
- Include only notable consumer-facing changes; omit routine refactors, tests, formatting, and dependency churn unless they change supported behavior or security.
- Mark breaking changes explicitly, including incompatible changes during initial `0.y.z` development.
- Date releases with `YYYY-MM-DD` and add comparison links when the repository host supports them.
- Mark a withdrawn version as `[YANKED]`; do not erase its history or reuse its version.
- Derive release notes from the reviewed version section. Provider-generated contributor or change metadata may supplement it only after review.
- For a first changelog, reconstruct notable changes only; never paste the entire commit log.

Commit labels, pull requests, and generated summaries are evidence, not authoritative release notes. Review them against the actual compatibility surface and diff.

## Template

Remove empty categories rather than preserving placeholder headings.

```markdown
# Changelog

All notable changes to this project are documented in this file.

The format is based on Keep a Changelog, and this project adheres to
Semantic Versioning.

## [Unreleased]

### Added

- Describe a new consumer-visible capability.

### Changed

- **Breaking:** Describe the impact and link to migration instructions.

## [1.2.3] - YYYY-MM-DD

### Fixed

- Describe the corrected behavior and who was affected.

### Security

- Describe the safe-to-disclose impact and link to the advisory when available.

## [1.2.2] - YYYY-MM-DD [YANKED]

- Explain why the release was withdrawn and which version replaces it.

[Unreleased]: REPOSITORY_COMPARE_URL/v1.2.3...HEAD
[1.2.3]: REPOSITORY_COMPARE_URL/v1.2.2...v1.2.3
[1.2.2]: RELEASE_URL/v1.2.2
```

Before release, move reviewed entries from `Unreleased` into `## [X.Y.Z] - YYYY-MM-DD`, add a fresh empty `Unreleased` section, update comparison links, and confirm the changelog version agrees with the canonical version source and intended tag.

## Conventions

- [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/)
- [Semantic Versioning 2.0.0](https://semver.org/)
- [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/)
