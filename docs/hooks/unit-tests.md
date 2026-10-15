# Unit-test hook

## Purpose

The `project-unit-tests` hook runs one existing project test command after an agent task. It is intended for trusted projects with an explicit test task or strong evidence of a standard test runner. It does not install dependencies or create a test policy for the project.

Do not use it as the only merge gate, in an untrusted checkout, or when the selected task is interactive, mutating, network-dependent, or too expensive for task-completion feedback.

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

1. `.ai-hooks.json` `unit_tests.command` argument array, with optional timeout;
2. a literal `test` target in `justfile`, `Taskfile.yml`, `Taskfile.yaml`, or `Makefile`;
3. `package.json` `scripts.test`, using package-manager metadata or lockfiles;
4. explicit pytest configuration, using `uv run --no-sync pytest` when an existing `uv.lock` and executable support it;
5. `cargo test` for a root `Cargo.toml`;
6. `go test ./...` for a root `go.mod`.

A bare Python `pyproject.toml` does not trigger pytest. The hook does not guess multiple test subsets; a project `test` task may include integration tests. No confident match produces a successful skip. The dispatcher does not install dependencies, use shell interpolation, or call a model.

## Preview and direct invocation

```bash
python3 hooks/scripts/unit_test_dispatcher.py --project-root /absolute/path/to/project --dry-run
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks unit-tests --dry-run
```

After reviewing the selected project command, installation requires an explicit trust acknowledgement:

```bash
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks unit-tests --trust-project-commands
```

Remove only the managed unit-test hook with:

```bash
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks unit-tests --uninstall
```

## Inputs, outputs, and failures

The shared dispatcher accepts `--project-root`, `--dry-run`, and `--allow-project-commands`. It logs the evidence, argv, working directory, and timeout. It returns the selected command’s status, `0` for a clean skip, and `2` for malformed configuration, missing tools, timeout, invalid root, or missing trust acknowledgement.

The installer can install `lint`, `unit-tests`, or `all`. Each hook has independent ownership records, so uninstalling unit tests preserves lint and unrelated user settings.

## Compatibility and security

Only the Claude project adapter is currently supported. Its provider version remains unverified, and Windows shell behavior is not yet supported by this adapter. Claude project hooks execute with the user’s permissions and can run arbitrary project code. Inspect the dry-run output and target project before enabling the hook.

Run the relevant test matrix as required CI checks when tests must block integration.
