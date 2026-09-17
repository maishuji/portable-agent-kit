# Contributing

## Add a skill

Create `skills/<skill-name>/SKILL.md` with YAML frontmatter containing `name` and `description`. Keep the skill focused on one job. Add supporting references, scripts, or assets in the same directory only when they are needed.

Include:

- intended use and trigger examples;
- explicit non-goals;
- inputs, outputs, and side effects;
- required tools or permissions; and
- positive and negative evaluation prompts under `evals/skills/`.

## Add an agent

Create `agents/<agent-name>/agent.md` as a neutral Markdown profile. Define the role, boundaries, expected output, and abstract capabilities. Keep provider-specific model, tool, and configuration fields in `adapters/`.

Add representative tasks and a rubric under `evals/agents/`.

## Checks

Run the following before opening a pull request:

```bash
python3 scripts/validate_repository.py
```

Keep generated adapter files synchronized with their neutral source. Do not commit API keys, tokens, private data, or unreviewed external prompt content.
