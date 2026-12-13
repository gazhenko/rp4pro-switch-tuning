#!/usr/bin/env python3
"""Check Eden's applied RP4 settings in a single game log from each build."""
import argparse
from pathlib import Path
import re

SETTING = re.compile(r'(?:^|LogSettings: )[M-][C-] ((?:Core|Cpu|Renderer|System)\.\w+): (.*)$')
REQUIRED = {
    'Core.speed_limit', 'Core.use_speed_limit', 'Cpu.cpu_backend',
    'Cpu.rp4_guest_spins', 'Cpu.rp4_guest_priority', 'Renderer.resolution_setup',
    'Renderer.max_anisotropy', 'Renderer.scaling_filter', 'Renderer.nvdec_emulation',
    'Renderer.gpu_accuracy', 'Renderer.frame_pacing_mode', 'Renderer.rp4_ubo_stream',
    'Renderer.use_asynchronous_shaders', 'System.use_docked_mode',
    'System.fast_gpu_time', 'System.fast_cpu_time',
}


def normalize(key, value):
    # Values are emulated tick divisors. Hardware frequencies are measured separately.
    if key == 'Renderer.fast_gpu_time':
        return 'System.fast_gpu_time', {'High': 'Overclock', 'Medium': 'Boost'}.get(value, value)
    if key == 'Cpu.fast_cpu_time':
        return 'System.fast_cpu_time', 'Normal' if value == 'Off' else 'legacy ' + value
    return key, value


def read_settings(text):
    settings = {}
    for line in text.splitlines():
        match = SETTING.search(line)
        if match:
            key, value = normalize(*match.groups())
            if key in settings and settings[key] != value:
                raise ValueError('Multiple settings for ' + key)
            settings[key] = value
    return settings


def mismatches(old, new):
    # Compare all shared keys plus required and tuning keys even if absent.
    keys = REQUIRED | (old.keys() & new.keys())
    keys.update(k for k in old.keys() | new.keys() if '.rp4_' in k)
    errors = [key for key in keys if key not in old or key not in new or old[key] != new[key]]
    if new.get('Renderer.frame_gen') != 'false' or old.get('Renderer.frame_gen', 'false') != 'false':
        errors.append('Renderer.frame_gen')
    return sorted(set(errors))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('nightly', type=Path)
    args = parser.parse_args()
    a, b = [read_settings(path.read_text(errors='replace')) for path in (args.release, args.nightly)]
    problems = mismatches(a, b)
    if problems:
        raise SystemExit('Missing or different applied settings: ' + ', '.join(problems))
    print(f'{len(a.keys() & b.keys())} shared settings match. Frame generation is off.')
