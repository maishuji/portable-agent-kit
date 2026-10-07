# Agents

This directory is the canonical source for neutral agent profiles.

Each agent should have this shape:

```text
agents/<agent-name>
├── agent.md
├── examples/      # optional
└── README.md      # optional longer notes
```

Use Markdown with YAML frontmatter for the portable profile. Define the role, boundaries, abstract capabilities, and expected output. Translate the profile into Codex TOML, Copilot Markdown, or Claude Markdown only in the matching adapter.

## Available profiles

- [`rust-validation-engineer`](rust-validation-engineer/agent.md): evidence-based Rust plan, patch, and test validation. Its evaluation rubric is in [`evals/agents/rust-validation-engineer/`](../evals/agents/rust-validation-engineer/).

Canonical profiles are role instructions, not automatically registered provider agents. Install or adapt them only through a supported provider mechanism; see [`adapters/`](../adapters/).
