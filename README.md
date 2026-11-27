# Agent-agnostic skills and agents

A portable collection of reusable agent skills and specialist agent profiles.

## How the pieces connect

```mermaid
flowchart TB
    contributor([Contributor])

    subgraph canonical["Canonical, provider-neutral source"]
        direction LR
        agents["Agent profiles<br/>agents/*/agent.md"]
        skills["Skills<br/>skills/*/SKILL.md"]
        shared["Shared guidance"]
        principles["principles.md<br/>values"]
        policy["policy.md<br/>mandatory rules"]
        boundaries["tool-boundaries.md<br/>capabilities"]

        shared --> principles
        shared --> policy
        shared --> boundaries
    end

    contributor --> canonical
    policy ==>|must follow| agents
    policy ==>|must follow| skills
    principles -.-> agents
    boundaries -.-> agents
    boundaries -.-> skills

    agents --> adapters["Provider adapters<br/>adapters/"]
    skills --> adapters
    policy ==>|preserve rules| adapters
    adapters --> providers["Codex • Claude • Copilot"]

    agents --> agent_evals["Agent evaluations<br/>evals/agents/"]
    skills --> skill_evals["Skill evaluations<br/>evals/skills/"]
    agent_evals --> behavior["Behavioral evaluations<br/>prompts + rubrics"]
    skill_evals --> behavior

    validator["Structural validator<br/>scripts/validate_repository.py"] --> structure["Required files<br/>frontmatter + names"]
    docs["Documentation<br/>docs/ + README + CONTRIBUTING"] -.-> contributor
    behavior --> confidence["Evidence for review"]
    structure --> confidence

    classDef source fill:#e8f1ff,stroke:#3973c6,stroke-width:1.5px,color:#102a43
    classDef shared fill:#fff3cd,stroke:#b7791f,stroke-width:1.5px,color:#5f370e
    classDef policy fill:#ffe0b2,stroke:#c05621,stroke-width:3px,color:#431407
    classDef delivery fill:#e7f6ec,stroke:#2f855a,stroke-width:1.5px,color:#1c4532
    classDef checks fill:#f1e8ff,stroke:#805ad5,stroke-width:1.5px,color:#322659
    classDef docs fill:#edf2f7,stroke:#718096,stroke-width:1.5px,color:#2d3748

    class agents,skills source
    class shared,principles,boundaries shared
    class policy policy
    class adapters,providers delivery
    class agent_evals,skill_evals,behavior,validator,structure,confidence checks
    class contributor,docs docs
```

The thick arrows show where the shared policy is mandatory: agent profiles, skills, and provider adapters must preserve those rules.

### Validation at a glance

| Layer | Source | Purpose | Runs with `validate_repository.py`? |
| --- | --- | --- | --- |
| Structural | `scripts/validate_repository.py` | Checks required agent and skill entry files, frontmatter, naming format, and duplicate names. | Yes |
| Behavioral | `evals/agents/`, `evals/skills/` | Checks how agents and skills behave using prompts, tasks, expected outputs, permissions, and rubrics. | No |

The repository validator is a fast structural integrity gate. It does not run agents, execute evaluation prompts, assess response quality, validate provider adapters, or publish changes. Behavioral evaluations are a separate layer and may be slower or require paid model runs.

## Layout

- [`skills/`](skills/) contains the canonical `SKILL.md` workflows.
- [`agents/`](agents/) contains neutral Markdown agent profiles.
- [`shared/`](shared/) contains principles, mandatory policies, boundaries, and references shared by both.
- [`adapters/`](adapters/) contains optional provider-specific integrations, including [Codex skill-plugin packaging](adapters/codex/README.md) and [Zed](adapters/zed/README.md).
- [`hooks/`](hooks/) contains canonical opt-in hook definitions and deterministic dispatchers; [hook architecture, setup, and security](docs/hooks.md) links to the human guides and [generated factual catalog](docs/generated/hooks-catalog.md).
- [`evals/`](evals/) contains prompts, tasks, and rubrics for behavior checks.
- [`docs/catalog.md`](docs/catalog.md) indexes the collection.
- [`docs/versioning-and-releases.md`](docs/versioning-and-releases.md) defines the compatibility, Semantic Versioning, changelog, and release policy.

The canonical content is provider-neutral. Client-specific discovery files should be generated or copied through an adapter and should not become a second source of truth.

## Status

The collection includes reusable skills and the `rust-validation-engineer` profile. Add an asset only after defining its purpose, boundaries, examples, and evaluation criteria. Canonical profiles are not automatically registered as named agents; see the relevant provider adapter.

## Shared guidance

- [`shared/principles.md`](shared/principles.md) contains high-level values and decision principles.
- [`shared/policy.md`](shared/policy.md) contains mandatory cross-agent behavior rules, including approval before external writes.
- [`shared/tool-boundaries.md`](shared/tool-boundaries.md) defines abstract capabilities and permission boundaries.

## Validation

Run the structural validator and unit suite with:

```bash
python3 scripts/generate_hook_catalog.py --check
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -p 'test_*.py'
```

For behavioral checks, add or run the relevant tasks and rubrics under [`evals/`](evals/); they are intentionally separate from the structural script and unit suite.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). The project is available under the [MIT License](LICENSE). Report vulnerabilities through the private process in [`SECURITY.md`](SECURITY.md).
