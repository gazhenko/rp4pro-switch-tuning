"""Compare both versions of the JM slot routines embedded in 6g-slots.patch.

The harness serializes operations, stubs event delivery and uses simulated time.
It checks ownership and return values. It cannot test thread races or kernel I/O.
"""
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest


def routines(keep, prefix):
    patch = Path(__file__).with_name("6g-slots.patch").read_text().splitlines()
    lines = [line[1:] for line in patch[2:] if not line or line[0] in " " + keep]
    src = "\n".join(lines)
    names = ["atom_alloc_try", "atom_process_event_locked", "wait_atom",
             "kmod_atom_release", "kmod_atom_serial", "kmod_atom_pending"]
    if keep == "+":
        names.insert(0, "atom_find_locked")
    result = []
    for name in names:
        start = src.index("\nkbase_" + name + "(")
        first = src.rindex("\n", 0, start) + 1
        end = src.index("\n}", start) + 2
        result.append(src[first:end])
    return re.sub(r"\bkbase_(?=(?:" + "|".join(names) + r")\()",
                  prefix + "_", "\n".join(result))


HEADER = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#define KBASE_MAX_ATOMS 256
#define STATIC_ASSERT(c) _Static_assert((c), #c)
#define MIN2(x,y) ((x)<(y)?(x):(y))
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define BASE_JD_EVENT_DONE 1
#define container_of(p,t,m) ((t *)((char *)(p) - offsetof(t,m)))
#define rp4_at_rec(...) ((void)0)
#define mesa_loge(...) ((void)0)
#define kbase_rp4_dump_chain(...) ((void)0)
struct pan_kmod_dev { int unused; };
struct pan_kmod_bo { int unused; };
struct base_jd_event_v2 { uint8_t atom_number; unsigned event_code; };
struct kbase_atom_slot {
    uint64_t atom_number;
    struct pan_kmod_bo *bos[8];
    uint32_t nbo, core_req;
    bool completed, errored, busy_counted;
    uint32_t waiters;
    uint64_t serial, jc;
};
struct kbase_kmod_dev {
    struct pan_kmod_dev base;
    bool is_csf, atoms_lock, atom_failed[256];
    unsigned last_event_code[256], last_done_atom_ctx[256], last_done_code_ctx[256];
    struct kbase_atom_slot atoms[256];
    uint64_t next_atom_number, next_atom_serial, busy_ns, busy_start_ns;
    unsigned busy_inflight;
};
static unsigned kbase_rp4_alloc_stalls;
static void simple_mtx_lock(bool *m) { assert(!*m); *m = true; }
static void simple_mtx_unlock(bool *m) { assert(*m); *m = false; }
static int64_t os_time_get_nano(void) { return 100; }
static int64_t os_time_get_absolute_timeout(int64_t t) { return t + 100; }
static void kbase_pend_flush(struct kbase_kmod_dev *kd) { assert(!kd->atoms_lock); }
static int kbase_drain_events(struct kbase_kmod_dev *kd, int wait) {
    assert(!kd->atoms_lock);
    return wait ? -1 : 0;
}
"""

SCHEDULE = r"""
static struct kbase_kmod_dev a, b;
static uint32_t rng = 497;
static unsigned next(void) {
    rng = rng * 1664525u + 1013904223u;
    return rng >> 8;
}
static void check(void) {
    assert(!a.atoms_lock && !b.atoms_lock);
    assert(a.next_atom_number == b.next_atom_number);
    assert(a.next_atom_serial == b.next_atom_serial);
    assert(a.busy_inflight == b.busy_inflight && a.busy_ns == b.busy_ns);
    assert(!b.atoms[0].atom_number);
    bool seen[256] = {false};
    for (unsigned i = 0; i < 256; ++i) {
        assert(a.atom_failed[i] == b.atom_failed[i]);
        assert(a.last_event_code[i] == b.last_event_code[i]);
        assert(a.last_done_atom_ctx[i] == b.last_done_atom_ctx[i]);
        assert(a.last_done_code_ctx[i] == b.last_done_code_ctx[i]);
        struct kbase_atom_slot *s = &a.atoms[i];
        if (!s->atom_number) continue;
        unsigned n = s->atom_number;
        assert(n < 256 && !seen[n]);
        seen[n] = true;
        struct kbase_atom_slot *t = &b.atoms[n];
        assert(t->atom_number == n && s->serial == t->serial);
        assert(s->completed == t->completed && s->errored == t->errored);
        assert(s->busy_counted == t->busy_counted && s->waiters == t->waiters);
        assert(s->core_req == t->core_req && s->nbo == t->nbo);
        for (unsigned j = 0; j < s->nbo; ++j)
            assert(s->bos[j] == t->bos[j]);
    }
    for (unsigned i = 0; i < 256; ++i)
        assert(seen[i] == !!b.atoms[i].atom_number);
}
static unsigned allocate(bool no_waiter, bool cancel) {
    static struct pan_kmod_bo bufs[12];
    struct pan_kmod_bo *refs[12];
    for (int i = 0; i < 12; ++i) refs[i] = bufs + i;
    unsigned count = next() % 13, core = next(), stalls = kbase_rp4_alloc_stalls;
    struct kbase_atom_slot *s = old_atom_alloc_try(&a, refs, count, core, no_waiter);
    assert(kbase_rp4_alloc_stalls == stalls + !s);
    struct kbase_atom_slot *t = new_atom_alloc_try(&b, refs, count, core, no_waiter);
    assert(!!s == !!t && kbase_rp4_alloc_stalls == stalls + 2 * !s);
    if (!s) return 0;
    unsigned n = s->atom_number;
    assert(n && n < 256 && t == &b.atoms[n] && t->atom_number == n);
    if (cancel) {
        s->atom_number = t->atom_number = 0;
    } else {
        s->busy_counted = t->busy_counted = true;
        ++a.busy_inflight;
        ++b.busy_inflight;
    }
    return n;
}
static void event(uint8_t n, bool error) {
    struct base_jd_event_v2 ev = {n, error ? 2 : BASE_JD_EVENT_DONE};
    simple_mtx_lock(&a.atoms_lock);
    old_atom_process_event_locked(&a, &ev);
    simple_mtx_unlock(&a.atoms_lock);
    simple_mtx_lock(&b.atoms_lock);
    new_atom_process_event_locked(&b, &ev);
    simple_mtx_unlock(&b.atoms_lock);
}
static void release(uint64_t n) {
    errno = 0;
    old_kmod_atom_release(&a.base, n);
    int error = errno;
    errno = 0;
    new_kmod_atom_release(&b.base, n);
    assert(error == errno);
}
static bool wait_for(uint64_t n, int64_t t) {
    errno = 0;
    bool result = old_wait_atom(&a, n, t);
    int error = errno;
    errno = 0;
    bool actual = new_wait_atom(&b, n, t);
    assert(error == errno && result == actual);
    return actual;
}
static void queries(uint64_t n) {
    uint64_t serial = old_kmod_atom_serial(&a.base, n);
    assert(serial == new_kmod_atom_serial(&b.base, n));
    uint64_t values[] = {serial, serial - 1, 0, 1};
    for (int i = 0; i < 4; ++i)
        assert(old_kmod_atom_pending(&a.base, n, values[i]) ==
               new_kmod_atom_pending(&b.base, n, values[i]));
}
static void reclaim(struct kbase_kmod_dev *d) {
    for (unsigned i = 0; i < 256; ++i)
        if (d->atoms[i].completed) d->atoms[i].atom_number = 0;
}
int main(void) {
    for (unsigned i = 1; i <= 255; ++i) assert(allocate(false, false) == i);
    assert(!allocate(false, false));
    assert(!wait_for(82, 0));
    event(82, false);
    assert(wait_for(82, 0) && wait_for(82, 0));
    assert(allocate(true, false) == 82);
    assert(!new_kmod_atom_pending(&b.base, 82, 82));
    event(82, true);
    assert(!wait_for(82, 0));
    release(13);
    event(13, false);
    event(20, true);
    release(20);
    check();
    uint64_t invalid[] = {0, 256, 257, UINT64_MAX};
    for (int i = 0; i < 4; ++i) {
        queries(invalid[i]);
        release(invalid[i]);
        assert(wait_for(invalid[i], 0) == !i);
    }
    a.is_csf = b.is_csf = true;
    queries(2);
    release(2);
    a.is_csf = b.is_csf = false;
    a.next_atom_number = b.next_atom_number = UINT64_MAX - 3;
    a.next_atom_serial = b.next_atom_serial = UINT64_MAX - 3;
    for (unsigned i = 0; i < 50000; ++i) {
        unsigned n = next() % 256;
        switch (next() % 10) {
        case 0: case 1: case 2: case 3:
            allocate(next() % 2, i % 17 == 0);
            break;
        case 4: case 5: case 6: event(n, next() % 7 == 0); break;
        case 7: release(n); break;
        case 8: wait_for(n, (int)(next() % 3) - 1); break;
        case 9: reclaim(&a); reclaim(&b); break;
        }
        queries(n);
        check();
    }
    assert(a.next_atom_serial < 50000 && a.next_atom_number < 50000 * 255);
}
"""


class Slots(unittest.TestCase):
    def test_job_lifecycle(self):
        program = "\n".join([HEADER, routines("-", "old"), routines("+", "new"), SCHEDULE])
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "slots"
            subprocess.run(["cc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                            "-x", "c", "-", "-o", exe], input=program, text=True, check=True)
            subprocess.run([exe], check=True, timeout=60)


if __name__ == "__main__":
    unittest.main()
