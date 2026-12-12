import importlib.util
import unittest
from pathlib import Path


spec = importlib.util.spec_from_file_location('scheduling', Path(__file__).with_name('scheduling.py'))
sched = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sched)


def event(us, name, details):
    return f'    GPU-2 (1) [002] d..2 0.{us:06d}: sched_{name}: {details}'.encode()


def switch(us, prev, state, nxt):
    return event(us, 'switch', f'prev_comm=GPU prev_pid={prev} prev_prio=120 prev_state={state} '
                                f'==> next_comm=VulkanWorker next_pid={nxt} next_prio=120')


class TestScheduling(unittest.TestCase):
    def test_preemption_and_sleep(self):
        lines = [
            event(10, 'waking', 'comm=VulkanWorker pid=3 prio=120 target_cpu=004'),
            switch(12, 2, 'S', 3), switch(16, 3, 'R+', 8),
            switch(20, 8, 'S', 3), switch(23, 3, 'S', 8),
            event(30, 'waking', 'comm=VulkanWorker pid=3 prio=120 target_cpu=004'),
            switch(31, 8, 'S', 3), switch(35, 3, 'S', 8),
        ]
        delays = {'GPU': [], 'VulkanWorker': []}
        spans, wakes = sched.schedule(lines, {2: 'GPU', 3: 'VulkanWorker'}, delays)
        self.assertEqual(wakes, 2)
        self.assertEqual(spans['VulkanWorker'], [(10, 12, 16), (16, 20, 23), (30, 31, 35)])
        self.assertEqual(delays['VulkanWorker'], [(10, 12, 'wake'), (16, 20, 'preempt'), (30, 31, 'wake')])

    def test_dispatches_include_only_whole_waits_and_count_long_waits_once(self):
        rows = [(0, 110, 'wake'), (100, 600, 'wake'), (600, 1099, 'preempt'),
                (1100, 1730, 'preempt'), (1780, 1810, 'wake')]
        self.assertEqual(sched.dispatch_totals(rows, 100, 1800),
                         {'wake': [1, 500], 'preempt': [2, 1129], 'long': [2, 1130]})

    def test_clip_wait_and_runtime_across_frames(self):
        rows = sched.frame_times([(1, 14, 22), (25, 29, 37)], [5, 10, 20, 30, 40])
        self.assertEqual(list(rows), [(5, 0, 5), (10, 6, 4), (10, 3, 4), (10, 7, 0)])

    def test_missing_events(self):
        with self.assertRaises(ValueError):
            sched.schedule([b'CPU:3 [LOST EVENTS]'], {})


if __name__ == '__main__':
    unittest.main()
