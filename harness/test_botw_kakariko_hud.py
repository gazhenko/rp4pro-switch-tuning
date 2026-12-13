"""Exercise the offline Kakariko HUD check on recorded game screens."""
from pathlib import Path
import runpy
import unittest

from PIL import Image

root = Path(__file__).resolve().parent
shots = root.parent / "shots"
visible = runpy.run_path(str(root / "botw_kakariko_hud.py"))["visible"]


class VillageHud(unittest.TestCase):
    def test_walks(self):
        for label in ("np79-shops-slots-a", "np79-shops-slots-b", "np81-shops-frame-a"):
            for walk in ("r1", "r2"):
                for side in ("pre", "end"):
                    name = f"botw-{label}-{walk}-{side}.png"
                    with self.subTest(name=name), Image.open(shots / name) as image:
                        self.assertTrue(visible(image))

    def test_guard_dialogue(self):
        with Image.open(shots / "botw-np81-shops-frame-b-r2-end.png") as image:
            self.assertFalse(visible(image))

    def test_missing_landmarks_and_wrong_size(self):
        with Image.open(shots / "botw-np81-shops-frame-a-r1-pre.png") as image:
            self.assertFalse(visible(image.crop((0, 0, 800, 440))))
            for box in ((30, 21, 42, 39), (44, 21, 56, 39), (58, 21, 70, 39),
                        (672, 340, 753, 421)):
                masked = image.convert("RGB")
                masked.paste("white", box)
                self.assertFalse(visible(masked))


if __name__ == "__main__":
    unittest.main()
