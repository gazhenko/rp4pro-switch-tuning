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


def with_download():
    """Two passes, a long buffer copy and an image download on slot 2.

    Vertex 0 runs 0-10 and fragment 0 10-60. The copy runs 0-65. The download waits for
    fragment 0 and for the copy before it on slot 2: 65-85. Vertex 1 waits for the
    download: 85-95. Fragment 1 runs 95-105.
    Atoms: 1 vertex 0, 2 fragment 0, 3 copy, 4 download, 5 vertex 1, 6 fragment 1.
    """
    jobs = driver['read_jobs']([
        '0 Q 1 16 0 0 0 0 -1',
        '0 Q 2 1 1 1 0 0 -1',
        '0 Q 3 2 0 0 0 0 2',
        '0 Q 4 2 3 1 2 1 2',
        '0 Q 5 16 1 1 4 1 -1',
        '0 Q 6 1 5 1 2 1 -1',
        '0 F 6 0 0 0 0 0 0',
        '10 C 1 0 0 0 0 0 0',
        '60 C 2 0 0 0 0 0 0',
        '65 C 3 0 0 0 0 0 0',
        '85 C 4 0 0 0 0 0 0',
        '95 C 5 0 0 0 0 0 0',
        '105 C 6 0 0 0 0 0 0',
    ])
    for job, cls in zip(jobs, ('pass', 'pass', 'bufcopy-early', 'download', 'pass', 'pass')):
        job['cls'] = cls
    return jobs


def with_fence():
    """A download followed by a buffer download of the same fence, then a pass.

    Vertex 0 runs 0-10 and fragment 0 10-60. The download waits for fragment 0: 60-80.
    The buffer copy stands behind it on slot 2: 80-85. Vertex 1 waits for the copy: 85-95.
    Fragment 1 runs 95-105.
    Atoms: 1 vertex 0, 2 fragment 0, 3 download, 4 buffer copy, 5 vertex 1, 6 fragment 1.
    """
    jobs = driver['read_jobs']([
        '0 Q 1 16 0 0 0 0 -1',
        '0 Q 2 1 1 1 0 0 -1',
        '0 Q 3 2 2 1 0 0 2',
        '0 Q 4 2 3 1 0 0 2',
        '0 Q 5 16 1 1 4 1 -1',
        '0 Q 6 1 5 1 2 1 -1',
        '0 F 6 0 0 0 0 0 0',
        '10 C 1 0 0 0 0 0 0',
        '60 C 2 0 0 0 0 0 0',
        '80 C 3 0 0 0 0 0 0',
        '85 C 4 0 0 0 0 0 0',
        '95 C 5 0 0 0 0 0 0',
        '105 C 6 0 0 0 0 0 0',
    ])
    for job, cls in zip(jobs, ('pass', 'pass', 'download', 'bufcopy-inorder', 'pass', 'pass')):
        job['cls'] = cls
    for i, job in enumerate(jobs):
        job['i'] = i
    return jobs


class Critical(unittest.TestCase):
    def test_what_follows_a_download(self):
        jobs = with_fence()
        replay['prepare'](jobs)
        rows = tool['what_follows'](jobs)
        self.assertEqual(rows['only copies of the same fence and query copies'], [1, 0])
        self.assertEqual(sum(n for n, _ in rows.values()), 1)
        jobs = with_download()
        replay['prepare'](jobs)
        self.assertEqual(tool['what_follows'](jobs)['nothing'], [1, 1])

    def test_download_recorded_last(self):
        jobs = with_fence()
        order = replay['prepare'](jobs)
        self.assertEqual([j['dur'] for j in jobs], [10, 50, 20, 5, 10, 10])
        skip = tool['SKIP_DOWNLOAD']
        # Vertex 1 does not wait for the download itself, so skipping that wait changes
        # nothing: it waits for the copy, which stands behind the download.
        self.assertEqual(max(replay['simulate'](order, skip, False).values()), 105)
        # The copy first: 0-5. The download still waits for fragment 0: 60-80. Vertex 1
        # waits for the copy and vertex 0: 10-20. Fragment 1 waits for the download: 80-90.
        self.assertEqual(tool['download_last'](jobs, order, skip), 90)
        # A schedule with nothing to move is unchanged.
        jobs = with_download()
        order = replay['prepare'](jobs)
        self.assertEqual(tool['download_last'](jobs, order), 105)

    def test_downloads_left_out(self):
        jobs = with_download()
        order = replay['prepare'](jobs)
        self.assertEqual([j['k'] for j in jobs], ['vtc', 'frag', 'cmp', 'cmp', 'vtc', 'frag'])
        self.assertEqual([j['dur'] for j in jobs], [10, 50, 65, 20, 10, 10])
        self.assertEqual(max(replay['simulate'](order, None, False).values()), 105)
        # Vertex 1 now waits for the copy: 65-75. Fragment 1 runs 75-85.
        self.assertEqual(tool['without'](order, 'download'), 85)
        # Vertex 1 waits for nothing on slot 2: 10-20. Fragment 1 follows fragment 0: 60-70.
        self.assertEqual(tool['without'](order, 'download', None, False), 70)
        # The run times are put back.
        self.assertEqual([j['dur'] for j in jobs], [10, 50, 65, 20, 10, 10])
        # Other kinds stay: leaving out the copy only moves the download up. It still
        # waits for fragment 0: 60-80, vertex 1 80-90, fragment 1 90-100.
        self.assertEqual(tool['without'](order, 'bufcopy-early'), 100)
        # Combined with another rule: the download no longer waits for fragment 0 and
        # runs 65-85 after the copy either way, so nothing changes.
        skip = lambda a, x: a['k'] == 'cmp' and x['k'] == 'frag'
        self.assertEqual(max(replay['simulate'](order, skip, False).values()), 105)
        self.assertEqual(tool['without'](order, 'download', skip), 85)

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
