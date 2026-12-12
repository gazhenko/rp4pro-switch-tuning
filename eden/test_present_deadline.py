"""Run the actual deadline function in the Eden patch with a synthetic clock."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class PresentDeadlineTest(unittest.TestCase):
    def test_android_30fps_deadlines(self):
        patch = Path(__file__).with_name('rp4-tuning.diff').read_text()
        start = patch.index('+constexpr auto Rp4PresentDeadline(')
        end = patch.index('\n+}\n', start) + 3
        function = '\n'.join(line[1:] for line in patch[start:end].splitlines())
        code = """
#include <algorithm>
#include <cassert>
#include <chrono>

""" + function + """
int main() {
    using namespace std::chrono;
    constexpr nanoseconds t{1'000'000'000 / 30};
    nanoseconds next{};

    // First frame is immediate. Early frames wait and mildly late frames
    // keep the original phase for the next presentation.
    assert(Rp4PresentDeadline(5*t, next) == 5*t);
    assert(Rp4PresentDeadline(6*t - 6ms, next) == 6*t);
    assert(Rp4PresentDeadline(7*t + 8ms, next) == 7*t + 8ms);
    assert(Rp4PresentDeadline(8*t - 4ms, next) == 8*t);

    // A large stall, long pause or excessively early deadline resets the phase.
    assert(Rp4PresentDeadline(9*t + 19ms, next) == 9*t + 19ms);
    assert(Rp4PresentDeadline(10*t + 10ms, next) == 10*t + 19ms);
    assert(Rp4PresentDeadline(100*t, next) == 100*t);
    assert(Rp4PresentDeadline(101*t, next) == 101*t);
    next = 105*t;
    assert(Rp4PresentDeadline(102*t, next) == 102*t);
}
"""
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'pacing'
            subprocess.run([os.environ.get('CXX', 'c++'), '-x', 'c++', '-std=c++20',
                            '-o', binary, '-'], input=code, text=True, check=True)
            subprocess.run([binary], check=True)


if __name__ == '__main__':
    unittest.main()
