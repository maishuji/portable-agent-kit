# Architecture

This page explains how the kit is organised, how its content reaches agent
clients, and how the shared policy shapes a typical change. It is for
contributors and for anyone deciding how to install the kit.

## Source and checks

Everything starts from one provider-neutral source. Contributors edit skills and
agent profiles; the shared policy binds both; two separate layers check them.

```mermaid
flowchart TB
    contributor["Contributor"]

    subgraph kit["Kit repository"]
        direction TB
        policy["Shared policy"]
        content["Skills and agents"]
        checks["Validator and tests"]
        evals["Behavioral evals"]
    end

    contributor -->|edits| content
    policy -->|binds| content
    checks -->|check structure| content
    evals -->|describe behavior| content
```

| Element | Location | Role |
| --- | --- | --- |
| Skills and agents | `skills/*/SKILL.md`, `agents/*/agent.md` | Canonical, provider-neutral workflows and role profiles. |
| Shared policy | `shared/` | `policy.md` holds mandatory rules (external-write approval, commit format, sub-agent model selection, usage awareness); `principles.md` and `tool-boundaries.md` hold values and capability names. |
| Validator and tests | `scripts/validate_repository.py`, `tests/` | Fast structural checks and unit tests for scripts and adapters. Run in CI. |
| Behavioral evals | `evals/` | Prompts, scenarios and rubrics that describe expected agent behavior. They are not run automatically. |

The structural validator proves that files and metadata are consistent. It does
not run agents or grade their answers; that is the job of the behavioral
evaluations.

## Delivery to agent clients

The canonical source is never edited inside a client. Delivery tools copy,
link, package or project it into the place a client expects.

```mermaid
flowchart TB
    content["Skills and agents"]

    subgraph tools["Delivery tools"]
        direction TB
        installer["Skill installer"]
        adapters["Provider adapters"]
        hooks["Hook installer"]
    end

    clients["Agent clients"]

    content -->|source| installer
    content -->|source| adapters
    installer -->|copy or link| clients
    adapters -->|package or project| clients
    hooks -->|project hooks| clients
```

| Element | Location | What it does |
| --- | --- | --- |
| Skill installer | `scripts/install_skills.py` | Copies complete skill directories, or links them with `--link`, into any skills directory you choose. See [distribution](distribution.md). |
| Provider adapters | `adapters/` | Codex skills-only plugin builder, Zed agent-as-skill installer, and the Claude Code usage warning. See [adapters](../adapters/README.md). |
| Hook installer | `scripts/install_hooks.py`, `hooks/` | Installs opt-in, project-scoped lint and unit-test hooks for Claude Code. See [hooks](hooks.md). |
| Agent clients | outside the kit | Claude Code, Codex and Zed are documented targets; paths are listed in [compatibility](compatibility.md). A Copilot adapter is not implemented yet. |

## How the policy shapes a change

Skills such as `git-workflow` and `spec-to-delivery` apply the shared policy to
everyday work. The sequence below shows the main gates for a reviewed pull
request: work stays on a feature branch, every external write needs the owner's
confirmation, review is done by a separate agent on the exact head, and the
merge uses rebase-and-merge only.

```mermaid
sequenceDiagram
    autonumber
    participant O as Owner
    participant A as Agent
    participant R as Reviewer agent
    participant H as Git host
    O->>A: Request a change
    Note over A: Branch, commit, test
    A->>O: Ask to push and open PR
    O-->>A: Confirm
    A->>H: Push and open PR
    A->>R: Review the pinned head
    R-->>A: Findings
    A->>O: Ask to merge, checks green
    O-->>A: Confirm
    A->>H: Rebase and merge
```

| # | Detail |
| --- | --- |
| Note | Work happens on a feature branch, never on `main` or `dev`, except the first commit of a brand-new repository. |
| 2–4 | Each external write (push, PR, merge) is confirmed immediately before it runs. |
| 5–6 | The reviewer gets the exact head and base SHAs. New commits make the review stale and need a new one. |
| 7–9 | Merge only with passing checks and an unchanged base; never a merge commit or squash. |

When the parent agent delegates, as with the reviewer here, it picks the model
tier by complexity and cost: lighter tiers for routine work, the most capable
tier for quality-critical work such as independent reviews.

## Related pages

- [Catalog](catalog.md) of every skill and agent.
- [Shared policy](../shared/policy.md) for the full mandatory rules, with
  [principles](../shared/principles.md) and
  [tool boundaries](../shared/tool-boundaries.md).
- [Versioning and releases](versioning-and-releases.md) for the compatibility contract.
