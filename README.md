# Agent-agnostic skills and agents

A portable collection of reusable agent skills, specialist agent profiles and
shared rules, written once and installed into Claude Code, Codex, Zed or any
client that reads `SKILL.md` skills.

## Getting Started

You need Git and Python 3; the tools use only the standard library.

1. Clone the kit and list the available skills:

   ```sh
   git clone git@github.com:maishuji/portable-agent-kit.git
   cd portable-agent-kit
   python3 scripts/install_skills.py --list
   ```

2. Preview, then install a skill into your client's skills directory. This
   example uses `~/.agents/skills`, the personal directory read by Zed; see
   [compatibility](docs/compatibility.md) for other clients:

   ```sh
   python3 scripts/install_skills.py --skill git-workflow --destination ~/.agents/skills --dry-run
   python3 scripts/install_skills.py --skill git-workflow --destination ~/.agents/skills
   ```

3. Start a new agent conversation and ask, for example, "Split these changes
   into focused commits." The agent loads `git-workflow` when the request
   matches its description.

The installer never overwrites a differing copy without `--replace`, and it does
not configure your client. See [distribution](docs/distribution.md) for every
option.

## Overview

The kit keeps one provider-neutral source and delivers it to several agent
clients without creating a second copy to maintain.

- **Skills** (`skills/`): 17 workflows, from everyday engineering
  (`git-workflow`, `feature-validation`, `documentation`, `rust-tdd`,
  `release-management`) to domain skills (Dreamcast/KOS, GP2X,
  `mnemonic-evaluator` for language learning, `story-structuring` for fiction). Browse them in the [catalog](docs/catalog.md).
- **Agent profiles** (`agents/`): neutral role descriptions such as
  `rust-validation-engineer`, projected into clients by adapters.
- **Shared policy** (`shared/`): mandatory rules every skill and agent follows,
  including confirmation before any external write, Conventional Commits,
  protected `main`/`dev` branches, rebase-only merges, and choosing sub-agent
  models by cost and complexity.
- **Delivery tools**: a skill installer, provider adapters and opt-in hooks.
- **Checks**: a structural validator and unit tests in CI, plus behavioral
  evaluation scenarios and a [benchmark](evals/bench/README.md) that runs real
  agents with and without a skill.

Skills are instructions, so the kit measures them and adds deterministic
backstops where they fall short. The benchmark showed agents sometimes
committing on `main` or crediting an AI despite `git-workflow`; the
[VCS protection hooks](docs/hooks/vcs-protection.md) now refuse both in Git
itself, even under `--no-verify`. Results are in the
[benchmark study](evals/strands-evals-study.md); the benchmark run of the hooks
against Codex is still pending.

See [architecture](docs/architecture.md) for diagrams of how these parts fit
together. The project follows Semantic Versioning; the latest release is
`v0.3.0`, and unreleased changes are listed in the [changelog](CHANGELOG.md).

## Installation

Pick how each destination receives skills:

| Mode | Command flag | Use when |
| --- | --- | --- |
| Copy (default) | none | The skill is committed to a project or shared with other people. Rerun with `--replace` to update. |
| Link | `--link` | The destination is on your machine only and ignored by Git; it always reflects the kit's working tree. |

Client-specific integrations live in [`adapters/`](adapters/README.md):

- **Claude Code**: optional project lint and unit-test hooks
  ([hooks](docs/hooks.md)), and a status line plus prompt hook that warn you
  and the agent at 80% of the five-hour usage limit
  ([Claude adapter](adapters/claude/README.md)).
- **Codex**: a builder for a skills-only Agent Plugin, and the usage-limit
  footer setting ([Codex adapter](adapters/codex/README.md)).
- **Zed**: an installer that projects an agent profile as a project skill
  ([Zed adapter](adapters/zed/README.md)).

## Usage

- **Skills** activate when your request matches their description, or when you
  invoke them by name if your client supports it (for example `/git-workflow`).
- **Agent profiles** are role instructions, not automatically registered
  agents. Install them through an adapter, such as the Zed installer.
- **Project hooks** run deterministic project checks when the agent stops:

  ```sh
  python3 scripts/install_hooks.py --list-hooks
  python3 scripts/install_hooks.py --provider claude --project-root /path/to/project --hooks lint --dry-run
  ```

- **Git protection hooks** refuse commits on `main`, `dev` and `master` and
  commits crediting an AI; review the dry run before installing:

  ```sh
  python3 scripts/install_hooks.py --provider git --project-root /path/to/repository --hooks all --dry-run
  ```

- **Parallel worktrees** can be inspected read-only with the
  [worktree inventory](docs/worktree-inventory.md).

The [documentation index](docs/README.md) lists every guide with suggested
reading paths.

## Development / Testing

Run the checks CI runs (the validator also checks the hook catalog; the first
command gives a clearer message when only the catalog is stale):

```sh
python3 scripts/generate_hook_catalog.py --check
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -p 'test_*.py'
```

| Layer | Source | Checks | Runs in CI? |
| --- | --- | --- | --- |
| Structural | `scripts/validate_repository.py` | Required files, frontmatter, names, hook definitions and the generated catalog. | Yes |
| Unit tests | `tests/` | Installer, adapters, hooks, usage warning and skill scripts. | Yes |
| Behavioral | `evals/agents/`, `evals/skills/` | How agents and skills behave, using scenarios and rubrics. | No |

The validator does not run agents or grade their answers. Behavioral
evaluations are a separate, slower layer and may need paid model runs. See
[tests](tests/README.md) and [evaluations](evals/README.md).

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before adding a skill, agent or hook.
New assets need a defined purpose, boundaries, examples and evaluation
scenarios. Report vulnerabilities privately as described in
[`SECURITY.md`](SECURITY.md).

## License

Released under the [MIT License](LICENSE).
