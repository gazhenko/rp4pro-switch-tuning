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
        spans, wakes = sched.schedule(lines, {2: 'GPU', 3: 'VulkanWorker'})
        self.assertEqual(wakes, 2)
        self.assertEqual(spans['VulkanWorker'], [(10, 12, 16), (16, 20, 23), (30, 31, 35)])

    def test_clip_wait_and_runtime_across_frames(self):
        rows = sched.frame_times([(1, 14, 22), (25, 29, 37)], [5, 10, 20, 30, 40])
        self.assertEqual(list(rows), [(5, 0, 5), (10, 6, 4), (10, 3, 4), (10, 7, 0)])

    def test_missing_events(self):
        with self.assertRaises(ValueError):
            sched.schedule([b'CPU:3 [LOST EVENTS]'], {})


if __name__ == '__main__':
    unittest.main()
