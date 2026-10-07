# Zed adapter

Zed's native Agent Profiles configure a thread's model and available tools. They do not import a provider-neutral Markdown agent profile as a named role prompt. Copying a canonical `agents/<name>/agent.md` into Zed therefore does not register that role as an agent.

## Install the Rust validation role for Zed Agent

Run this from the `portable-agent-kit` root if your target project is a sibling directory named `rust-cli-tool`; otherwise change the destination:

```sh
python3 adapters/zed/install_agent.py --agent rust-validation-engineer --destination ../rust-cli-tool/.agents/skills --dry-run
python3 adapters/zed/install_agent.py --agent rust-validation-engineer --destination ../rust-cli-tool/.agents/skills
```

The adapter projects the canonical [`agent.md`](../../agents/rust-validation-engineer/agent.md) into `rust-validation-engineer/SKILL.md` and bundles a copy of [`shared/policy.md`](../../shared/policy.md). It does not modify the canonical source or assume any project path in the script. Re-running with unchanged content is a no-op. Differing local copies are refused; inspect them before using `--replace`, which saves a timestamped backup via the shared skill installer. The generated copy is not automatically updated when the source changes; rerun the installer.

In a trusted `rust-cli-tool` worktree, open a Zed Agent thread and invoke `/rust-validation-engineer` (or mention `@rust-validation-engineer`). Then ask it to validate `docs/zephyrus-duo-plan.md` against the repository, without hardware writes. Select a read-only Zed Agent Profile for a review where possible. The role is a **Zed skill**, not a separately registered agent or a grant of additional tools/permissions; the agent remains Zed Agent.

The canonical rubric is in [`evals`](../../evals/agents/rust-validation-engineer/README.md). See [Zed Skills](https://zed.dev/docs/ai/skills) for project skill discovery and [Zed Agent Profiles](https://zed.dev/docs/ai/agent-profiles) for model/tool configuration. External Agents and Terminal Threads require their own provider integration.
