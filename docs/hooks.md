# Project hooks

Hooks are **optional executable integrations**, not Agent Skills. Canonical definitions in `hooks/definitions/` describe intent (`scope`, `event`, `action`, timeout) using an internal JSON schema, not an Agent Skills standard. Provider adapters must translate events and payloads; unsupported events must fail clearly, not silently degrade. `hooks/scripts/` holds portable implementations. `scripts/install_hooks.py` installs only explicitly selected hooks; skill installation remains independent in `scripts/install_skills.py`.

## Lint hook

The first adapter translates `agent_stop` to Claude Code's project-scoped `Stop` command hook in `.claude/settings.json`. This is a **post-task report**, not a guaranteed blocking quality gate: do not rely on it to prevent an agent from stopping or to replace CI. It ignores stdin payloads and does not retrigger the agent. The adapter converts a failing lint process into a printed warning and successful native hook status to avoid Claude Code's special exit-2 stop-hook continuation behavior. Only Claude Code's POSIX-shell command integration is supported; Zed, Codex, and Copilot are explicitly unsupported. Verify your installed Claude Code version supports project `Stop` command hooks before enabling it.

Preview and install in a **trusted** target project:

```bash
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks lint --dry-run
python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks lint --trust-project-commands
```

The installer copies the dispatcher into `.claude/hooks/portable-agent-kit/` and adds one managed `Stop` entry; no reference to this source checkout remains. It records the entry and script hash in a local manifest. Repeated installs are no-ops. Different installed versions or local edits are refused (no implicit replacement). Uninstall with `python3 scripts/install_hooks.py --provider claude --project-root /absolute/path/to/project --hooks lint --uninstall`; only the recorded entry and matching files are removed. Review `.claude/settings.json` and the proposed command before installing, and commit these project files only if the project intends to share the hook with collaborators. The interpreter path is captured from the installing Python; reinstall if that Python moves. Windows shell support is not provided by this adapter.

Run the dispatcher directly before installing:

```bash
python3 hooks/scripts/lint_dispatcher.py --project-root /absolute/path/to/project --dry-run
python3 hooks/scripts/lint_dispatcher.py --project-root /absolute/path/to/project --allow-project-commands
```

The dispatcher chooses **one** command, in order: `.ai-hooks.json` explicit `lint.command` argv (optional integer `timeout` 1–120 seconds); literal `lint` targets in `justfile`, `Taskfile.yml`/`.yaml`, then `Makefile`; `package.json` `scripts.lint` with `packageManager`/lockfile selection; explicit Ruff config (`ruff.toml`, `.ruff.toml`, or `[tool.ruff]` in `pyproject.toml`). For Ruff, `uv.lock` plus installed `uv` selects `uv run --no-sync ruff check .`; otherwise it uses installed `ruff` or reports it missing. A language manifest alone is not evidence of lint policy. If there is no confident match it skips successfully. Task files with indirect/includes or unusual syntax may not be detected: add a simple top-level lint target or explicit override. JS dependencies must already be installed; no packages are installed by this hook. The dispatcher uses the project root as cwd, argument arrays without shell interpolation and a bounded timeout; project task runners and package scripts can themselves execute arbitrary code.

`--dry-run` prints the selected command without running it. Execution requires `--allow-project-commands`; hook installation requires `--trust-project-commands`. Both are explicit acknowledgments that project-controlled code can run automatically, not security sandboxes. Do not enable hooks in an untrusted checkout. The dispatcher returns the lint process exit status, `0` on skip, and `2` for invalid configuration, missing executables, timeouts or lack of trust. The Claude adapter prints lint failures rather than returning a nonzero Stop hook status. Run the lint command in CI as the actual enforcement mechanism.

## Extending adapters

For each provider, verify its supported event, scope, native settings format, failure semantics, timeout and shell behavior against the provider version. Keep provider-specific projection and ownership tracking separate from canonical definitions and dispatchers. Test dry-run, conflicts, repeated installs, and cleanup without removing unrelated user settings. Never infer project trust from the presence of a configuration file.
