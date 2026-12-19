# Claude adapter

Claude Code project agents use `.claude/agents/`, project skills use `.claude/skills/`, and project context can be provided through `CLAUDE.md`.

Claude Code does not read `.agents/skills/`, even when it runs inside Zed (tested 2026-12-19). Install skills into `.claude/skills/` as well, for example with a second `--destination`; see [Distribution](../../docs/distribution.md#one-install-for-several-clients).

Agent and skill projection is not yet implemented. The optional project lint and unit-test `Stop` hooks are installed separately via [`scripts/install_hooks.py`](../../scripts/install_hooks.py); see [hook installation and security](../../docs/hooks.md).

## Usage warning (status line and prompt hook)

Claude Code exposes subscription usage only to the status line, never to the
agent. Two small scripts in [`usage/`](usage/) bridge that gap:

- [`usage_statusline.py`](usage/usage_statusline.py) shows the model and the
  five-hour and seven-day usage, adds a yellow warning once the five-hour
  window reaches 80% (red from 95%), and saves the five-hour values to
  `~/.cache/portable-agent-kit/claude-usage.json` (`$XDG_CACHE_HOME` honoured).
- [`usage_prompt_hook.py`](usage/usage_prompt_hook.py) runs on
  `UserPromptSubmit`. Below the threshold it prints nothing. At 80% and again at
  95% it adds a short notice to the agent's context, so the agent tells the
  owner and switches to lighter models and smaller scope, as required by
  `shared/policy.md`.

The sequence below shows how the usage figure travels from the status line to
the agent:

```mermaid
sequenceDiagram
    autonumber
    participant C as Claude Code
    participant S as Status line
    participant F as Cache file
    participant H as Prompt hook
    C->>S: Session data with usage
    S-->>C: Status text
    S->>F: Save 5-hour usage
    Note over C: User sends a prompt
    C->>H: Prompt event
    H->>F: Read usage
    alt 80% or more
        H-->>C: Usage notice
    else Below 80%
        H-->>C: Nothing
    end
```

| # | Detail |
| --- | --- |
| 1 | `rate_limits.five_hour` and `seven_day`, sent only to Pro/Max subscribers. |
| 2 | Yellow warning from 80%, red from 95%. |
| 3 | Atomic write to `claude-usage.json`; skipped when unchanged. |
| 6 | Once per session, level (80%, 95%) and window; the agent then tells the owner and uses lighter models. |
| 7 | No output, so no tokens are added. |

Override the threshold with `USAGE_WARN_PERCENT`. Claude Code sends
`rate_limits` only to Pro/Max subscribers, after the first response of a
session; missing values are omitted, never guessed. Only the five-hour window (the
shortest) triggers warnings; the seven-day figure is shown for information.
The cache is shared by every Claude Code session of the local user, so with
several Claude accounts or `CLAUDE_CONFIG_DIR` profiles, one account's usage
can trigger the notice in another's sessions.

Parallel sessions are safe: the cache is written atomically (temporary file and
rename), and each session keeps its own "already warned" marker, so every
session's agent is told once per level and window. Usage only grows inside a
window, so a cached value remains a valid lower bound until its reset time and
is ignored afterwards. Both scripts exit silently on any error and never block
the UI or a prompt. The hook runs on every prompt rather than every N prompts:
a shared counter would need racy state and could delay the warning, while the
check itself costs one small file read.

These are user-level Claude settings, not project hooks, so they are configured
directly rather than through `scripts/install_hooks.py`. In
`~/.claude/settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 /path/to/portable-agent-kit/adapters/claude/usage/usage_statusline.py"
  },
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 /path/to/portable-agent-kit/adapters/claude/usage/usage_prompt_hook.py",
            "timeout": 5
          }
        ]
      }
    ]
  }
}
```
