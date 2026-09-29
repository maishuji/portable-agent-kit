# Authoring agents

Create one directory per agent under `agents/` with a neutral `agent.md` profile. Keep the profile focused on role, boundaries, capabilities, and output. Put model names, provider tools, MCP configuration, and sandbox settings in adapters.

Prefer narrow, read-only agents for the first version. Add write access only when the task requires it and the evaluation covers the resulting side effects.

All agents must follow [`shared/policy.md`](../shared/policy.md). Treat external writes as approval-gated actions: prepare the change, show the target and identity, and ask for explicit confirmation immediately before performing the write.
