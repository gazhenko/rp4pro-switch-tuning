"""Verify order, trace boundaries and overlapping GPU job accounting."""
from pathlib import Path
import runpy
import unittest

root = Path(__file__).resolve().parent
driver = runpy.run_path(str(root / 'jobs.py'))
cost = runpy.run_path(str(root / 'pass_cost.py'))
EVENT = cost['EVENT']


class Chains(unittest.TestCase):
    def test_recycled_address_and_edges(self):
        jobs = [dict(jc=n) for n in [9, 1, 4, 2, 1, 4]]
        batches = [dict(keys=keys, site=i, jobs=[])
                   for i, keys in enumerate(([1, 4], [2], [1, 4], [7]))]
        stats = driver['join'](jobs, batches)
        self.assertEqual(stats, dict(matched=5, unmatched_queued=1, unmatched_batch_keys=1,
                                     different_from_last_site=2))
        self.assertEqual([job.get('site') for job in jobs], [None, 0, 0, 1, 2, 2])
        self.assertIs(batches[0]['jobs'][0], jobs[1])

    def test_registration_and_submission(self):
        jobs = driver['read_jobs']([
            '1 Q 1 4 0 0 0 0 0', '1 J 1 aa 0 0 0 0 0',
            '2 Q 2 1 1 1 0 0 0', '2 J 2 bb 0 0 0 0 0', '3 F 2 0 0 0 0 0 0',
            '4 C 1 0 0 0 0 0 0', '5 Q 1 4 0 0 0 0 2', '5 J 1 aa 0 0 0 0 0',
            '6 F 1 0 0 0 0 0 0', '7 C 1 0 0 0 0 0 0', '8 C 2 0 0 0 0 0 0',
        ])
        self.assertEqual([r['k'] for r in jobs], ['vtc', 'frag', 'cmp'])
        self.assertEqual([r['ready'] for r in jobs], [3, 4, 6])
        self.assertIs(jobs[1]['dep_recs'][0], jobs[0])
        self.assertEqual(jobs[0]['jc'], 0xaa)

    def test_ambiguous_or_broken(self):
        for a, b in (([], []), ([1, 1, 1], [1, 1]), ([1, 2, 3], [1, 7, 3]),
                     ([1, 2, 3], [1, 2, 4, 3])):
            with self.assertRaises(ValueError):
                driver['alignment'](a, b)


class RenderTime(unittest.TestCase):
    def test_boundaries(self):
        def mark(t, k, p=2, arg=0):
            return EVENT.pack(t, 1, k, p, arg, 0)
        d = mark(1, 5, 0) + mark(2, 21) + mark(3, 23, 2, 720 | 720 << 14 | 1 << 28)
        self.assertEqual(cost['eden_frames'](d + mark(4, 5, 0)), [(1, ['720x720/1'])])
        for bad in (d + mark(4, 25), d + mark(4, 23),
                    d + mark(4, 21) + mark(5, 5, 0), d[:-1]):
            with self.assertRaises(ValueError):
                cost['eden_frames'](bad)

    def test_unique_pattern(self):
        batches = [dict(kind='compose' if k == 'c' else 'pass') for k in 'ccpccppcc']
        frames = [(1, [1]), (2, [1, 2])]
        self.assertEqual(len(cost['bind_frames'](frames, batches)), 2)
        for other, sequence in ((frames*2, batches), (frames[::-1], batches),
                                (frames, batches[1:]), (frames, batches[:-2])):
            with self.assertRaises(ValueError):
                cost['bind_frames'](other, sequence)

    def test_slot_overlap_and_missing_dependency(self):
        def job(slot, done, ready, flush, deps=None):
            return dict(k=slot, c=done, ready=ready, f=flush, dep_recs=deps or [])
        jobs = [job('vtc', 10, 2, 2), job('frag', 12, 10, 2),
                job('vtc', 20, 15, 8), job('frag', 24, 20, 16),
                job('vtc', 27, 18, 17), job('vtc', 28, 22, 22, [None])]
        cost['time_slots'](jobs)
        self.assertEqual([j['observed'] for j in jobs[2:5]], [5, 4, 7])
        self.assertEqual([j['gap'] for j in jobs[2:5]], [5, 4, 0])
        self.assertNotIn('observed', jobs[5])

    def test_measure_only_complete_intervals(self):
        def pair(t):
            return [dict(k=k, q=t, c=t+500000, f=t, ready=t, dep_recs=[])
                    for k in ('vtc', 'frag')]
        batches = [dict(kind='compose' if x == 'c' else 'pass', jobs=pair(i * 1000000))
                   for i, x in enumerate('ccpccppcc')]
        jobs = [j for b in batches for j in b['jobs']]
        frames = [(0, ['X']), (3000000, ['X', 'Y'])]
        out = cost['measure'](jobs, batches, frames)
        self.assertEqual(out['measured_intervals'], 2)
        self.assertEqual(out['areas'][0]['vtc_ms'], 0.5)
        self.assertEqual(out['areas'][1]['frag_ms'], 0.25)
        self.assertEqual(out['areas'][1]['intervals_present'], 1)
        batches[6]['jobs'].pop()
        out = cost['measure'](jobs, batches, frames)
        self.assertEqual(out['measured_intervals'], 1)
        self.assertEqual(len(out['areas']), 1)


if __name__ == '__main__':
    unittest.main()
