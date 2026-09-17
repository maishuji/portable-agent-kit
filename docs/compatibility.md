# Compatibility

The canonical source uses portable Markdown, YAML frontmatter, and the `SKILL.md` convention.

| Client | Provider-specific project paths |
|---|---|
| Codex | `.agents/skills/`, `.codex/agents/` |
| GitHub Copilot | `.github/skills/`, `.github/agents/`, `.github/copilot-instructions.md` |
| Claude Code | `.claude/skills/`, `.claude/agents/`, `CLAUDE.md` |

These paths and supported fields can change. Verify them before generating an adapter or distributing a release.
