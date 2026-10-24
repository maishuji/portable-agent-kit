"""Deterministic private project-progress calculation tests."""

from __future__ import annotations

import importlib.util
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    ROOT
    / "skills/project-planning/scripts/calculate_progress.py"
)
SPEC = importlib.util.spec_from_file_location("calculate_progress", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
progress = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(progress)


class ProgressTests(unittest.TestCase):
    def test_equal_weight_progress(self):
        self.assertEqual(
            progress.calculate(["75", "50", "25", "0"]),
            (Decimal("37.5"), Decimal("62.5")),
        )

    def test_explicit_weights(self):
        self.assertEqual(
            progress.calculate(["75:2", "50:1", "0:1"]),
            (Decimal("50.0"), Decimal("50.0")),
        )

    def test_rounding_preserves_complement(self):
        done, remaining = progress.calculate(["100", "0", "0"])
        self.assertEqual(done, Decimal("33.3"))
        self.assertEqual(done + remaining, Decimal("100.0"))

    def test_invalid_values_are_rejected(self):
        for value in ("-1", "101", "NaN", "50:0", "50:-1", "x", "50:1:2"):
            with self.subTest(value=value), self.assertRaises(progress.ProgressError):
                progress.calculate([value])

    def test_at_least_one_milestone_is_required(self):
        with self.assertRaises(progress.ProgressError):
            progress.calculate([])


if __name__ == "__main__":
    unittest.main()
