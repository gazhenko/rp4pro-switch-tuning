import runpy
import unittest
from pathlib import Path


window = runpy.run_path(str(Path(__file__).with_name('upload_window.py')))['window']


def record(t):
    return (f'{t} 12 34 I eden-rp4: uploads/2s: synced inorder 20 (64 KB) reorder 40 (100 KB); '
            'inline inorder 0 (0 KB) reorder 0 (0 KB); inorder in open pass 6 (pass had draws 5); '
            'splits by site dma 0 cpu 0 idx 1 vtx 0/2 ind 0 gUBO 0 gSSBO 0 gTex 0 xfb 0 '
            'cUBO 0 cSSBO 3 cTex 0 inline 0')


class UploadWindow(unittest.TestCase):
    def test_complete_intervals_only(self):
        rows = [record(t) for t in [1.0, 3.0, 5.0, 7.0, 9.1]]
        data = window(['irrelevant'] + rows, 2.8, 9)
        self.assertEqual(data['samples'], 2)
        self.assertEqual(data['seconds'], 4)
        self.assertEqual(data['totals']['vertex_2'], 4)
        self.assertEqual(data['totals']['compute_storage'], 6)
        self.assertEqual(data['per_second']['early'], 20.0)
        self.assertEqual(data['per_second']['draws'], 2.5)

    def test_missing_samples_and_unbalanced_counts(self):
        for rows in ([record(3)], [record(2), record(6)],
                     [record(1), record(3).replace('cSSBO 3', 'cSSBO 4')],
                     [record(1), record(3).replace('cSSBO 3', '')]):
            with self.assertRaises(ValueError):
                window(rows, 0, 10)


if __name__ == '__main__':
    unittest.main()
