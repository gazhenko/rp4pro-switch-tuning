#!/usr/bin/env python3
"""Run with python3 -I harness/test_compare_settings.py."""
from pathlib import Path
import runpy
import unittest

checker = runpy.run_path(str(Path(__file__).with_name('compare_settings.py')))
read = checker['read_settings']
mismatches = checker['mismatches']


class AppliedSettings(unittest.TestCase):
    def test_section_and_enum_changes(self):
        old = read('MC Renderer.fast_gpu_time: High\n-- Cpu.fast_cpu_time: Off')
        new = read('[18] Config LogSettings: MC System.fast_gpu_time: Overclock\n'
                   'LogSettings: -- System.fast_cpu_time: Normal')
        self.assertEqual(old, new)
        self.assertNotEqual(old['System.fast_gpu_time'], 'Boost')
        self.assertEqual(read('-- Renderer.fast_gpu_time: Medium'),
                         read('-- System.fast_gpu_time: Boost'))
        self.assertNotEqual(read('-- Cpu.fast_cpu_time: Fast'),
                            read('-- System.fast_cpu_time: Overclock'))

    def test_required_keys_and_upstream_defaults(self):
        a = dict.fromkeys(checker['REQUIRED'], 'unchanged')
        a['System.fast_gpu_time'] = 'Normal'
        b = a | {'Renderer.frame_gen': 'false'}
        self.assertEqual(mismatches(a, b), [])
        b['System.fast_gpu_time'] = 'Boost'
        self.assertEqual(mismatches(a, b), ['System.fast_gpu_time'])
        del b['Renderer.frame_gen']
        del b['Renderer.nvdec_emulation']
        self.assertEqual(mismatches(a, b), ['Renderer.frame_gen', 'Renderer.nvdec_emulation',
                                            'System.fast_gpu_time'])
        self.assertIn('Core.speed_limit', mismatches({}, {}))

    def test_reject_conflicting_settings(self):
        with self.assertRaises(ValueError):
            read('-- Renderer.fast_gpu_time: Normal\n-- System.fast_gpu_time: Boost')


if __name__ == '__main__':
    unittest.main()
