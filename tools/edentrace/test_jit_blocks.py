"""Run with python3 -I tools/edentrace/test_jit_blocks.py."""
from pathlib import Path
import runpy
import struct
import unittest

report = runpy.run_path(str(Path(__file__).with_name('jit_blocks.py')))['report']
MS = 1_000_000


def block(start, count, *, split=False, delay=0, tid=34):
    markers = [(160, 0, 10)]
    if split:
        markers += [(172, 2, 0), (173, 2, 0)]
    markers += [(i, 2, count if i in (166, 167) else 0) for i in range(161, 170)]
    markers.append((160, 1, 10))
    events = []
    for i, (kind, phase, arg) in enumerate(markers):
        if kind == 166:
            start += delay
        events.append((start + i, tid, kind, phase, arg))
    return events


def read(rows, threads=((34, 'CPUCore_0'), (75, 'private-name')), **options):
    raw = b''.join(struct.pack('<QIHHII', ns * MS, tid, kind, phase, arg, 0)
                   for ns, tid, kind, phase, arg in rows)
    return report(raw, threads, **options)


class JitBlocks(unittest.TestCase):
    def test_boundary_and_ties(self):
        r = read(block(0, 262144) + block(10, 262145, delay=41) +
                 block(61, 262146) + [(4, 75, 3, 2, 123456789)])
        self.assertEqual(r['cores']['CPUCore_0']['blocks'], 3)
        self.assertEqual(r['cores']['CPUCore_0']['max_ms']['link'], 42)
        self.assertEqual(r['growth'], [dict(core='CPUCore_0', before=262144,
                                           after=262145, stage='link', ms=42)])
        self.assertNotIn('private', str(r))
        self.assertNotIn('123456789', str(r))

    def test_queue_context_only_when_bounded(self):
        rows = block(1, 262144) + block(12, 262145, delay=41)
        self.assertNotIn('guest_ms', read(rows)['growth'][0])
        rows += [(2, 75, 13, 2, 0), (9, 75, 13, 2, 0), (69, 75, 13, 2, 0)]
        self.assertEqual(read(rows)['growth'][0]['guest_ms'], 60)
        self.assertNotIn('guest_ms', read(rows + [(31, 75, 13, 2, 0)])['growth'][0])

    def test_thread_isolation_and_optional_detail(self):
        r = read(block(0, 262144, split=True) + block(3, 262145, split=True, tid=10) +
                 [(20, 34, 174, 2, 10001)], [(34, 'CPUCore_1'), (10, 'CPUCore_0')])
        self.assertFalse(r['growth'])
        d = r['cores']['CPUCore_1']
        self.assertEqual(d['max_ms']['ir'], 3)
        self.assertEqual(d['sum_ms']['translate'], 1)
        self.assertEqual(d['longest_run_ms'], 10.001)

    def test_relink_crossing(self):
        rows = block(0, 262144) + block(12, 262145)
        rows[-5] = (*rows[-5][:-1], 262144)
        self.assertEqual(read(rows)['growth'][0]['stage'], 'relink')

    def test_leading_fragment_before_measured_window(self):
        fragment = block(0, 10)[2:]
        complete = block(12, 11)
        r = read(fragment + complete, display_start=13 * MS)
        self.assertEqual((r['blocks'], r['skipped_initial_records']), (1, 9))
        for rows, start in [(fragment + complete, 10), (fragment[0:1] + fragment[2:] + complete, 13),
                            (block(0, 1) + fragment + complete, 13), (complete + fragment, 13)]:
            with self.assertRaises(ValueError):
                read(rows, display_start=start * MS)

    def test_reset_breaks_sequence(self):
        r = read(block(0, 262144) + [(11, 34, 170, 0, 0)] + block(12, 262145))
        self.assertEqual(r['clears'], 1)
        self.assertFalse(r['growth'])

    def test_broken_spans_unknown_or_duplicate_role(self):
        b = block(0, 100)
        for invalid in ([], b[1:], b[:-1], b[:4] + b[5:], b + b,
                        block(0, 1, tid=75)):
            with self.assertRaises(ValueError):
                read(invalid)
        with self.assertRaises(ValueError):
            read(b + block(0, 20, tid=10), [(34, 'CPUCore_0'), (10, 'CPUCore_0')])


if __name__ == '__main__':
    unittest.main()
