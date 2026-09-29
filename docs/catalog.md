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

## Dreamcast/KOS agent

### `dreamcast-kos-engineer`

Coordinates KallistiOS development across KOS core APIs, the cross-toolchain,
kos-ports, dcload host tools, remote debugging, and Dreamcast hardware.

- **Use when:** building, deploying, debugging, or reasoning about Dreamcast software with KOS.
- **Do not use when:** working on unrelated Sega SDKs, ordinary desktop code, or provider adapter configuration.
- **Required capabilities:** `read-only`, `web-research`, and bounded `code-execution`; `file-editing` only with explicit authorization.
- **Source:** [`agents/dreamcast-kos-engineer/`](../agents/dreamcast-kos-engineer/)
- **Evaluation:** cross-workflow, version-drift, safety, and hardware-verification tasks.

## Dreamcast/KOS skills

- [`kos-build-environment/`](../skills/kos-build-environment/) — KOS toolchains, `environ.sh`, Makefiles, and build failures. Evaluation: [`evals/skills/kos-build-environment/`](../evals/skills/kos-build-environment/).
- [`kos-ports-integration/`](../skills/kos-ports-integration/) — kos-ports dependencies, compatibility, linking, and licensing. Evaluation: [`evals/skills/kos-ports-integration/`](../evals/skills/kos-ports-integration/).
- [`kos-deploy-debug/`](../skills/kos-deploy-debug/) — dcload IP/serial, `dc-tool`, PC I/O, exceptions, and GDB-over-dcload. Evaluation: [`evals/skills/kos-deploy-debug/`](../evals/skills/kos-deploy-debug/).
- [`dreamcast-hardware/`](../skills/dreamcast-hardware/) — SH-4, PowerVR, AICA, Maple, VMU, storage, networking, and video analysis. Evaluation: [`evals/skills/dreamcast-hardware/`](../evals/skills/dreamcast-hardware/).

When adding an asset, include:

- name and one-sentence purpose;
- when it should be used;
- when it should not be used;
- required tools or permissions;
- links to its source directory; and
- evaluation status.
