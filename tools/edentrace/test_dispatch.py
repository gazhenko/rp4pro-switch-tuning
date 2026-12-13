"""Offline checks for thread attribution and dispatch boundaries."""
from pathlib import Path
import runpy
import unittest

dispatch = runpy.run_path(str(Path(__file__).with_name('dispatch.py')))


def record(cpu, us, src, dst, state='S', irq=False):
    flags = 'd.h1' if irq else 'd..1'
    prefix = f'thread-{src} (101) [{cpu:03}] {flags} 30.{us:06}: sched_'
    if state == 'wake':
        return (prefix + f'waking: comm=x pid={dst} prio=120 target_cpu=004').encode()
    return (prefix + f'switch: prev_pid={src} prev_prio=120 prev_state={state} ==> '
            f'next_comm=y next_pid={dst} next_prio=120').encode()


class DispatchTest(unittest.TestCase):
    def analyze(self, rows):
        roles = dispatch['roles']('123 [CPUCore_0]\n456 [WorkerDraw]\n789 [CPUCore_1]')
        return dispatch['analyze'](*dispatch['events'](rows, roles))

    def test_migration_and_preemption(self):
        data = self.analyze([record(4, 10, 0, 123), record(5, 20, 0, 456),
                             record(4, 50, 123, 789), record(4, 100, 789, 123, 'wake'),
                             record(5, 130, 456, 0), record(5, 140, 0, 123),
                             record(5, 150, 123, 456, 'R+'), record(5, 161, 456, 123),
                             record(5, 180, 123, 0)])['CPUCore_0']
        self.assertEqual(data['stats']['ready_us'], 51)
        self.assertEqual(data['stats']['migrated'], 1)
        self.assertEqual(data['stats']['preemptions'], 1)
        self.assertEqual(data['stats']['wakes_within_50us'], 1)
        self.assertEqual(data['stats']['ready_after_short_sleep_us'], 40)
        self.assertEqual(data['wake_sources'], {'CPUCore_1': 1})
        self.assertEqual(data['eventual_cpu_while_ready_us'], {'VulkanWorker': 41, 'idle': 10})

    def test_interrupt_is_not_a_game_thread_wake(self):
        data = self.analyze([record(4, 2, 0, 123), record(4, 10, 123, 789),
                             record(4, 80, 789, 123, 'wake', irq=True),
                             record(4, 90, 789, 123)])['CPUCore_0']
        self.assertEqual(data['wake_sources'], {'irq': 1})
        self.assertEqual(data['stats']['wakes_within_50us'], 0)

    def test_wake_windows_exclude_preemptions_and_partial_dispatches(self):
        spans = {4: [(100, 1000, 'idle')]}
        waits = {'CPUCore_1': [
            (60, 95, 115, 4, 4, 'irq'),
            (110, 118, 148, 4, 5, 'CPUCore_0'),
            (170, 179, 185, 4, 4, 'CPUCore_0'),
            (230, 230, 340, 4, 5, 'preempt'),
            (380, 412, 500, 4, 5, 'irq'),
            (515, 548, 555, 4, 4, 'vi'),
            (610, 660, 690, 4, 4, 'CPUCore_0'),
            (712, 763, 814, 4, 5, 'CPUCore_2'),
        ]}
        old = dispatch['analyze'](spans, waits)['CPUCore_1']
        result = dispatch['analyze'](spans, waits, windows=True)['CPUCore_1']
        buckets = result.pop('wake_windows_us')
        self.assertEqual(result, old)
        self.assertEqual(buckets['0-8'], {'wakes': 1, 'ready_us': 30, 'migrations': 1})
        self.assertEqual(buckets['9-16']['wakes'], 1)
        self.assertEqual(buckets['17-32']['ready_us'], 88)
        self.assertEqual(buckets['33-50']['wakes'], 2)
        self.assertEqual(buckets['51+']['ready_us'], 51)
        self.assertEqual(sum(v['wakes'] for v in buckets.values()), 6)
        self.assertEqual(sum(v['ready_us'] for k, v in buckets.items() if k != '51+'),
                         result['stats']['ready_after_short_sleep_us'])

    def test_refuse_truncated_and_ambiguous_captures(self):
        with self.assertRaises(ValueError):
            self.analyze([b'LOST EVENTS'])
        with self.assertRaises(ValueError):
            self.analyze([record(4, 0, 0, 123), record(4, 10, 456, 123)])
        with self.assertRaises(ValueError):
            dispatch['roles']('12 [VulkanWorker]\n13 [WorkerDraw]')


if __name__ == '__main__':
    unittest.main()
