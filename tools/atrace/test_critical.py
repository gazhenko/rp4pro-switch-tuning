"""Critical path and tiler heap depth on a hand-built schedule."""
from pathlib import Path
import runpy
import unittest

root = Path(__file__).resolve().parent
driver = runpy.run_path(str(root / 'jobs.py'))
tool = runpy.run_path(str(root / 'critical.py'))
replay = tool['replay']


def traced():
    """Four passes on two tiler heaps: each vertex job waits for the fragment job two back.

    Run times: vertex 10, 10, 40, 10 and fragment 50, 10, 10, 10. In the trace vertex 0
    runs 0-10, fragment 0 10-60, vertex 1 10-20, fragment 1 60-70, vertex 2 60-100 (held
    by fragment 0), fragment 2 100-110, vertex 3 100-110, fragment 3 110-120.
    Atoms: odd numbers are vertex jobs, even numbers fragment jobs.
    """
    jobs = driver['read_jobs']([
        '0 Q 1 16 0 0 0 0 -1',
        '0 Q 2 1 1 1 0 0 -1',
        '0 Q 3 16 1 1 0 0 -1',
        '0 Q 4 1 3 1 2 1 -1',
        '0 Q 5 16 3 1 2 1 -1',
        '0 Q 6 1 5 1 4 1 -1',
        '0 Q 7 16 5 1 4 1 -1',
        '0 Q 8 1 7 1 6 1 -1',
        '0 F 8 0 0 0 0 0 0',
        '10 C 1 0 0 0 0 0 0',
        '20 C 3 0 0 0 0 0 0',
        '60 C 2 0 0 0 0 0 0',
        '70 C 4 0 0 0 0 0 0',
        '100 C 5 0 0 0 0 0 0',
        '110 C 6 0 0 0 0 0 0',
        '110 C 7 0 0 0 0 0 0',
        '120 C 8 0 0 0 0 0 0',
    ])
    for job in jobs:
        job['cls'] = 'pass'
    return jobs


class Critical(unittest.TestCase):
    def test_run_times(self):
        jobs = traced()
        replay['prepare'](jobs)
        self.assertEqual([j['dur'] for j in jobs], [10, 50, 10, 10, 40, 10, 10, 10])

    def test_critical_path_as_traced(self):
        jobs = traced()
        end, run = tool['critical'](replay['prepare'](jobs))
        # fragment 3, fragment 2, vertex 2, fragment 0, vertex 0
        self.assertEqual(end, 120)
        self.assertEqual(dict(run), {'frag': 70, 'vtc': 50})

    def test_critical_path_without_the_heap_wait(self):
        jobs = traced()
        end, run = tool['critical'](replay['prepare'](jobs),
                                    lambda a, x: a['k'] == 'vtc' and x['k'] == 'frag')
        # fragment 3 80-90, fragment 2 70-80, fragment 1 60-70, fragment 0 10-60, vertex 0
        self.assertEqual(end, 90)
        self.assertEqual(dict(run), {'frag': 80, 'vtc': 10})

    def test_heap_waits_are_found(self):
        jobs = traced()
        waits, frags, usual = tool['heap_waits'](jobs, replay['prepare'](jobs))
        self.assertEqual(usual, 2)
        self.assertEqual(waits, {4: (1, 2), 6: (3, 3)})
        self.assertEqual([f['i'] for f in frags], [1, 3, 5, 7])

    def test_heap_counts(self):
        jobs = traced()
        order = replay['prepare'](jobs)
        self.assertEqual(tool['with_heaps'](jobs, order, 2), 120)
        self.assertEqual(tool['with_heaps'](jobs, order, 3), 90)
        self.assertEqual(tool['with_heaps'](jobs, order, 0), 90)
        # One heap: vertex 2 and 3 wait for the fragment job before their own (vertex 1
        # had no such wait in the trace). Vertex 2 70-110, fragment 2 110-120,
        # vertex 3 120-130, fragment 3 130-140.
        self.assertEqual(tool['with_heaps'](jobs, order, 1), 140)

    def test_heap_counts_with_another_wait_removed(self):
        jobs = traced()
        order = replay['prepare'](jobs)
        # Removing fragment waits on their own vertex jobs is not a real schedule; it
        # checks that the two filters combine. Fragment jobs run 0-50, 50-60, 60-70,
        # 70-80. Vertex 2 still waits for fragment 0: 50-90, then vertex 3 90-100.
        drop = lambda a, x: a['k'] == 'frag' and x['k'] == 'vtc'
        self.assertEqual(tool['with_heaps'](jobs, order, 2, drop), 100)


if __name__ == '__main__':
    unittest.main()
