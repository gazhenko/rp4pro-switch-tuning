from pathlib import Path
import runpy
import unittest

mod = runpy.run_path(str(Path(__file__).with_name('batches.py')))
analyze = mod['analyze']
ACTIVE = mod['ACTIVE']
AREA = 1024 | (576 << 14) | (5 << 28)


def trace(*items):
    return b''.join(mod['EVENT'].pack(t, 1 if k == 13 else 2, k, 2, arg, 0)
                    for t, (k, arg) in enumerate(items))


queue = (13, 0)
begin = [(21, 7), (23, AREA)]
hard = (102, 515 | ACTIVE)
end = (22, 0)


class Batches(unittest.TestCase):
    def test_cuts_and_natural_boundaries(self):
        data = trace(hard, queue, (100, 128), (101, 128), *begin, hard, end,
                     *begin, (103, 12 | 7 << 8 | 4 << 16), end, *begin, queue, hard)
        got = analyze(data, 128)
        self.assertEqual((got['guest_intervals'], got['passes']), (1, 3))
        self.assertEqual((got['early'], got['limit_in_pass'], got['at_limit']), (1, 1, 1))
        self.assertEqual(got['matching_by_shape'], {'1024x576x5': 1})
        self.assertEqual(got['compute_during_pass'], {'1024x576x5 (12, 7, 4, 0)': 1})

    def test_mismatch_or_partial_pass(self):
        for other in [[(21, 6), (23, AREA)], [(21, 7), (23, AREA + 1)], [(21, 7)], []]:
            data = trace(queue, end, (100, 140), (102, 515), *begin, hard, end, *other, queue)
            got = analyze(data, 0)
            self.assertEqual((got['matching_reopens'], got['limit_in_pass'], got['at_limit']),
                             (0, 1, 2))

    def test_invalid_or_wrong_experiment(self):
        data = trace(queue, (100, 256), *begin, hard, end, queue)
        with self.assertRaises(ValueError):
            analyze(data, 128)
        for invalid in [data[:-1], trace(queue, *begin, end, queue),
                        trace(queue, (100, 100), (101, 100), *begin, hard, end, queue),
                        trace(queue, (100, 100), *begin, hard, *begin, queue),
                        trace(queue, (100, 100), *begin, (102, 515), end, queue)]:
            with self.assertRaises(ValueError):
                analyze(invalid, 0)


if __name__ == '__main__':
    unittest.main()
