"""Check the actual Android ARM64 priority branch with a fake calling thread."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


DRIVER = r"""
#include <cassert>
#include <cstddef>
#include <vector>
struct Setting {
    bool enabled{};
    bool GetValue() const { return enabled; }
};
namespace Settings {
struct { Setting rp4_guest_priority; } values;
}
#ifndef PRIO_PROCESS
constexpr int PRIO_PROCESS = 0;
#endif
#define getpriority fake_getpriority
#define setpriority fake_setpriority
static int old_nice, minimum;
static std::vector<int> requests;
int getpriority(int kind, int who) {
    assert(kind == PRIO_PROCESS && who == 0);
    return old_nice;
}
int setpriority(int kind, int who, int value) {
    assert(kind == PRIO_PROCESS && who == 0 && value < old_nice);
    requests.push_back(value);
    return value >= minimum ? 0 : -1;
}
#define LOG_WARNING(...) ((void)0)
void start(bool is_multicore, std::size_t core) {
@CODE@
}
void check(int core, int current, int limit, std::vector<int> expected,
           bool multi=true, bool enabled=true) {
    requests.clear();
    old_nice = current;
    minimum = limit;
    Settings::values.rp4_guest_priority.enabled = enabled;
    start(multi, core);
    assert(requests == expected);
}
int main() {
    for (int i=0; i<3; ++i) {
        check(i, 0, -16, {-16});
        check(i, -4, -16, {-16});
        check(i, -16, -16, {});
        check(i, -18, -20, {});
        check(i, 0, -4, {-16, -4});
        check(i, 0, 0, {-16, -4});
        check(i, -8, -8, {-16});
        check(i, 0, -16, {}, true, false);
        check(i, 0, -16, {}, false, true);
    }
    check(3, 0, -16, {});
}
"""


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the patched source')
class Priority(unittest.TestCase):
    def test_app_thread(self):
        cpp = (Path(os.environ['EDEN_SRC']) / 'src/core/cpu_manager.cpp').read_text()
        start = cpp.index('if (is_multicore && core < 3 && Settings::values.rp4_guest_priority')
        branch = cpp[start:cpp.index('#endif', start)]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'thread'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-x', 'c++', '-',
                            '-o', str(exe)], input=DRIVER.replace('@CODE@', branch),
                           text=True, check=True)
            subprocess.run([exe], check=True, timeout=5)


if __name__ == '__main__':
    unittest.main()
