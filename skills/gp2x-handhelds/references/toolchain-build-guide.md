# GP2X toolchain and build guide

Use this guide with [`../SKILL.md`](../SKILL.md) when build or link behavior is
unclear.

## Build-diagnosis baseline

Before changing code, capture:

- Host OS and shell.
- Compiler toolchain path and target tuple.
- SDL and third-party library variants actually linked.
- Full compile and link command lines.
- Complete first failing error output.

Avoid diagnosing from partial logs.

## Build workflow

1. Reproduce the smallest failing command.
2. Confirm environment variables used by the build system.
3. Verify include/library paths match the target model family.
4. Separate compiler errors, linker errors, and packaging errors.
5. Compare with a known-good minimal project configuration.
6. Apply the smallest change and rebuild.

## Frequent root-cause categories

| Category | Typical symptom | First checks |
| --- | --- | --- |
| Wrong compiler/ABI | Binaries fail to run or crash early | Target tuple, compiler path, startup objects |
| Header/library drift | Compile or link errors after dependency updates | Include order, stale headers, mixed library versions |
| SDL mismatch | Input/display/audio behavior diverges | Linked SDL variant, expected backend flags |
| Packaging/layout issue | Assets missing at runtime | Install paths, working directory assumptions |
| Over-aggressive flags | Instability or undefined behavior | Optimization flags, strict aliasing, debug/release delta |

## Safe build-change policy

- Prefer local Makefile or build-script fixes over global host config edits.
- Avoid broad environment mutation when a per-project override works.
- Keep diagnostics explicit; no silent fallback to host libraries.
- Do not remove warnings globally to hide target-specific incompatibilities.

## Validation checklist

- Clean rebuild from a known state.
- Confirm final binary and required assets are staged as expected.
- Run at least one smoke test path per targeted model group.
- Record exact command(s) and observed result(s).
