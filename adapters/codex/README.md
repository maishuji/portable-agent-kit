# Codex adapter

Codex can discover repository skills under `.agents/skills/` and can also install
skills bundled in an Agent Plugin. This adapter packages canonical skills without
making a second hand-maintained source tree.

## Build a local skills-only plugin

The standard-library builder copies complete selected skill directories and
writes a portable root `plugin.json` manifest:

```sh
python3 adapters/codex/build_plugin.py \
  --destination /tmp/portable-agent-kit-plugin \
  --version 0.3.0 \
  --dry-run

python3 adapters/codex/build_plugin.py \
  --destination /tmp/portable-agent-kit-plugin \
  --version 0.3.0
```

The version is supplied explicitly so packaging does not silently guess the
release version. By default all canonical skills are included. Use repeated
`--skill NAME` options to select a subset:

```sh
python3 adapters/codex/build_plugin.py \
  --destination /tmp/portable-agent-kit-plugin \
  --version 0.3.0 \
  --skill git-workflow \
  --skill project-planning
```

The builder refuses to overwrite an existing destination. Select a new empty
path for each build; inspect the generated `plugin.json` and skills before use.
No hooks, MCP servers, marketplace metadata, credentials, or agent profiles are
packaged. The generated directory is a build artifact, not a canonical source.

## Test with a local marketplace

In Codex, add the generated directory to a local marketplace using the current
Codex plugin workflow. For a personal marketplace, register an entry in
`~/.agents/plugins/marketplace.json` whose `source.path` points to the generated
plugin directory relative to that marketplace root. A repository marketplace is
`.agents/plugins/marketplace.json`. Follow the current Codex documentation for
marketplace schema, refresh, and client restart requirements. Do not commit
machine-specific absolute paths or secrets.

This adapter has unit coverage for manifest/version validation, complete skill
tree copying, dry-run behavior, and safe refusal to overwrite. That does not
prove discovery or invocation works in every Codex client/surface; verify it in
the target client after installing the local marketplace entry.

The canonical skill installer remains separate: it targets skill directories,
not plugin marketplaces. It must never be run with a plugin directory or
symlinked skill destination as though they were equivalent.

## Usage-limit status line

Codex has no hook for subscription usage, but its TUI footer can show the
five-hour and weekly limits, and `/status` gives a breakdown on demand. Codex
also prints its own "Heads up, you have less than N% of your 5h limit left"
notice; its thresholds are not documented, so do not rely on it firing at 80%.
To keep the shortest window visible, set the ordered footer items in
`~/.codex/config.toml` (the list replaces the default footer, so keep the items
you still want):

```toml
[tui]
status_line = ["model-with-reasoning", "current-dir", "git-branch", "context-remaining", "five-hour-limit", "weekly-limit"]
```

`tui.status_line` is documented as an ordered array of item IDs (`null`
disables it). The item IDs above were taken from codex-cli 0.173.0, which also
offers `model`, `context-used`, `used-tokens` and `fast-mode`, among others;
recheck them after upgrading. Unlike the Claude status line, this shows the
percentage without a coloured 80% warning.
