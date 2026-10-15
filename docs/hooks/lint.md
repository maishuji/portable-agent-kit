# Lint hook

## Purpose

The `project-lint` hook runs one lint command that the target project has already configured. It provides fast advisory feedback after an agent task without imposing a language, linter, dependency, or new target-project configuration.

Use it for trusted projects that already expose an explicit lint task or linter configuration. Do not use it as the only merge gate, in an untrusted checkout, or when lint requires an interactive or mutating command.

## Trigger and enforcement

The canonical trigger is `agent:agent_stop`. The Claude adapter translates it to a project-scoped `Stop` hook and reports failures without preventing the agent from stopping. CI remains the authoritative enforcement point.

The hook is deterministic and declares:

- AI policy: `forbidden`;
- network policy: `forbidden` by the dispatcher;
- mutation policy: `none`;
- failure policy: `report`.

A selected project command may have behavior beyond the dispatcher’s control. Review it before installation.

## Command selection

The dispatcher selects exactly one command in this order:

1. `.ai-hooks.json` `lint.command` argument array, with optional timeout;
2. a literal `lint` target in `justfile`, `Taskfile.yml`, `Taskfile.yaml`, or `Makefile`;
3. `package.json` `scripts.lint`, using package-manager metadata or lockfiles;
4. explicit Ruff configuration in `ruff.toml`, `.ruff.toml`, or `pyproject.toml`.

A language manifest by itself is not lint policy. No confident match produces a successful skip. The dispatcher does not install dependencies, combine guessed linters, use shell interpolation, call a model, or format files.

## Preview and direct invocation

```bash
python3 hooks/scripts/lint_dispatcher.py --project-root /absolute/path/to/project --dry-run
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks lint --dry-run
```

After reviewing the selected project command, installation requires an explicit trust acknowledgement:

```bash
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks lint --trust-project-commands
```

Remove only the managed lint hook with:

```bash
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks lint --uninstall
```

## Inputs, outputs, and failures

The dispatcher accepts `--project-root`, `--dry-run`, and `--allow-project-commands`. It logs the evidence, argv, working directory, and timeout. It returns the selected command’s status, `0` for a clean skip, and `2` for malformed configuration, missing tools, timeout, invalid root, or missing trust acknowledgement.

The installer copies scripts to a stable project-local path and tracks owned entries and hashes. Repeated installation is a no-op. It refuses modified or unmanaged files rather than overwriting them.

## Compatibility and security

Only the Claude project adapter is currently supported. Its provider version remains unverified, and Windows shell behavior is not yet supported by this adapter. Claude project hooks execute with the user’s permissions and can run arbitrary project code. Inspect the dry-run output and target project before enabling the hook.

Run the equivalent lint task as a required CI check when lint must block integration.
