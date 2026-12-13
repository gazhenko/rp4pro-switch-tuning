"""Checks for sampling boundaries and the shader pair summaries."""
from datetime import datetime
from pathlib import Path
import runpy
import unittest
from zoneinfo import ZoneInfo

tool = runpy.run_path(str(Path(__file__).with_name("vs_samples.py")))
ZONE = ZoneInfo("America/New_York")
T0 = datetime(2026, 12, 13, 13, tzinfo=ZONE).timestamp()
NORMAL = "48/48/0/0/80/80"
ALT = "32/32/0/0/16/32"


def sample(t, index, *, calls=None, worker=91, pid=99, words=12, pair=None):
    stats = pair or f"{NORMAL} {ALT} {ALT} {NORMAL}"
    return (f"12-13 13:00:{t:06.3f}  {pid}  {worker} I MESA    : rp4: vs sample "
            f"{index}/{calls or 100 * index} 5 256 2 {words} {stats}")


def read(*rows):
    return tool["samples"]("\n".join(rows), T0, T0 + 23, 20, ZONE)


class VertexSamples(unittest.TestCase):
    def test_window_and_workers(self):
        rows = read(sample(3, 1), sample(4, 2), sample(8, 3), "other message",
                    sample(8, 1, worker=92), sample(20, 4))
        totals = tool["summarize"](rows)
        self.assertEqual(totals["selected_draws"], 3)
        self.assertEqual(totals["selected_inputs"], 1536)
        self.assertEqual(totals["selected_words"], 36)
        self.assertEqual(totals["position_to_full_inputs"], 1536)
        self.assertEqual(totals["varying_to_half_inputs"], 1536)
        self.assertEqual(totals["position_fewer_ls_inputs"], 1536)
        self.assertEqual(totals["varying_higher_cost_inputs"], 1536)

    def test_skip(self):
        rows = read(sample(6, 1, words=0, pair=" ".join([NORMAL] * 4)), sample(7, 2))
        totals = tool["summarize"](rows, 513)
        self.assertEqual(totals["inputs"], 1024)
        self.assertEqual(totals["eligible_inputs"], 512)
        self.assertEqual(totals.get("selected_inputs", 0), 0)

    def test_same_draws(self):
        def compare(*rows):
            return tool["compare_counts"]("\n".join(rows), T0, T0 + 23, 20, ZONE)

        def marker(t, n):
            return (f"12-13 13:00:{t:06.3f}  99  91 I MESA    : rp4: dual draws "
                    f"{n * 131072}/{n * 262144} inputs {n * 8}/{n * 10} "
                    f"words {n * 2}/{n * 5}")

        start = marker(3.01, 1)
        end = marker(19.99, 2)
        rows = compare(sample(3.01, 1), start, sample(3.01, 2),
                       sample(19.99, 3).replace("256 2", "128 2"), end, sample(19.99, 4))
        self.assertEqual(rows["draws"]["sample_eligible"], 2)
        self.assertEqual(rows["draws"]["sample_pct"], 50)
        self.assertEqual(rows["inputs"]["sample_pct"], 66.67)
        self.assertEqual(rows["inputs"]["pct"], 80)
        self.assertEqual(rows["words"]["sample_selected"], 12)
        self.assertEqual(rows["other_worker_samples"], 0)
        rows = compare(start, sample(3.01, 1), sample(4, 1, worker=92), end)
        self.assertEqual(rows["draws"]["sample_eligible"], 1)
        self.assertEqual(rows["other_worker_samples"], 1)
        with self.assertRaises(ValueError):
            compare(start, sample(4, 2, worker=92), end)
        with self.assertRaises(ValueError):
            compare(start, sample(5, 2), marker(6, 3))

    def test_study(self):
        pair = f"{NORMAL} {ALT} {NORMAL} {NORMAL}"
        big = sample(5, 1, pair=pair).replace("256 2", "1024 2")
        small = sample(6, 2, pair=pair).replace("256 2", "64 2")
        none = sample(7, 3, words=0, pair=" ".join([NORMAL] * 4))
        result = tool["study"](read(big, small, none), cutoffs=(256, 4096))
        # Position drops from 5 to 2 estimated cycles. Varying stays at 5.
        self.assertEqual(result["cycles_per_input"], 10)
        self.assertEqual(result["promoted_cycles_per_input"], 7.57)
        self.assertEqual(result["saved_pct_if_all_promoted"], 24.29)
        self.assertEqual(result["words_per_eligible_draw"], 12)
        self.assertEqual(result["cutoffs"]["256"],
                         {"draws_pct": 50, "words_pct": 50, "saving_pct": 94.12, "best_words_pct": 50})
        self.assertEqual(result["cutoffs"]["4096"]["saving_pct"], 0)
        with self.assertRaises(ValueError):
            tool["study"](read(none))

    def test_gaps_or_malformed_records(self):
        for rows in [[sample(4, 1), sample(5, 3)], [sample(4, 1), sample(5, 2, calls=5)],
                     [sample(4, 1), sample(5, 2, pid=32)], [sample(4, 0)],
                     [sample(4, 1, words=0)], [sample(7, 1), sample(6, 2)],
                     [sample(2, 1), sample(20, 2)], [sample(7, 1, pair="invalid")]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                read(*rows)


if __name__ == "__main__":
    unittest.main()
