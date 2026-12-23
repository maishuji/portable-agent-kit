# Documentation

Start with the [project README](../README.md) for installation and first use.
These pages go deeper.

## Suggested reading paths

- **Use the kit:** [catalog](catalog.md) → [distribution](distribution.md) →
  [compatibility](compatibility.md) → [adapters](../adapters/README.md).
- **Contribute:** [architecture](architecture.md) →
  [authoring skills](authoring-skills.md) and
  [authoring agents](authoring-agents.md) →
  [contributing guide](../CONTRIBUTING.md).
- **Maintain or release:** [hooks](hooks.md) →
  [versioning and releases](versioning-and-releases.md) →
  [changelog](../CHANGELOG.md).

## All pages

| Page | Purpose |
| --- | --- |
| [Architecture](architecture.md) | How the source, checks, delivery tools and policy fit together, with diagrams. |
| [Catalog](catalog.md) | Every skill and agent, with when to use it, capabilities and evaluations. |
| [Distribution](distribution.md) | Installing skills by copy or link, and the Zed example. |
| [Compatibility](compatibility.md) | Client-specific discovery paths. |
| [Hooks](hooks.md) | Opt-in project hooks: architecture, installation and security. |
| [Design: Git protection hooks](design/vcs-protection-hooks.md) | Proposed Git hooks that refuse commits on `main`/`dev` and AI attribution. |
| [Generated hook catalog](generated/hooks-catalog.md) | Facts generated from the hook definitions; do not edit by hand. |
| [Worktree inventory](worktree-inventory.md) | Read-only check of parallel worktrees. |
| [Authoring skills](authoring-skills.md) | How to write a new skill. |
| [Authoring agents](authoring-agents.md) | How to write a new agent profile. |
| [Versioning and releases](versioning-and-releases.md) | Compatibility contract, Semantic Versioning and release policy. |

Provider-specific instructions live with each adapter:
[Claude Code](../adapters/claude/README.md),
[Codex](../adapters/codex/README.md), [Zed](../adapters/zed/README.md) and
[Copilot](../adapters/copilot/README.md) (not implemented yet).
