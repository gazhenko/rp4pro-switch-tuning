import importlib.util
import unittest
from pathlib import Path


spec = importlib.util.spec_from_file_location('presentation', Path(__file__).with_name('presentation.py'))
present = importlib.util.module_from_spec(spec)
spec.loader.exec_module(present)


def event(ms, phase, thread=1, kind=9):
    return present.EVENT.pack(ms * 1_000_000, thread, kind, phase, 0, 0)


class PresentationTests(unittest.TestCase):
    def test_irregular_returns_despite_even_starts(self):
        data = (event(8, 1) + event(10, 0) + event(11, 1) + event(43, 0) +
                event(45, 1, 2, 10) + event(58, 1) + event(76, 0) +
                event(77, 1) + event(109, 0))
        self.assertEqual(present.series(data), {
            'Call duration': [1, 15, 1],
            'Between starts': [33, 33],
            'Between returns': [47, 19],
        })

    def test_reject_incomplete_or_ambiguous_data(self):
        for data in (event(1, 0), event(5, 0) + event(4, 1),
                     event(1, 0) + event(2, 0), event(1, 0) + event(2, 1, 2)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                present.series(data)


if __name__ == '__main__':
    unittest.main()
