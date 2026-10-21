# GP2X runtime and porting checklist

Use this checklist with [`../SKILL.md`](../SKILL.md) when porting software or
debugging runtime issues.

Check only what you verified and mark unknowns explicitly.

## Startup and environment

- [ ] Target model and firmware are recorded.
- [ ] App launches to a usable state on target hardware.
- [ ] Working directory and asset path assumptions are validated.
- [ ] Missing asset errors are explicit and actionable.

## Input handling

- [ ] Core controls work (directional, primary actions, pause/menu).
- [ ] Input mapping is configurable or model-aware.
- [ ] No hardcoded mapping assumptions remain unverified.
- [ ] Input repeat/debounce behavior is acceptable.

## Display and rendering

- [ ] Framebuffer/pixel format assumptions are validated on target.
- [ ] Scaling path is tested with real-gameplay motion.
- [ ] UI text remains legible and correctly aligned.
- [ ] No obvious tearing/flicker beyond known device constraints.

## Audio behavior

- [ ] Audio initializes reliably.
- [ ] Buffer size and latency are tuned for stability.
- [ ] No persistent crackling/underruns in representative gameplay.
- [ ] Volume/mute behavior matches user expectations.

## Performance and timing

- [ ] Frame pacing is stable in nominal gameplay.
- [ ] Worst-case scenes are tested (effects, many sprites, heavy audio).
- [ ] CPU-heavy paths are identified and bounded.
- [ ] Any model-specific performance compromise is documented.

## Storage and persistence

- [ ] Save/load paths work on expected storage medium.
- [ ] Corrupt or missing save data is handled safely.
- [ ] File writes are explicit and avoid silent data loss.
- [ ] User data paths are isolated from bundled read-only assets.

## Cradle/breakout and host-link workflow (when used)

- [ ] Cradle connectivity is stable across connect/disconnect cycles.
- [ ] Interface type is explicit: official cradle/dock or breakout board.
- [ ] Transfer workflow is validated with representative binaries/assets.
- [ ] Runtime paths match transferred layout and mount expectations.
- [ ] Cradle/breakout-specific regressions are checked separately from SD-only workflow.

## Emulator versus hardware parity

- [ ] Behavior confirmed on real hardware for critical paths.
- [ ] Emulator-only behavior is labeled as non-authoritative.
- [ ] Hardware-only defects are recorded with reproduction steps.

## Release gate for a portable fix

Treat a runtime fix as complete when:

1. The issue is reproduced and resolved on intended hardware.
2. No regression appears in the same model group.
3. Cross-group behavior (F100/F200 vs Wiz/Caanoo) is explicitly checked or
   explicitly deferred with rationale.
4. Validation commands and observed outcomes are recorded.
