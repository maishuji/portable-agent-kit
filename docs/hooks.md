# Project hooks

Project hooks are optional executable integrations, not Agent Skills. They provide fast local feedback by running deterministic scripts or tools that a target project already uses. They do not replace CI, hosted repository rules, or human review.

For parallel work, the [worktree inventory](worktree-inventory.md) is a standalone
read-only check, not an installed lifecycle hook.

The user-level Claude usage warning (status line plus `UserPromptSubmit`
prompt hook) is not a project hook either: it lives in the Claude adapter and is
configured in the user's settings; see [`adapters/claude/README.md`](../adapters/claude/README.md).

## Architecture

Each hook has one canonical definition under [`hooks/definitions/`](../hooks/definitions/). The definition records its stable name and ID, trigger, failure behavior, execution constraints, documentation, and supported provider adapters. [`scripts/hook_registry.py`](../scripts/hook_registry.py) is the shared discovery and validation layer used by the installer, repository validator, CLI inspection, and generated catalog.

Implementation is split into four layers:

1. **Definition** — provider-neutral facts and safety policies.
2. **Dispatcher** — deterministic behavior, directly invocable without installing a hook.
3. **Adapter and installer** — translation to a provider’s native event and settings format.
4. **CI counterpart** — the authoritative shared check when enforcement is required.

The concise [generated hook catalog](generated/hooks-catalog.md) lists current facts. Human-authored guides explain intent, command selection, trust boundaries, and limitations:

- [Lint hook](hooks/lint.md)
- [Unit-test hook](hooks/unit-tests.md)
- [VCS protection hooks](hooks/vcs-protection.md) (protected branches and no AI attribution)

## Deterministic-first policy

Hooks must use the least expensive reliable mechanism: static data, a standard-library script, or an existing configured project tool. A missing command or unsupported adapter must produce an explicit skip or error; it must never silently fall back to a model or network service.

Canonical definitions declare `ai_policy`, `network`, and `mutation` fields. The current lint and unit-test hooks set AI and network use to `forbidden` and mutation to `none`. Their dispatchers may execute project-controlled commands after explicit trust is granted; those commands can have behavior beyond the dispatcher’s control.

Use the factual CLI without running a project command:

```bash
python3 scripts/install_hooks.py --list-hooks
python3 scripts/install_hooks.py --list-hooks --format json
python3 scripts/install_hooks.py --describe project-lint
```

## Installation

Two providers are supported:

- `claude` installs the agent hooks (lint, unit tests) as project settings entries.
- `git` installs the VCS protection hooks as native Git hooks of one repository; see the [VCS protection guide](hooks/vcs-protection.md).

The Claude project adapter translates the canonical `agent:agent_stop` trigger to a project-scoped `Stop` command hook. Failures are reported as advisory output rather than treated as an authoritative blocking gate.

Preview selected hooks in a trusted target project:

```bash
python3 scripts/install_hooks.py \
  --provider claude \
  --project-root /absolute/path/to/project \
  --hooks all \
  --dry-run
```

After reviewing the selected project commands and generated settings entry, install with an explicit trust acknowledgement:

```bash
python3 scripts/install_hooks.py \
  --provider claude \
  --project-root /absolute/path/to/project \
  --hooks lint unit-tests \
  --trust-project-commands
```

Remove one managed hook without removing the other:

```bash
python3 scripts/install_hooks.py \
  --provider claude \
  --project-root /absolute/path/to/project \
  --hooks unit-tests \
  --uninstall
```

`--hooks all` means every discovered definition that the chosen provider supports; installer choices are not maintained as a separate hard-coded list.

## Ownership and security

For `git`, the installer copies the guard to `<git-common-dir>/portable-agent-kit/`, records hashes in `hooks-manifest.json` there, and writes one small wrapper per Git event in the repository's hooks directory. It refuses Git older than 2.28, a `core.hooksPath` outside the Git directory or relative, a configured hook manager, symlinks, and an existing hook it does not manage, and rolls back a failed install. Nothing is written to the working tree.

For `claude`, the installer copies required scripts to `.claude/hooks/portable-agent-kit/`, records hashes and native entries in a project-local manifest, and preserves unrelated settings. Repeated installation is a no-op. Modified managed files, modified native entries, unmanaged path conflicts, unsafe paths, and unsupported providers are refused instead of overwritten.

Installed hooks capture the interpreter used during installation. Reinstall them if that interpreter moves. The current Claude command projection uses POSIX shell syntax; Windows shell support is not provided. Provider compatibility is recorded in canonical metadata, and an unverified provider version must not be read as a compatibility guarantee.

Hooks execute with the user’s permissions. Task runners, package scripts, test suites, and explicit `.ai-hooks.json` overrides are executable project code. Review the target checkout and dry-run output before opting in. Do not enable these hooks in untrusted repositories.

## Trigger families and enforcement

The schema distinguishes trigger families so different lifecycle contracts are not conflated:

- `agent` for harness lifecycle feedback;
- `vcs` for native version-control events such as `commit-msg`;
- `automation` for CI or hosted gates.

Only agent lifecycle definitions are implemented today. An agent pre-hook can provide early feedback, a native Git hook can provide local developer feedback, and required CI checks or repository rules provide shared enforcement. Local and agent hooks must not claim that a policy is impossible to bypass.

## Adding or changing a hook

Edit the canonical definition and its human guide together. Put deterministic implementations under `hooks/scripts/`; do not duplicate hook names, adapter support, or policy matrices in installer code or authored prose. Then regenerate and verify the factual catalog:

```bash
python3 scripts/generate_hook_catalog.py
python3 scripts/generate_hook_catalog.py --check
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -p 'test_*.py'
```

The generator writes only `docs/generated/hooks-catalog.md`. `--check` and the repository validator compare bytes without rewriting the file. Explanatory guides remain human-authored and must include the canonical hook ID, purpose, non-goals, behavior, security boundary, compatibility limits, and authoritative CI counterpart.
