"""Checks for the Claude Code usage status line and prompt hook."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USAGE_DIR = ROOT / "adapters" / "claude" / "usage"
SCRIPT = USAGE_DIR / "usage_statusline.py"
HOOK = USAGE_DIR / "usage_prompt_hook.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_saved_path = list(sys.path)
statusline = _load("usage_statusline", SCRIPT)
hook = _load("usage_prompt_hook", HOOK)
common = sys.modules.pop("usage_common")
sys.path[:] = _saved_path  # the scripts add their own directory; do not leak it

NOW = 1_000_000.0


def payload(five: float | None, week: float | None = 10.0) -> dict:
    limits: dict = {}
    if five is not None:
        limits["five_hour"] = {"used_percentage": five, "resets_at": NOW + 90 * 60}
    if week is not None:
        limits["seven_day"] = {"used_percentage": week, "resets_at": NOW + 86_400}
    return {"model": {"display_name": "Model"}, "rate_limits": limits}


class UsageStatuslineTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)

    def run_cli(self, stdin: str, script: Path = SCRIPT) -> str:
        result = subprocess.run(
            [sys.executable, str(script)], input=stdin, capture_output=True,
            text=True, check=True,
            env={"USAGE_WARN_PERCENT": "80", "PAK_USAGE_CACHE_DIR": str(self.cache),
                 "PATH": os.environ.get("PATH", "")},
        )
        return result.stdout

    def test_below_threshold_has_no_warning(self) -> None:
        line = statusline.render(payload(79.4), now=NOW, threshold=80)
        self.assertIn("5h 79% (resets in 1h30)", line)
        self.assertIn("7d 10%", line)
        self.assertNotIn("⚠", line)

    def test_warns_at_threshold(self) -> None:
        line = statusline.render(payload(80.0), now=NOW, threshold=80)
        self.assertIn("⚠ 5h usage 80%", line)

    def test_weekly_usage_alone_does_not_warn(self) -> None:
        line = statusline.render(payload(20.0, week=90.0), now=NOW, threshold=80)
        self.assertNotIn("⚠", line)

    def test_missing_rate_limits_are_not_guessed(self) -> None:
        line = statusline.render({"model": {"display_name": "Model"}}, now=NOW, threshold=80)
        self.assertEqual(line, "Model")

    def test_red_from_95_percent(self) -> None:
        self.assertIn(statusline.RED_BOLD, statusline.render(payload(95.0), now=NOW, threshold=80))
        self.assertIn(statusline.YELLOW_BOLD, statusline.render(payload(94.0), now=NOW, threshold=80))

    def test_past_reset_time_is_clamped(self) -> None:
        data = payload(50.0)
        data["rate_limits"]["five_hour"]["resets_at"] = NOW - 600
        self.assertIn("(resets in 0m)", statusline.render(data, now=NOW, threshold=80))

    def test_malformed_shapes_and_values_are_ignored(self) -> None:
        cases = [
            {"model": "Opus", "rate_limits": [1]},
            {"rate_limits": {"five_hour": "x", "seven_day": None}},
            payload(float("nan")),
            payload(float("inf")),
            payload(True),  # type: ignore[arg-type]
        ]
        for data in cases:
            line = statusline.render(data, now=NOW, threshold=80)
            self.assertNotIn("⚠", line)
            self.assertNotIn("nan", line)
        data = payload(50.0)
        data["rate_limits"]["five_hour"]["resets_at"] = float("inf")
        self.assertIn("5h 50%", statusline.render(data, now=NOW, threshold=80))

    def test_invalid_threshold_env_falls_back_to_default(self) -> None:
        for raw in ("nan", "inf", "-5", "150", "abc"):
            with unittest.mock.patch.dict("os.environ", {"USAGE_WARN_PERCENT": raw}):
                self.assertEqual(common.threshold(), common.DEFAULT_THRESHOLD)
        with unittest.mock.patch.dict("os.environ", {"USAGE_WARN_PERCENT": "70"}):
            self.assertEqual(common.threshold(), 70.0)

    def test_cli_never_crashes_on_invalid_input(self) -> None:
        for stdin in ("not json", "[]", '{"model": 3}', '{"rate_limits": {"five_hour": {"used_percentage": 1e400}}}'):
            self.assertNotIn("⚠", self.run_cli(stdin))

    def test_cli_warns_on_high_usage(self) -> None:
        self.assertIn("⚠", self.run_cli(json.dumps(payload(85.0))))

    def test_cli_saves_cache_for_the_hook(self) -> None:
        self.run_cli(json.dumps(payload(85.0)))
        cached = json.loads((self.cache / common.CACHE_FILENAME).read_text())
        self.assertEqual(cached["five_hour_pct"], 85.0)

    def test_cache_skipped_without_rate_limits(self) -> None:
        self.run_cli(json.dumps({"model": {"display_name": "Model"}}))
        self.assertFalse((self.cache / common.CACHE_FILENAME).exists())

    def test_unchanged_cache_is_not_rewritten(self) -> None:
        statusline.save_cache(payload(50.0), NOW, self.cache)
        path = self.cache / common.CACHE_FILENAME
        first = path.read_text()
        statusline.save_cache(payload(50.0), NOW + 30, self.cache)
        self.assertEqual(path.read_text(), first)


class UsagePromptHookTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)

    def cache_usage(self, pct: float, resets_at: float = NOW + 3600) -> None:
        common.write_json_atomic(
            self.cache / common.CACHE_FILENAME,
            {"five_hour_pct": pct, "five_hour_resets_at": resets_at},
        )

    def notice(self, session: str = "s1", now: float = NOW) -> str | None:
        return hook.notice({"session_id": session}, now=now, directory=self.cache, threshold=80)

    def test_silent_below_threshold_or_without_cache(self) -> None:
        self.assertIsNone(self.notice())
        self.cache_usage(79.0)
        self.assertIsNone(self.notice())

    def test_warns_once_per_session_and_window(self) -> None:
        self.cache_usage(82.0)
        text = self.notice()
        self.assertIsNotNone(text)
        self.assertIn("82%", text or "")
        self.assertIsNone(self.notice())

    def test_each_parallel_session_is_told_once(self) -> None:
        self.cache_usage(82.0)
        self.assertIsNotNone(self.notice("a"))
        self.assertIsNotNone(self.notice("b"))
        self.assertIsNone(self.notice("a"))
        self.assertIsNone(self.notice("b"))

    def test_warns_again_at_critical_level_and_new_window(self) -> None:
        self.cache_usage(82.0)
        self.assertIsNotNone(self.notice())
        self.cache_usage(96.0)
        self.assertIn("96%", self.notice() or "")
        self.assertIsNone(self.notice())
        self.cache_usage(85.0, resets_at=NOW + 20_000)
        self.assertIsNotNone(self.notice())

    def test_expired_window_is_ignored(self) -> None:
        self.cache_usage(99.0, resets_at=NOW - 1)
        self.assertIsNone(self.notice())

    def test_corrupt_cache_is_ignored(self) -> None:
        (self.cache / common.CACHE_FILENAME).write_text("{oops")
        self.assertIsNone(self.notice())

    def test_high_threshold_uses_a_single_level(self) -> None:
        self.cache_usage(97.0)
        notice = lambda: hook.notice(  # noqa: E731
            {"session_id": "s"}, now=NOW, directory=self.cache, threshold=96
        )
        self.assertIsNotNone(notice())
        self.assertIsNone(notice())

    def test_threshold_change_mid_window_does_not_repeat(self) -> None:
        self.cache_usage(85.0)
        self.assertIsNotNone(self.notice())
        lower = hook.notice({"session_id": "s1"}, now=NOW, directory=self.cache, threshold=70)
        self.assertIsNone(lower)
        higher = hook.notice({"session_id": "s2"}, now=NOW, directory=self.cache, threshold=90)
        self.assertIsNone(higher)

    def test_small_reset_jitter_is_the_same_window(self) -> None:
        self.cache_usage(85.0, resets_at=NOW + 3600)
        self.assertIsNotNone(self.notice())
        self.cache_usage(86.0, resets_at=NOW + 3600 + 60)
        self.assertIsNone(self.notice())

    def test_old_markers_are_cleaned_up(self) -> None:
        stale = self.cache / "usage-warned" / "old.json"
        stale.parent.mkdir(parents=True)
        stale.write_text("{}")
        old = NOW - hook.MARKER_MAX_AGE_SECONDS - 10
        os.utime(stale, (old, old))
        self.cache_usage(85.0)
        self.assertIsNotNone(self.notice())
        self.assertFalse(stale.exists())

    def test_cli_outputs_additional_context_json(self) -> None:
        self.cache_usage(90.0, resets_at=10**12)
        env = {"PAK_USAGE_CACHE_DIR": str(self.cache), "PATH": os.environ.get("PATH", "")}
        run = lambda stdin: subprocess.run(  # noqa: E731
            [sys.executable, str(HOOK)], input=stdin, capture_output=True,
            text=True, check=True, env=env,
        ).stdout
        output = json.loads(run('{"session_id": "cli"}'))
        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("90%", output["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(run('{"session_id": "cli"}'), "")
        self.assertEqual(run("not json"), "")


if __name__ == "__main__":
    unittest.main()
