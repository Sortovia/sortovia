"""The palettes every window takes its colours from."""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import skins  # noqa: E402


class Palettes(unittest.TestCase):
    def test_every_skin_has_every_colour_and_focus_shows(self):
        for name in skins.PALETTES:
            p = skins.palette(name)
            self.assertEqual(set(skins.SLOTS) | {"focus_text"}, set(p))
            self.assertTrue(all(len(v) == 8 for v in p.values()))
        self.assertEqual(skins.palette("walnut")["focus_text"], skins.FOCUS_TEXT)
        self.assertEqual(skins.current(), skins.palette("pro"))


if __name__ == "__main__":
    unittest.main()
