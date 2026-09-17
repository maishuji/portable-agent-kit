# Agents

This directory is the canonical source for neutral agent profiles.

Each agent should have this shape:

```text
agents/<agent-name>/
├── agent.md
├── examples/      # optional
└── README.md      # optional longer notes
```

Use Markdown with YAML frontmatter for the portable profile. Define the role, boundaries, abstract capabilities, and expected output. Translate the profile into Codex TOML, Copilot Markdown, or Claude Markdown only in the matching adapter.
