# Skills

This directory is the canonical source for portable skills.

For readable architecture and interaction diagrams, use [mermaid-diagrams](mermaid-diagrams/SKILL.md). It covers narrow layouts, width budgets measured from the render, C4-style flowcharts, sequence diagrams, data models, cycles, and renderer-specific validation.

Each skill should have this shape:

```text
skills/<skill-name>/
├── SKILL.md
├── references/     # optional
├── scripts/        # optional
└── assets/         # optional
```

`SKILL.md` must begin with YAML frontmatter containing `name` and `description`. Keep the description specific enough for an agent to decide when the skill applies. Keep provider-specific discovery metadata in `adapters/`.
