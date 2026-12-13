"""Verify the temporary np93 draw format and its timing coverage."""
from pathlib import Path
import runpy
import unittest

draw = runpy.run_path(str(Path(__file__).with_name('draw_work.py')))
EVENT = draw['EVENT']


def record(event, phase=2, arg=0, t=10, tid=1):
    return EVENT.pack(t, tid, event, phase, arg, 0)


start = record(5, 0, t=1)
stop = record(5, 0, t=20)
begin = record(21) + record(23, arg=64 | 64 << 14 | 2 << 28)
end = record(22)
indexed = record(0xe000 | (2 << 6) | 5, phase=3, arg=70000)


class Draws(unittest.TestCase):
    def test_indexed_and_indirect(self):
        data = indexed + end + start + begin + indexed + record(4096) + end + stop + begin
        frames, rows = draw['draw_frames'](data)
        self.assertEqual(frames, [(1, ['64x64/2'])])
        stats, = rows[1]
        self.assertEqual((stats['direct'], stats['indirect']), (1, 1))
        for key in ('indexed', 'elements', 'demote', 'instanced', 'with_unread_slots'):
            self.assertEqual(stats[key], 210000)
        self.assertEqual(stats['written_slots_x_elements'], 1050000)
        self.assertEqual(stats['unread_slots_x_elements'], 420000)

    def test_intervening_stages_and_no_input(self):
        frames, rows = draw['draw_frames'](start + begin + record(0x9041, 1, 12) +
                                          record(0x8000, 0, 9) + end + begin + end + stop)
        a, b = rows[1]
        self.assertEqual(len(frames[0][1]), 2)
        self.assertEqual(a['other_stages_or_feedback'], 12)
        self.assertEqual(a['unread_slots_x_elements'], 0)
        self.assertEqual(a['elements'], 12)
        self.assertEqual(a['indexed'], 0)
        self.assertFalse(b)

    def test_late_close_during_composition(self):
        mid = record(5, 0, t=15)
        data = (start + end + begin + indexed + mid + record(18, 0) + end +
                begin + record(0x8000, 1, 3) + stop + end)
        frames, rows = draw['draw_frames'](data)
        self.assertEqual([rows[t][0]['elements'] for t, _ in frames], [210000, 3])
        with self.assertRaises(ValueError):
            draw['draw_frames'](start + begin + indexed + mid + indexed + end + stop)

    def test_invalid_records_and_boundaries(self):
        for middle in (indexed, begin + indexed, begin + end, begin + record(4097) + end,
                       begin + record(0x8040) + end, begin + record(0x8021) + end,
                       begin + record(0x8000, tid=8) + end, begin + begin + indexed + end):
            with self.subTest(middle=middle), self.assertRaises(ValueError):
                draw['draw_frames'](start + middle + stop)

    def test_area_totals_include_absent_intervals(self):
        frames = [(0, ['A']), (3000000, ['A', 'B'])]
        rows = {0: [dict(elements=10)], 3000000: [dict(elements=20), dict(elements=32)]}
        batches = []
        for i, k in enumerate('ccpccppcc'):
            t = i * 1000000
            jobs = [dict(k=slot, q=t, c=t+200000, f=t, ready=t, dep_recs=[])
                    for slot in ('vtc', 'frag')]
            batches.append(dict(kind='compose' if k == 'c' else 'pass', jobs=jobs))
        jobs = [j for b in batches for j in b['jobs']]
        data = draw['report'](jobs, batches, frames, rows)
        self.assertEqual(data['per_interval']['elements'], 31)
        b, a = data['areas']
        self.assertEqual(b['present'], 1)
        self.assertEqual(b['elements'], 16)
        self.assertEqual(b['when_present']['elements_median'], 32)
        self.assertIsNone(a['when_present']['elements_vtc_r'])
        batches[6]['jobs'].pop()
        filtered = draw['report'](jobs, batches, frames, rows)
        self.assertEqual(filtered['measured'], 1)
        self.assertEqual(filtered['per_interval']['elements'], 10)

    def test_correlation(self):
        self.assertEqual(draw['correlation']([1, 2, 3], [4, 3, 2]), -1)
        self.assertIsNone(draw['correlation']([1], [2]))


if __name__ == '__main__':
    unittest.main()
