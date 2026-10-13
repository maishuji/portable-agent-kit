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

## Shared terminology and policy

Use the shared files consistently:

- `shared/principles.md` is for high-level values and decision principles.
- `shared/policy.md` is for mandatory behavior rules that apply across agents
  and skills.
- `shared/tool-boundaries.md` is for abstract capabilities and permission
  boundaries.

Agents must follow `shared/policy.md`. In particular, agents must obtain
explicit confirmation immediately before performing an external write such as
`git push`, publishing a change, or sending a message.

## Releases and compatibility

Follow [`docs/versioning-and-releases.md`](docs/versioning-and-releases.md) when a change affects a public skill, agent, policy, installer, adapter contract, or validation interface. Classify the actual compatibility impact and add notable consumer-facing changes to `CHANGELOG.md`; commit labels alone do not determine the Semantic Versioning bump.

Release preparation, local tags, commits, and external publication are separate actions. The `release-management` skill can prepare a publication handoff but does not push tags, create remote releases, upload assets, or publish packages.

## Checks

Run the following before opening a pull request:

```bash
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -p 'test_*.py'
```

Keep generated adapter files synchronized with their neutral source. Run or review affected behavioral scenarios under `evals/`; the commands above do not execute them. Do not commit API keys, tokens, private data, or unreviewed external prompt content.
