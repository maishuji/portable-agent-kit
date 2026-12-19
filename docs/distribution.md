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

## Copies or links

Choose per destination:

| Mode | Use when | Trade-off |
| --- | --- | --- |
| Copy (default) | The skill is shared: committed to a repository, used by other people or machines | Stable and portable, but drifts until you rerun the installer with `--replace` |
| Link (`--link`) | The destination is local to your machine and ignored by Git | Always current, but machine-local and exposes the kit's working tree |

Link mode creates a relative symlink from the destination to the canonical skill
directory:

```sh
python3 scripts/install_skills.py --skill git-workflow --destination /path/to/project/.agents/skills --link --dry-run
python3 scripts/install_skills.py --skill git-workflow --destination /path/to/project/.agents/skills --link --replace
```

- An existing link to the same skill is a no-op. A link that points elsewhere is
  refused.
- An existing copy is replaced only with `--replace`. A copy that differs from the
  canonical skill is first backed up beside the destination, as in copy mode.
- A skill tracked by Git in the destination repository is refused: committing a
  machine-local link would break every other clone. Keep a copy there. After
  linking, the installer warns when Git does not ignore the link itself (a
  directory-only rule such as `skills/*/` matches a copy but not a link) or when
  Git cannot classify it. These Git checks are best-effort: they are skipped
  when Git is missing or the destination is outside a work tree. A dry run
  checks the existing copy, so it cannot predict the directory-only case.
- Links follow whatever is checked out in this kit, including uncommitted and
  branch-specific changes. Edits made through a link change the canonical source.
- Moving the kit or the destination can break relative links; rerun the
  installer after moving either.

Copy mode never touches a linked destination. Both modes ignore generated Python
caches (`__pycache__/` directories and regular `*.pyc`/`*.pyo` files) when
comparing skills; copy mode also leaves them out of the copy. A link exposes the
kit's own caches, and scripts run through a link write their caches into the kit.

For collections that require client-specific agent files, use a separate adapter. Never hand-maintain a second canonical source.

## One install for several clients

Each client reads its own folder. Claude Code reads only `.claude/skills/`, even
inside Zed (tested; see [Compatibility](compatibility.md#tested-skill-discovery)),
while Codex and Zed's own agent use `.agents/skills/`. Repeat `--destination` to
install into both with one command:

```sh
python3 scripts/install_skills.py --skill git-workflow --link --replace \
  --destination /path/to/project/.agents/skills \
  --destination /path/to/project/.claude/skills
```

Each destination is checked and reported separately, in order. If one fails, the
earlier ones stay installed and are listed in the error; rerunning is safe.

### Recommended layout

For a machine-local setup with several clients (for example Claude Code and Codex,
directly or through Zed's ACP), use **one link per skill in each client's folder**. The example assumes the
project and the kit are sibling folders (`~/Workplace/project` and
`~/Workplace/portable-agent-kit`):

```text
project/
├── .agents/skills/git-workflow -> ../../../portable-agent-kit/skills/git-workflow
└── .claude/skills/git-workflow -> ../../../portable-agent-kit/skills/git-workflow
```

- Install with one command, repeating `--destination` (above).
- Ignore both folders in Git, for example globally in `~/.config/git/ignore`:
  `.agents/` and `.claude/skills/`. Do not ignore all of `.claude/`, which may
  hold shared project settings.
- Apply the same layout to the user-level folders (`~/.agents/skills/` and
  `~/.claude/skills/`) for skills you want everywhere.

Why this layout, and not the alternatives:

| Option | Why not chosen |
| --- | --- |
| Copies in each folder | Copies drift: on the author's machine (2026-12-19), most installed copies no longer matched the kit. |
| Links in `.agents/skills/` only | Claude Code does not read it, so Claude sees no skill. |
| `.claude/skills` as one link to `../.agents/skills` | Fewer links, but every client must get the same skills, and one broken link hides all skills from Claude. |
| A client plugin per agent | One more packaging format per client to maintain; skills become global instead of chosen per project. |

Per-skill links keep one source of truth (the kit), let each project choose its
skills per client, and limit a broken link to one skill. Check the result with
[skill-monitor](https://github.com/maishuji/skill-monitor) or by listing the
folders.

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
