# Distribution

Use the neutral repository as the canonical authoring and review source. Install complete skill directories into a target directory chosen by the user; the installer does not select or configure an agent client.

List available skills and choose a destination explicitly:

```sh
python3 scripts/install_skills.py --list
python3 scripts/install_skills.py --skill git-workflow documentation --destination /path/to/skills --dry-run
python3 scripts/install_skills.py --skill git-workflow documentation --destination /path/to/skills
```

`--all` installs the whole collection only when explicitly requested. To preview
an update to a differing installed copy, use `--skill git-workflow --destination
/path/to/skills --replace --dry-run`; review the proposed backup and update before
running again without `--dry-run`.

The destination may be any skills directory understood by the client in use. The same commands can target personal or project-local skills directories, but their paths and discovery behavior are client-specific and must be verified separately. Use `--all` only when you intentionally want the whole collection. The installer is standard-library Python and knows only this repository's canonical `skills/` source.

Installation preserves each complete skill directory, including nested references and scripts. Repeating an identical install is a no-op. Existing differing copies are never overwritten by default. Inspect the proposed timestamped backup and update before explicitly choosing `--replace`; updates retain a backup outside the destination skill directory. The installer does not install agent profiles, edit client configuration, or sync files continuously.

For collections that require client-specific agent files, use a separate adapter. Never hand-maintain a second canonical source.

## Zed example

Zed discovers skills in `.agents/skills/<skill-name>/SKILL.md` inside a project,
or in `~/.agents/skills/<skill-name>/SKILL.md` for personal use across projects.
For example, to install the Git workflow skill globally in Zed, select that
user-specific directory as the destination:

```sh
python3 scripts/install_skills.py --skill git-workflow --destination ~/.agents/skills --dry-run
python3 scripts/install_skills.py --skill git-workflow --destination ~/.agents/skills
```

Start a new agent conversation after installation. Installing a skill does not
set Git identity; configure `user.name` and `user.email` locally in each
repository. The canonical source remains in `skills/git-workflow/`; do not edit
the installed copy as a separate source of truth.

Keep private references, credentials, and client-specific settings outside this repository or in a separate private repository.
