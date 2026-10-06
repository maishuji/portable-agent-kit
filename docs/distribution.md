# Distribution

Use the neutral repository as the authoring and review source.

For a single skill, copy its complete directory into the target client’s skill directory. For a collection, use an adapter to generate or copy the provider-specific files. Never rely on hand-maintained duplicates.

## Using a skill in Zed

Zed discovers skills in `.agents/skills/<skill-name>/SKILL.md` inside a project,
or in `~/.agents/skills/<skill-name>/SKILL.md` for personal use across projects.
The canonical `skills/` directory in this repository is the authoring source,
not Zed's discovery directory.

For the Git workflow, copy the complete `skills/git-workflow/` directory to:

- `<target-project>/.agents/skills/git-workflow/` for one project; or
- `~/.agents/skills/git-workflow/` for your everyday workflow across projects.

Start a new agent conversation after installing the skill. Ask, for example:
"Use git-workflow to plan this change in small Conventional Commits; do not
commit yet." When ready, explicitly authorize the proposed local commit
sequence. Pushes still require separate confirmation.

Keep the installed copy synchronized from this repository rather than editing
both copies independently. Installing the skill does not set Git identity:
configure `user.name` and `user.email` locally in each target repository.

Keep private references, credentials, and client-specific settings outside this repository or in a separate private repository.
