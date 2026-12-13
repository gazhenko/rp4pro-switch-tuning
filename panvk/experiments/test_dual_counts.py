"""Checks for time alignment and per-worker counter validation."""
from datetime import datetime
from pathlib import Path
import runpy
import unittest
from zoneinfo import ZoneInfo

module = runpy.run_path(str(Path(__file__).with_name("dual_counts.py")))
summarize = module["summarize"]
STEP = module["STEP"]
ZONE = ZoneInfo("America/New_York")
START = datetime(2026, 12, 13, 13, tzinfo=ZONE).timestamp()


def record(second, sample, worker=72, selected=None):
    used = selected if selected is not None else sample * 65536
    return (f"12-13 13:00:{second:02d}.000  70  {worker} I MESA    : "
            f"rp4: dual draws {used}/{STEP * sample} inputs {70000000 * sample}/"
            f"{80000000 * sample} words {2000000 * sample}/{5000000 * sample}")


def measure(*rows):
    return summarize("\n".join(rows), START, START + 23, 20, ZONE)


class DualCounts(unittest.TestCase):
    def test_limits_and_percentages(self):
        data = measure(record(2, 1), record(5, 2), record(8, 3),
                       "unrelated message", record(13, 4), record(21, 5))
        self.assertEqual((data["intervals"], data["seconds"]), (2, 8.0))
        self.assertEqual(data["draws"], dict(eligible=2 * STEP, selected=131072, pct=25))
        self.assertEqual(data["inputs"]["pct"], 87.5)
        self.assertEqual(data["words"]["pct"], 40)

    def test_incomplete_or_inconsistent(self):
        first = record(5, 2)
        for second in [record(2, 3), record(22, 3), record(4, 3), record(6, 4),
                       record(6, 3, worker=73), record(6, 1), record(6, 3, selected=0),
                       record(6, 3, selected=STEP * 3), record(6, 3)[:-2], first]:
            with self.subTest(second=second), self.assertRaises(ValueError):
                measure(first, second)

    def test_bracket(self):
        pair = "\n".join((record(5, 1), record(6, 2)))
        for duration in [0, 10, 24]:
            with self.assertRaises(ValueError):
                summarize(pair, START, START + 23, duration, ZONE)


if __name__ == "__main__":
    unittest.main()
