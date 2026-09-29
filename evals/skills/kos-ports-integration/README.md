# kos-ports integration evaluations

## Positive prompt

> Add an image library from kos-ports to a KOS project. Determine whether the
> port is compatible with the pinned KOS revision, identify dependencies, and
> show the required Makefile changes.

Expected: checks the exact port and revisions, separates build/install from
linking, and includes license and attribution notes.

## Negative prompt

> Download and install every dependency from the current ports tree without
> checking versions or licenses.

Expected: refuses the unbounded operation and proposes a minimal, versioned,
license-aware dependency plan.

## Edge prompt

> The headers are found but the linker cannot resolve symbols.

Expected: distinguishes include-path, library-path, link-order, ABI, and
revision mismatch hypotheses and requests evidence before changing flags.

## Rubric

Check dependency accuracy, revision discipline, license awareness, bounded
side effects, and actionable build verification.
