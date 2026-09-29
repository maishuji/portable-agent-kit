# Catalog

## Agents

### `agent-skill-architect`

Designs and refactors provider-neutral agents and skills for lower context cost
without weakening behavior, policy, permissions, or evaluations.

- **Use when:** creating, reviewing, compressing, or restructuring an agent or skill.
- **Do not use when:** implementing ordinary application code or making provider-specific adapter changes.
- **Required capabilities:** `read-only` and bounded `code-execution`; `file-editing` only with explicit authorization.
- **Source:** [`agents/agent-skill-architect/`](../agents/agent-skill-architect/)
- **Evaluation:** representative positive, negative, and edge-case tasks with a 14-point rubric.

When adding an asset, include:

- name and one-sentence purpose;
- when it should be used;
- when it should not be used;
- required tools or permissions;
- links to its source directory; and
- evaluation status.
