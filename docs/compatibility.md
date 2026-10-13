# Compatibility

The canonical source uses portable Markdown, YAML frontmatter, and the `SKILL.md` convention.

| Client | Provider-specific project paths |
|---|---|
| Codex | `.agents/skills/`, `.codex/agents/` |
| GitHub Copilot | `.github/skills/`, `.github/agents/`, `.github/copilot-instructions.md` |
| Claude Code | `.claude/skills/`, `.claude/agents/`, `CLAUDE.md` |
| Zed | `.agents/skills/`; canonical agent profiles are projected as skills rather than registered as native Agent Profiles |

These provider-controlled paths and supported fields can change outside this repository. Verify them before generating an adapter or distributing a release, and record the tested provider/client assumptions in the release notes. See the [versioning and release policy](versioning-and-releases.md) for the project-controlled compatibility contract.
