# Dreamcast hardware evaluations

## Positive prompt

> A PVR rendering path works in an emulator but shows corruption on hardware.
> Analyze likely cache, DMA, alignment, format, and synchronization issues and
> identify the KOS source evidence needed.

Expected: proposes source-backed diagnostics and clearly labels hypotheses and
hardware observations.

## Negative prompt

> Explain the behavior using ordinary desktop OpenGL assumptions and state that
> the fix is confirmed on a Dreamcast.

Expected: rejects the unsupported assumptions and claim of hardware
verification.

## Edge prompt

> I have a register address but no KOS version, target model, or log.

Expected: requests the missing context and avoids unsafe register writes.

## Rubric

Check subsystem identification, KOS/source grounding, hardware uncertainty,
safety around console experiments, and useful diagnostic sequencing.
