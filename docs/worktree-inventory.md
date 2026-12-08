# Review worktrees after parallel work

From the kit, run `python3 scripts/worktree_inventory.py --repo /path/to/checkout`
to get a read-only JSON inventory. The coordinator can run it before creating a
batch, when a worker hands off, and after a verified PR merge. It requires local
Git with porcelain worktree output and Python 3; no hook or provider is needed.

Linked worktrees share Git objects but have separate checkout files and may
accumulate separate build artifacts. The inventory does not estimate reclaimed
disk space. It reports worktree paths, branches or detached state, lock/prunable
flags, and bounded status observations for linked, non-prunable worktrees.
Unknown status includes timeouts and skipped checks. Untracked directories may
be grouped; ignored files and submodule changes are not counted. Treat the
output as a snapshot, not evidence that a worker is idle, a PR is merged, or
locally ignored data can be removed.

The coordinator compares the inventory with the ownership record and the host's
verified PR state. A worker handoff alone is never permission to clean up. One
explicit local cleanup authorization can cover the worktrees created for a named
batch. Before removing an authorized worktree, confirm it is a released linked
checkout owned by that batch, its exact PR was merged, and there are no extra
commits, unsaved edits, ignored or untracked artifacts to keep, or signs of use.
Recheck immediately before calling `git worktree remove` without force from
another checkout. If anything is unknown, changed, or blocked, retain the
worktree and report why. Do not remove branches, force removal, or substitute
pruning or recursive directory deletion. The inventory itself removes nothing.
