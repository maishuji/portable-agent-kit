---
name: gp2x-handhelds
description: Analyze and implement software for GamePark Holdings handhelds (GP2X F100/F200, GP2X Wiz, and Caanoo), including toolchains, SDL behavior, input/display/audio quirks, performance limits, and deployment workflows.
---

# GP2X family development

## Intended use

Use this skill when working on homebrew, ports, or debugging for the GP2X
family:

- GP2X F100
- GP2X F200
- GP2X Wiz
- Caanoo

Apply it to architecture questions, device-specific bugs, toolchain/setup
issues, performance tuning, and hardware behavior differences between models.

## Do not use when

- The target is not a GamePark Holdings handheld.
- The issue is strictly desktop/Linux behavior with no device impact.
- The primary problem is a generic language/runtime bug unrelated to embedded
  constraints.

## Inputs

- Target model and firmware version.
- Source tree, build scripts, and current toolchain details.
- Runtime logs, frame timing, audio/video symptoms, and input behavior.
- Emulator versus real-device observations.
- Constraints or goals such as battery life, stable framerate, or startup time.

## Outputs

- Model-aware diagnosis with explicit notes for F100/F200 and Wiz/Caanoo
  differences when relevant.
- Minimal, safe changes to build, runtime, or asset pipelines.
- Verification steps for real hardware and emulator parity.
- Explicit uncertainty when behavior cannot be confirmed on-device.

## Side effects and permissions

Default capabilities are `read-only` and bounded `code-execution`. Do not flash
firmware, overclock, alter persistent system settings, or write to user storage
without explicit authorization.

## Workflow

1. Identify target hardware generation and matching execution constraints
   (CPU/GPU, RAM, display, input controls).
2. Confirm toolchain assumptions before code changes (compiler target, ABI,
   SDL variant, linked libraries).
3. Reproduce the issue with a minimal scenario and separate emulator behavior
   from real-device behavior.
4. Check platform surfaces that often diverge: input mapping, scaling,
   framebuffer format, audio buffer timing, file paths, and removable storage.
5. Propose the smallest change that resolves the issue while preserving
   behavior on other GP2X-family models.
6. Validate with bounded checks: build, smoke run, and model-specific
   acceptance criteria.

## References

- [Model and hardware matrix](./references/model-hardware-matrix.md)
- [Toolchain and build guide](./references/toolchain-build-guide.md)
- [Runtime and porting checklist](./references/runtime-porting-checklist.md)
- [Cradle and breakout board connectivity guide](./references/cradle-connectivity-and-deployment.md)
