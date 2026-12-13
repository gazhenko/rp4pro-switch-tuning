from pathlib import Path
import runpy
import unittest

copy = runpy.run_path(str(Path(__file__).with_name('copy_timing.py')))
analyze = copy['analyze']
pack = copy['EVENT'].pack


def span(t, prior, tick, save_frame=True, tagged=True):
    def event(offset, k, phase, arg=0):
        return pack((t+offset)*1_000_000, 9, k, phase, arg, 0)
    markers = [(4,96,tick), (5,97,tick), (7,98,tick), (13,94,tick+9), (13,95,tick),
               (13,99,tick if save_frame else tick+9)]
    data = event(0,7,0) + event(0,8,0)
    if tagged:
        data += event(1,93,2,prior)
    data += event(3,8,1)
    if tagged:
        data += b''.join(event(o,k,2,v) for o,k,v in markers)
    data += event(15,9,0) + event(16,9,1) + event(16,7,1)
    return data


class CopyTiming(unittest.TestCase):
    raw = '16000000 30000000 0\n48000000 63322000 0\n112000000 129966000 0'

    def test_partial_edges_and_overlapping_history(self):
        full = span(1,0,10)+span(33,10,21)+span(97,21,32)
        data = pack(0,9,7,1,0,0) + full + pack(115000000,9,7,0,0,0)
        result = analyze(data,self.raw+'\n'+self.raw)
        self.assertEqual(result['complete_copies'],3)
        self.assertEqual(result['replaced'],3)
        self.assertEqual(result['prior_tick_seen'],2)
        self.assertEqual(result['median_ticks_ahead'],9)
        self.assertEqual(result['by_refreshes']['4+']['intervals'],1)
        group = result['by_refreshes']['2']
        times = [group[k]['mean_ms'] for k in
                 ['acquire','mutex','submit','fence_and_wakeup','pacing','present']]
        self.assertEqual(times,[3,1,2,6,2,1])

    def test_control_and_earlier_build(self):
        for tagged in [True, False]:
            data = span(1,0,10,False,tagged)+span(33,19,28,False,tagged)
            result = analyze(data,self.raw)
            self.assertEqual(result['all_copies']['to_present']['mean_ms'],15)
            self.assertEqual('mutex' in result['all_copies'],tagged)
            if tagged:
                self.assertEqual(result['replaced'],0)
                self.assertEqual(result['prior_tick_seen'],1)

    def test_invalid_data(self):
        first = span(1,0,10)
        last = span(33,10,20)
        marker = pack(38000000,9,97,2,20,0)
        self.assertIn(marker,last)
        for part in [last[:-1], last.replace(marker,b''), last.replace(marker,2*marker),
                     last.replace(marker,pack(38000000,9,97,2,21,0)),span(33,10,20,tagged=False)]:
            with self.assertRaises(ValueError):
                analyze(first+part,self.raw)


if __name__ == '__main__':
    unittest.main()
