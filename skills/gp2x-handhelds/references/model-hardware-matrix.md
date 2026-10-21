# GP2X family model and hardware matrix

Use this matrix with [`../SKILL.md`](../SKILL.md) to avoid mixing assumptions
between F100/F200 and Wiz/Caanoo generations.

## High-level generation split

| Model | Generation | Typical software assumptions |
| --- | --- | --- |
| GP2X F100 | 1st generation | Legacy SDL 1.2 stacks, SD card workflows, d-pad + buttons, early firmware variance |
| GP2X F200 | 1st generation refresh | Similar to F100, but with touch-specific UI pathways in some apps |
| GP2X Wiz | 2nd generation | Newer SoC generation, AMOLED-era display handling, tighter perf budgets for software scaling |
| Caanoo | 2nd generation refresh | Wiz-adjacent stack with model-specific input and launcher/integration differences |

## Practical compatibility rules

1. Treat **F100/F200** and **Wiz/Caanoo** as separate compatibility groups.
2. Do not assume one framebuffer behavior across all models.
3. Keep input mapping configurable per model group.
4. Validate filesystem paths and mount assumptions per firmware image.
5. Re-test performance per model even when code compiles unchanged.

## Model-aware diagnostic prompts

When triaging bugs, record:

- Exact model name and hardware revision when available.
- Firmware version and launcher environment.
- Storage medium and filesystem.
- Whether the issue reproduces in emulator, on real hardware, or both.
- Whether the symptom differs between model groups.

## Common cross-model failure patterns

- **Input mismatch:** hardcoded button IDs fail on one model group.
- **Scaling artifacts:** assumptions about display format or stride.
- **Audio instability:** fixed buffer sizes causing underruns on one device.
- **Path errors:** case sensitivity, mount paths, or asset locations differ.
- **Timing regressions:** frame pacing tuned for one CPU profile only.

## Acceptance criteria by model group

For a fix touching runtime behavior, prefer this minimum:

- Build succeeds for the intended target toolchain.
- App boots and reaches main interaction loop on at least one device in each
  targeted model group.
- Input, audio, and display are smoke-tested with representative content.
- No regression against prior known-good behavior for untouched subsystems.
