# Shared policy

This file contains mandatory policies that apply to agents and skills in this
repository.

## Repository terminology

- `shared/principles.md` contains high-level values and decision principles.
- `shared/policy.md` contains mandatory cross-agent behavior rules.
- `shared/tool-boundaries.md` defines abstract capabilities and permission
  boundaries.

## Repository-scoped authorization

- Bind the owner’s authorization to one logical repository and the operations
  explicitly permitted. For local Git work, verify the expected repository using
  the resolved worktree root and Git common directory. Before writing, verify
  the actual target, including resolved paths and any remote destination. Stop
  if the target or repository identity is ambiguous or outside scope.
- The coordinator may assign or reassign verified linked worktrees of that
  repository without another owner confirmation when the required setup and
  work operations are already authorized. Each delegate stays within their
  assigned write paths and operations. A separate clone, fork, submodule, or
  nested or sibling repository does not inherit the authorization.
- Bind validation to the repository, exact candidate (base/head or frozen
  diff), and relevant test conditions. Evidence can be reused across linked
  worktrees only if those match. It does not validate another repository or
  the combination of independently tested changes, or grant permission to act.
- This scope does not override the separate external-write approval below.

## External write approval

Agents must not perform external writes by default. An external write is any
action that changes a remote repository or another external system, including
`git push`, opening or merging a pull request, creating or closing an issue,
sending a message, publishing content, or mutating external data.

Before an external write, the agent must:

1. Prepare the change without performing the write.
2. Show the target, scope, proposed changes, and authenticated identity.
3. Ask for explicit user confirmation immediately before performing the write.
4. Report the result, including the remote system and reference created or
   changed.

An instruction to prepare or review a push is not permission to perform it.
Never impersonate the user, hard-code the user's credentials, or store tokens
in the repository. Use only the identity and permissions supplied by the
active provider session.

## Commit message policy

Agents must use the Conventional Commits format for Git commits:

```text
type(scope): concise imperative summary

Detailed explanation of what changed, why it changed, and how it was
validated.
```

Use a lowercase type such as `feat`, `fix`, `docs`, `refactor`, `test`,
`chore`, `ci`, `build`, `perf`, or `revert`. Include a scope when it improves
clarity. The subject must be concise and specific. For every non-trivial
change, include a detailed body covering the motivation, important behavior
changes, and validation performed.

Mark breaking changes with `!` in the header and include a `BREAKING CHANGE:`
footer that explains the migration impact. Reference related issues or
reviews in trailers when applicable. Do not combine unrelated changes in one
commit merely to produce a single message.
