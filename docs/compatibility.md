# Compatibility

The canonical source uses portable Markdown, YAML frontmatter, and the `SKILL.md` convention.

| Client | Provider-specific project paths |
|---|---|
| Codex | `.agents/skills/` (also reads `.codex/skills/`, tested), `.codex/agents/` |
| GitHub Copilot | `.github/skills/`, `.github/agents/`, `.github/copilot-instructions.md` |
| Claude Code | `.claude/skills/`, `.claude/agents/`, `CLAUDE.md` |
| Zed | `.agents/skills/`; canonical agent profiles are projected as skills rather than registered as native Agent Profiles |

## Tested skill discovery

| Date | Client | Result |
|---|---|---|
| 2026-12-19 | Claude Code 2.1.347 (the binary Zed's ACP registry runs, used headless) | In a repository with one probe skill in each of `.agents/skills/`, `.claude/skills/` and `.codex/skills/`, only the `.claude/skills/` probe was available. Claude Code does **not** read `.agents/skills/`, including when it runs inside Zed. |
| 2026-12-19 | Codex CLI 0.173.0 (`codex exec`, same repository) | The `.agents/skills/` and `.codex/skills/` probes were available (descriptions quoted verbatim); the `.claude/skills/` probe was not. |

Install skills used by Claude Code into `.claude/skills/` too; see
[Distribution](distribution.md#one-install-for-several-clients). Codex reads
`.agents/skills/`, so installing into `.agents/skills/` and `.claude/skills/`
covers both. Zed's own agent and the user-level folders are not tested yet.

These provider-controlled paths and supported fields can change outside this repository. Verify them before generating an adapter or distributing a release, and record the tested provider/client assumptions in the release notes. See the [versioning and release policy](versioning-and-releases.md) for the project-controlled compatibility contract.
