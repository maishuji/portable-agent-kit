# Agent-agnostic skills and agents

A portable collection of reusable agent skills and specialist agent profiles.

## Layout

- [`skills/`](skills/) contains the canonical `SKILL.md` workflows.
- [`agents/`](agents/) contains neutral Markdown agent profiles.
- [`shared/`](shared/) contains principles, boundaries, and references shared by both.
- [`adapters/`](adapters/) contains optional Codex, Copilot, and Claude projections.
- [`evals/`](evals/) contains prompts, tasks, and rubrics for behavior checks.
- [`docs/catalog.md`](docs/catalog.md) indexes the collection.

The canonical content is provider-neutral. Client-specific discovery files should be generated or copied through an adapter and should not become a second source of truth.

## Status

This repository is an initial scaffold. Add a skill or agent only after defining its purpose, boundaries, examples, and evaluation criteria.

## Validation

Run:

```bash
python3 scripts/validate_repository.py
```

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Before publishing, choose and add an appropriate open-source license.
