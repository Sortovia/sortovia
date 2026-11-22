"""The reader moves one line at a time, and the bigger windows fall back to Kodi's own dialogs."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import screens  # noqa: E402


class Reader(unittest.TestCase):
    def test_never_skips_a_line(self):
        s = screens.Scroller(50, rows=19, delay=2, hold=5, now=0)
        seen = [s.pos]
        for t in range(0, 200):
            if s.tick(t):
                seen.append(s.pos)
        self.assertEqual(seen, list(range(0, 32)))  # 0 to the last screenful, one by one
        self.assertFalse(s.playing)

    def test_waits_before_starting(self):
        s = screens.Scroller(50, hold=5, now=0)
        self.assertFalse(s.tick(4))
        self.assertTrue(s.tick(5))

    def test_short_text_never_scrolls(self):
        self.assertFalse(screens.Scroller(5, rows=19).playing)

    def test_moving_by_hand_pauses_and_stays_in_range(self):
        s = screens.Scroller(50, rows=19, now=0)
        s.move(-3, 1)
        self.assertEqual(s.pos, 0)
        self.assertFalse(s.playing)
        s.move(500, 1)
        self.assertEqual(s.pos, 31)

    def test_ok_pauses_and_plays(self):
        s = screens.Scroller(50, now=0)
        s.toggle(1)
        self.assertFalse(s.playing)
        s.toggle(2)
        self.assertTrue(s.playing)
        self.assertIn("Scrolling", s.hint())

    def test_speed_has_limits(self):
        s = screens.Scroller(50)
        for _ in range(30):
            s.faster()
        self.assertEqual(s.delay, 1.0)
        for _ in range(30):
            s.slower()
        self.assertEqual(s.delay, 8.0)

    def test_line_count_wraps_and_ignores_tags(self):
        self.assertEqual(screens.line_count("[B]" + "x" * 100 + "[/B]\n" + "y" * 101, 100), 3)


class Control:
    made = 0

    def __init__(self, *a, **k):
        Control.made += 1
        self.id = Control.made
        self.label = a[4] if len(a) > 4 else ""
        self.image = None
        self.visible = True

    def getId(self): return self.id
    def setLabel(self, text): self.label = text
    def setImage(self, path, cache=True): self.image = path
    def setVisible(self, on): self.visible = on
    def setNavigation(self, *a): self.nav = a


class FakeWindow:
    script = []

    def __init__(self): self.controls = []
    def addControl(self, c): self.controls.append(c)
    def setFocus(self, c): pass
    def close(self): self.closed = True

    def doModal(self):
        for step in type(self).script:
            step(self)


def chip_named(win, name):
    return next(b for _, b in win.chips if b.label == name and b.visible)


def bar_button(win, text):
    return next(c for c in win.controls if c.label == text)


class GenreScreen(unittest.TestCase):
    NAMES = ["Funk", "Trap"] + ["G%02d" % i for i in range(50)]
    KINDS = {"Funk": "both", "Trap": "discogs", "G00": "lastfm"}

    def run_screen(self, *steps, picks=("Funk",)):
        fake = type("X", (), {"WindowDialog": type("W", (FakeWindow,), {"script": list(steps)}),
                              "ControlImage": Control, "ControlLabel": Control, "ControlButton": Control})
        with mock.patch.dict(sys.modules, {"xbmcgui": fake}):
            return screens._pick_genres_classic("GRiZ", "6 tracks", self.NAMES, self.KINDS, list(picks))

    def test_each_kind_has_its_own_picture_for_on_and_off(self):
        grid = screens.GenreGrid(self.NAMES, self.KINDS, ["Funk"])
        self.assertEqual(grid.image("Funk"), "chip_both_on.png")
        self.assertEqual(grid.image("Trap"), "chip_discogs_off.png")
        self.assertEqual(grid.image("G00"), "chip_lastfm_off.png")
        self.assertEqual(grid.image("G01"), "chip_none_off.png")
        for kind in ("both", "discogs", "lastfm", "none"):
            for state in ("on", "off"):
                path = os.path.join(os.path.dirname(screens.__file__), "resources", "media", "chip_%s_%s.png" % (kind, state))
                with open(path, "rb") as f:
                    self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")

    def test_ok_turns_a_genre_on_and_off_in_order_then_saves(self):
        def tick(win):
            win.onControl(chip_named(win, "Trap"))
            self.assertTrue(any(i.image.endswith("chip_discogs_on.png") for i, b in win.chips if b.label == "Trap"))
            win.onControl(chip_named(win, "G00"))
            win.onControl(chip_named(win, "Funk"))
            win.onControl(chip_named(win, "Funk"))
            win.onControl(bar_button(win, "Save"))
        self.assertEqual(self.run_screen(tick), ("save", ["Trap", "G00", "Funk"]))

    def test_pages_show_the_rest_and_keep_choices(self):
        def flip(win):
            self.assertIn("Page 1 of 2", win.counter.label)
            win.onControl(bar_button(win, "Next page"))
            self.assertIn("Page 2 of 2", win.counter.label)
            self.assertFalse(win.chips[-1][1].visible)
            win.onControl(chip_named(win, "G49"))
            win.onControl(bar_button(win, "Skip"))
        self.assertEqual(self.run_screen(flip), ("skip", ["Funk", "G49"]))

    def test_back_stops(self):
        def back(win):
            win.onAction(type("A", (), {"getId": lambda s: 92})())
        self.assertEqual(self.run_screen(back)[0], "stop")


class Plain:
    def __init__(self): self.seen = []
    def ok(self, h, m): self.seen.append("ok"); return True
    def yesno(self, h, m, nolabel="", yeslabel="", **k): self.seen.append("yesno"); return True
    def textviewer(self, h, t): self.seen.append("text")
    def select(self, h, o): return 2


class Fallback(unittest.TestCase):
    def setUp(self):
        self.plain = Plain()
        self.d = screens.Friendly(self.plain)
        self.calls = []
        self._page, self._read = screens.show_page, screens.read_text
        self.addCleanup(lambda: (setattr(screens, "show_page", self._page), setattr(screens, "read_text", self._read)))

    def test_long_messages_use_the_full_window(self):
        screens.show_page = lambda t, b, buttons: self.calls.append(buttons) or 1
        long_text = "\n".join("line %d" % i for i in range(15))  # 2.0.10: more than the new box's 10 lines
        self.assertTrue(self.d.yesno("H", long_text, nolabel="No", yeslabel="Yes"))
        self.assertTrue(self.d.ok("H", long_text))
        self.assertEqual(self.calls, [["No", "Yes"], ["OK"]])
        self.assertEqual(self.plain.seen, [])

    def test_short_messages_stay_small(self):
        self.d.ok("H", "Short.")
        self.assertEqual(self.plain.seen, ["ok"])

    def test_if_the_window_fails_kodis_dialog_shows_it(self):
        def boom(*a):
            raise RuntimeError("no such control")
        screens.show_page = screens.read_text = boom
        self.d.ok("H", "x" * 200)
        self.d.yesno("H", "x" * 200)
        self.d.textviewer("H", "text")
        self.assertEqual(self.plain.seen, ["ok", "yesno", "text"])

    def test_everything_else_passes_through(self):
        self.assertEqual(self.d.select("H", []), 2)


if __name__ == "__main__":
    unittest.main()
