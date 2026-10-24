"""Calculate a deterministic weighted project-progress summary."""

from __future__ import annotations

import argparse
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


class ProgressError(ValueError):
    """A milestone score or weight is malformed or outside its valid range."""


def parse_milestone(value: str) -> tuple[Decimal, Decimal]:
    """Parse SCORE or SCORE:WEIGHT, requiring 0..100 and a positive weight."""
    parts = value.split(":")
    if len(parts) not in (1, 2) or not all(parts):
        raise ProgressError(f"invalid milestone {value!r}; use SCORE or SCORE:WEIGHT")
    try:
        score = Decimal(parts[0])
        weight = Decimal(parts[1]) if len(parts) == 2 else Decimal(1)
    except InvalidOperation as exc:
        raise ProgressError(f"invalid numeric milestone {value!r}") from exc
    if not score.is_finite() or not Decimal(0) <= score <= Decimal(100):
        raise ProgressError(f"score must be between 0 and 100: {value!r}")
    if not weight.is_finite() or weight <= 0:
        raise ProgressError(f"weight must be positive: {value!r}")
    return score, weight


def calculate(values: list[str]) -> tuple[Decimal, Decimal]:
    """Return weighted done and remaining percentages rounded to one decimal."""
    if not values:
        raise ProgressError("at least one milestone is required")
    milestones = [parse_milestone(value) for value in values]
    total_weight = sum((weight for _, weight in milestones), Decimal(0))
    done = sum((score * weight for score, weight in milestones), Decimal(0))
    done = (done / total_weight).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    remaining = Decimal("100.0") - done
    return done, remaining


def main(argv: list[str] | None = None) -> int:
    """Print stable values suitable for copying into a private status dashboard."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "milestones",
        nargs="+",
        metavar="SCORE[:WEIGHT]",
        help="milestone completion percentage and optional positive weight",
    )
    args = parser.parse_args(argv)
    try:
        done, remaining = calculate(args.milestones)
    except ProgressError as exc:
        parser.error(str(exc))
    print(f"done={done}% remaining={remaining}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
