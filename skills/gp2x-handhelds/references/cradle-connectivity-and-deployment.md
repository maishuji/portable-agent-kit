# GP2X cradle and breakout board connectivity guide

Use this guide with [`../SKILL.md`](../SKILL.md) when a workflow depends on a
cradle/dock or a breakout board for power, USB connectivity, storage access,
input accessories, or fast iteration.

## Intended scope

This reference covers diagnostic and operational practices for cradle- or
breakout-based development and testing. It is model-aware but intentionally
conservative: when hardware details are uncertain, record observations and
avoid assumptions.

## Cradle versus breakout board

Both can be used for overlapping workflows (transfer, debug links, accessories,
bench testing), but do not assume they are interchangeable in behavior.

| Device | Typical role | Typical risk |
| --- | --- | --- |
| Official cradle/dock | Integrated dev/user dock behavior with expected connectors and power path | False confidence from "works in cradle" when breakout wiring differs |
| Breakout board | Flexible bench/dev wiring and custom setups | Power/data instability from cable, adapter, or custom wiring quality |

Operational rule: always record whether a failure occurred on official cradle,
breakout board, or both.

## Baseline capture before debugging

Record:

- Target model (F100, F200, Wiz, or Caanoo).
- Interface hardware type: official cradle/dock or breakout board.
- Hardware revision (cradle/breakout) when available.
- Host OS and USB stack details.
- Power source and cable path.
- Expected mode: file transfer, serial/debug, accessory input, or charging.

Do not begin diagnosis from memory-only assumptions.

## Connection workflow

1. Boot device in a known-good state before attaching cradle or breakout board.
2. Attach interface hardware and confirm stable power first.
3. Verify host-side detection (USB enumeration and mount behavior where
   applicable).
4. Confirm expected interfaces are present (storage, serial, or HID-like input
   depending on setup).
5. Run a minimal transfer or communication smoke test.

If any step fails, stop and isolate one variable at a time (cable, port,
power, cradle/breakout board, firmware state).

## Common cradle/breakout-related failure patterns

| Symptom | Probable class | First checks |
| --- | --- | --- |
| Device intermittently disconnects | Power or cable integrity | Power stability, cable quality, host USB port |
| Device powers but no data link | Data path or mode mismatch | USB mode, host detection logs, cradle/breakout port mapping |
| Transfers succeed but runtime cannot find files | Mount/path mismatch | Runtime working directory, asset paths, storage target |
| Debug channel appears but unstable | Serial timing or electrical noise | Baud/config consistency, cable path, grounding/noise |
| Input accessory behaves inconsistently | Mapping or polling assumptions | Per-model mapping, poll rate, debounce/repeat handling |
| Works on cradle but fails on breakout (or reverse) | Interface-specific electrical/path assumptions | Compare power path, cable chain, adapters, connector quality |

## Safe deployment policy with cradle or breakout board

- Prefer atomic deployment into a staging folder before replacing active files.
- Validate file integrity after transfer when practical.
- Keep user data and test data separated.
- Avoid destructive overwrite flows without an explicit backup plan.
- Surface every transfer error; never silently continue.

## Cradle/breakout test checklist

- [ ] Device remains powered and stable through a full test pass.
- [ ] Host consistently detects the expected interface(s).
- [ ] A representative asset/binary transfer completes successfully.
- [ ] Application boots from transferred payload.
- [ ] Save/load path works under cradle-assisted workflow.
- [ ] If both are supported, test on official cradle and breakout board.
- [ ] Disconnect/reconnect cycle does not corrupt state.

## Release-readiness note

If cradle or breakout board is part of the primary user or dev workflow, treat
interface checks as release gates for impacted changes. A fix is not complete
until the critical interface scenario is validated on real hardware or
explicitly deferred with rationale.
