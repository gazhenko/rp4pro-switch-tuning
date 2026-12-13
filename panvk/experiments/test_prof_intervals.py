"""Check the pairing, time bracket and rate calculation for PanVK logs."""
from datetime import datetime
from pathlib import Path
import runpy
import unittest
from zoneinfo import ZoneInfo

summarize = runpy.run_path(str(Path(__file__).with_name("prof_intervals.py")))["summarize"]
ZONE = ZoneInfo("America/New_York")
START = datetime(2026, 12, 13, 13, tzinfo=ZONE).timestamp()


def pair(second, rate=12, worker=81, pid=19):
    prefix = f"12-13 13:00:{second:06.3f}  {pid}  {worker} I MESA    : "
    return (prefix + f"rp4 ubo copies {rate}/s 1.20 MB/s (avg 128 B) cache hits 0/s word-reads 4/s",
            prefix + "rp4 prof ms/s (calls/s): draw 36.2 (222) beginR 5.0 (50) "
            "submit 55.0 (10) dispatch 5.5 (12) batch 40.0 (100); memsync ioctls 0/s "
            "0.0 MB/s; job ioctls 12/s joins 11/s alloc-stalls 7/s; waits 0.5 (19)")


def measure(*rows):
    return summarize("\n".join(rows), START, START + 23, 20, ZONE)


class Profile(unittest.TestCase):
    def test_weighted_rates_only_for_full_periods(self):
        result = measure(*pair(3, 500), *pair(5, 456), *pair(7, 10),
                         "unrelated", *pair(9.1, 20), *pair(20, 555))
        self.assertEqual((result["intervals"], result["seconds"]), (2, 4.1))
        self.assertEqual(result["copies_s"], 15.12)
        self.assertEqual(result["hits_s"], 0)
        self.assertEqual(result["draws_s"], 222)
        self.assertEqual(result["submit_ms_s"], 55)
        self.assertEqual(result["batches_s"], 100)
        self.assertEqual(result["allocation_misses_s"], 7)

    def test_inconsistent_pairs(self):
        for rows in [pair(5), pair(5)[0:1] + pair(5.02)[1:], pair(5)[1:],
                     pair(5) + pair(7)[:1], pair(5)[:1] + pair(7) + pair(9),
                     pair(5) + pair(7, pid=2), pair(5) + pair(9),
                     pair(5) + pair(7)[:1] + pair(7, worker=2)[1:],
                     pair(7) + pair(5), pair(5) + ("rp4 ubo copies ?",) + pair(7)]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                measure(*rows)

    def test_reporting_thread_can_change_between_intervals(self):
        result = measure(*pair(5), *pair(7, 21, worker=2), *pair(9, 11))
        self.assertEqual((result["intervals"], result["copies_s"]), (2, 16.0))

    def test_bracket(self):
        for duration in (0, 10, 24):
            with self.assertRaises(ValueError):
                summarize("", START, START + 23, duration, ZONE)


if __name__ == "__main__":
    unittest.main()
