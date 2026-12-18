# Adapters

Adapters are optional provider-specific projections of the neutral source in
`skills/` and `agents/`. They package, project or configure; they never become a
second source of truth.

| Adapter | Status | What it provides |
| --- | --- | --- |
| [Claude Code](claude/README.md) | Implemented | Project lint and unit-test `Stop` hooks (through `scripts/install_hooks.py`), and a usage-warning status line and prompt hook. Agent and skill projection is not implemented; install skills with `scripts/install_skills.py`. |
| [Codex](codex/README.md) | Implemented | `build_plugin.py` packages canonical skills as a skills-only Agent Plugin; documents the usage-limit footer. |
| [Zed](zed/README.md) | Implemented | `install_agent.py` projects an agent profile into a project skill. |
| [GitHub Copilot](copilot/README.md) | Not implemented | Target paths only. |

Do not hand-edit generated adapter output without documenting the divergence.
Each adapter's tests live in `tests/` (for example `test_zed_adapter.py`,
`test_codex_plugin_builder.py`, `test_claude_usage.py`).
