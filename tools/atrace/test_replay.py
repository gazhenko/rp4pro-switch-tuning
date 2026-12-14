"""Verify the what-if replay on small hand-built schedules."""
from pathlib import Path
import runpy
import unittest

root = Path(__file__).resolve().parent
driver = runpy.run_path(str(root / 'jobs.py'))
replay = runpy.run_path(str(root / 'replay.py'))


def traced():
    """Pass A, a buffer copy that waits for A's fragment job, then pass B behind the copy.

    Times in the trace: vertex A 0-10, fragment A 10-60, copy 60-65, vertex B 65-75,
    fragment B 75-95. Atoms: 1 vertex A, 2 fragment A, 3 join of 1 and 2, 4 copy on slot 2,
    5 vertex B, 6 fragment B.
    """
    jobs = driver['read_jobs']([
        '0 Q 1 16 0 0 0 0 -1',
        '0 Q 2 1 1 1 0 0 -1',
        '0 Q 3 0 1 1 2 1 -1',
        '0 Q 4 20016 3 1 0 0 2',
        '0 Q 5 16 4 1 1 1 -1',
        '0 Q 6 1 5 1 2 1 -1',
        '0 F 6 0 0 0 0 0 0',
        '10 C 1 0 0 0 0 0 0',
        '60 C 2 0 0 0 0 0 0',
        '60 C 3 0 0 0 0 0 0',
        '65 C 4 0 0 0 0 0 0',
        '75 C 5 0 0 0 0 0 0',
        '95 C 6 0 0 0 0 0 0',
    ])
    for job, kind in zip(jobs, ['pass', 'pass', 'nosite', 'bufcopy-inorder', 'pass', 'pass']):
        job['cls'] = kind
    return jobs


class Replay(unittest.TestCase):
    def test_slots_and_run_times(self):
        jobs = traced()
        replay['prepare'](jobs)
        self.assertEqual([j['k'] for j in jobs], ['vtc', 'frag', 'dep', 'cmp', 'vtc', 'frag'])
        self.assertEqual([j['dur'] for j in jobs], [10, 50, 0, 5, 10, 20])

    def test_unchanged_schedule_reproduces_the_trace(self):
        jobs = traced()
        order = replay['prepare'](jobs)
        end = replay['simulate'](order)
        self.assertEqual([end[j['i']] for j in jobs], [j['c'] for j in jobs])

    def test_copy_without_the_fragment_wait(self):
        jobs = traced()
        order = replay['prepare'](jobs)
        drop = dict(replay['SCENARIOS'])['in-order buffer copies skip fragment waits']
        end = replay['simulate'](order, drop)
        # The copy follows vertex A only: 10-15. Vertex B runs 15-25 beside fragment A.
        # Fragment B still waits for fragment A on its own slot: 60-80.
        self.assertEqual([end[j['i']] for j in jobs], [10, 60, 60, 15, 25, 80])

    def test_other_kinds_keep_their_waits(self):
        jobs = traced()
        jobs[3]['cls'] = 'dispatch'
        order = replay['prepare'](jobs)
        drop = dict(replay['SCENARIOS'])['all buffer copies skip fragment waits']
        end = replay['simulate'](order, drop)
        self.assertEqual(end[jobs[5]['i']], 95)

    def test_send_times_can_be_ignored(self):
        jobs = traced()
        # Pass B reached the driver late: vertex B 200-210, fragment B 210-230.
        for job, (ready, done) in zip(jobs[4:], ((200, 210), (210, 230))):
            job['f'] = 200
            job['ready'] = ready
            job['c'] = done
        order = replay['prepare'](jobs)
        self.assertEqual(max(replay['simulate'](order, None, True).values()), 230)
        self.assertEqual(max(replay['simulate'](order, None, False).values()), 95)

    def test_dispatches_join_the_copies(self):
        jobs = traced()
        order = replay['prepare'](jobs)
        scenarios = dict(replay['SCENARIOS'])
        copies = replay['simulate'](order, scenarios['all buffer copies skip fragment waits'])
        jobs = traced()
        jobs[3]['cls'] = 'dispatch'
        order = replay['prepare'](jobs)
        only_copies = scenarios['buffer and query copies skip fragment waits']
        with_dispatches = scenarios['those and compute dispatches skip fragment waits']
        self.assertEqual(replay['simulate'](order, only_copies)[jobs[5]['i']], 95)
        self.assertEqual(replay['simulate'](order, with_dispatches)[jobs[5]['i']],
                         copies[jobs[5]['i']])
        self.assertLess(copies[jobs[5]['i']], 95)

    def test_sent_before_done(self):
        jobs = traced()
        jobs[3]['cls'] = 'download'
        self.assertEqual(replay['sent_before_done'](jobs, 'download'), (1, 0))
        for job in jobs[4:]:
            job['f'] = 30  # pass B was sent while the download, done at 65, was still queued
        self.assertEqual(replay['sent_before_done'](jobs, 'download'), (1, 1))
        for job in jobs[4:]:
            job['f'] = 200
        self.assertEqual(replay['sent_before_done'](jobs, 'download'), (1, 0))

    def test_call_site_kinds(self):
        kind = replay['classify']
        self.assertEqual(kind(None), 'nosite')
        self.assertEqual(kind('CopyBuffer <- Vulkan::BufferCacheRuntime::CopyBuffer <- '
                              'void Vulkan::Scheduler::Record<x>'), 'bufcopy-inorder')
        self.assertEqual(kind('CopyBuffer <- Vulkan::BufferCacheRuntime::CopyBuffer <- '
                              'Vulkan::Scheduler::TypedCommand<x>'), 'bufcopy-early')
        self.assertEqual(kind('Dispatch <- Vulkan::RasterizerVulkan::DispatchCompute'), 'dispatch')
        self.assertEqual(kind('BlitImage <- Vulkan::PresentManager::CopyToSwapchainImpl'), 'present')
        self.assertEqual(kind('something else'), 'other')


if __name__ == '__main__':
    unittest.main()
