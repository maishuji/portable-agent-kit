# Claude adapter

Claude Code project agents use `.claude/agents/`, project skills use `.claude/skills/`, and project context can be provided through `CLAUDE.md`.

Agent and skill projection is not yet implemented. The optional project lint and unit-test `Stop` hooks are installed separately via [`scripts/install_hooks.py`](../../scripts/install_hooks.py); see [hook installation and security](../../docs/hooks.md).
