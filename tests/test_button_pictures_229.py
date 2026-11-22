"""2.2.9 (ticket q81d): the buttons under the Downloads list had no picture for their real sizes ("Move to D:\\"),
so they showed no box and no cursor. Now they're all one size, and any size with no picture uses the nearest."""
import os
import sys
import unittest

HERE = os.path.dirname(__file__)
ADDON = os.path.join(HERE, "..", "addon", "script.kodisorter")
sys.path.insert(0, ADDON)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import shell  # noqa: E402
import ui_samples  # noqa: E402
import dlview  # noqa: E402

MEDIA = os.path.join(ADDON, "resources", "media", "ui")


class Pictures(unittest.TestCase):
    def tearDown(self):
        shell.HAVE = None

    def test_every_real_label_has_its_pictures(self):
        for mv in ("Move to D:\\", "Move", "Move to G:\\"):
            for lim in ("Limits", "Limits · 16"):
                for pa in ("Pause all", "Resume all"):
                    for counts in ((7, 3), (42, 9), (114, 40), (1250, 999)):
                        b = [("pause", pa), ("retry", "Failed..."), ("move", mv), ("clear", "Clear finished"),
                             ("at_once", lim), ("rd", "Real-Debrid")]
                        p = shell.downloads_page(ui_samples.STATUS, rows=[{"name": "a", "tag": "PHONE", "frac": .5}],
                                                 buttons=b, filters=[(k, l, counts[i % 2])
                                                                     for i, (k, l) in enumerate(dlview.FILTERS)])
                        for w in p.widgets:
                            for k in ("on", "off", "src"):
                                v = w.get(k)
                                if isinstance(v, str) and v.endswith(".png"):
                                    self.assertTrue(os.path.exists(os.path.join(MEDIA, v)), (mv, lim, w["key"], v))

    def test_buttons_one_width(self):
        b = [("pause", "Pause all"), ("move", "Move to D:\\"), ("rd", "Real-Debrid")]
        p = shell.downloads_page(ui_samples.STATUS, buttons=b)
        self.assertEqual(len(set(w["w"] for w in p.widgets if w["key"].startswith("b:") and w["t"] == "btn")), 1)

    def test_a_size_with_no_picture_uses_the_nearest(self):
        shell._load_have()
        self.assertIsNotNone(shell.HAVE)
        name = shell.shape(158, 44, 10, shell.CARD_FOCUS, shell.TEAL, 2)
        self.assertIn(name, shell.HAVE)
        odd = shell.shape(161, 44, 10, shell.CARD_FOCUS, shell.TEAL, 2)  # no picture of its own
        self.assertIn(odd, shell.HAVE)
        self.assertTrue(odd.endswith("x44_r10_%s_%s2.png" % (shell.CARD_FOCUS[2:].lower(), shell.TEAL[2:].lower())))


if __name__ == "__main__":
    unittest.main()
