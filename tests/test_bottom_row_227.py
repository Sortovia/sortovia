"""2.2.7 (ticket q81d): the buttons under the Downloads list are reached by Down from the end of the list and by
Right from any download, every time, one place per press - also when the press comes while the page is being
refreshed. A press is modelled as on the Xbox: Kodi moves the cursor along the button's links first, and the
add-on hears of the press (onAction) after that."""
import os
import sys
import time
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import shell  # noqa: E402
import ui_samples  # noqa: E402
from test_shell import fake_kodi, Action  # noqa: E402

BUTTONS = [("pause", "Pause all"), ("retry", "Failed..."), ("move", "Move finished"), ("clear", "Clear finished"),
           ("at_once", "Limits"), ("rd", "Real-Debrid lists")]
WAY = {shell.ACT_UP: 0, shell.ACT_DOWN: 1, shell.ACT_LEFT: 2, shell.ACT_RIGHT: 3}


def page(n=10, offset=0, frac=0.0, counts=(10, 3), started=()):
    rows = [{"name": "n%d" % i, "tag": "PHONE", "frac": frac if i in started else 0, "ticked": False}
            for i in range(n)]
    return shell.downloads_page(ui_samples.STATUS, rows=rows, offset=offset, buttons=BUTTONS,
                                filters=[("all", "All", counts[0]), ("finished", "Finished", counts[1])])


class BottomRow(unittest.TestCase):
    def setUp(self):
        saved = dict((k, sys.modules.get(k)) for k in ("xbmcgui", "xbmc"))
        self.addCleanup(lambda: [sys.modules.__setitem__(k, v) if v else sys.modules.pop(k, None)
                                 for k, v in saved.items()])
        sys.modules["xbmcgui"], sys.modules["xbmc"] = fake_kodi()
        self.w = shell.Window()

    def kodi_moves(self, aid):
        """Kodi's half of a press: along the focused button's link."""
        c = self.w.controls[self.w.focused()]
        self.w.win.setFocus(c.nav[WAY[aid]])

    def press(self, aid):
        """A whole press, the wait loop running before and after it."""
        self.w.seen = self.w.focused()
        self.kodi_moves(aid)
        self.w._refocus()  # the add-on's loop runs before it hears of the press (as slow as on the Xbox)
        self.w.win.onAction(Action(aid))
        self.w.returned_at = time.time() + 0.001  # the loop goes round
        self.w._refocus()

    def on(self, key):
        """The cursor put on key some time ago (the half second after a page goes up is over)."""
        self.w.win.setFocus(self.w.controls[key])
        self.w.want = (None, 0)

    def test_down_from_the_end_of_the_list(self):
        self.w.show(page(10, offset=4))
        self.on("row:5")
        self.press(shell.ACT_DOWN)
        self.assertEqual(self.w.focused(), "b:pause")

    def test_down_from_the_end_of_a_short_list(self):
        self.w.show(page(3))
        self.on("row:2")
        self.press(shell.ACT_DOWN)
        self.assertEqual(self.w.focused(), "b:pause")

    def test_down_one_row_at_a_time_inside_the_list(self):
        self.w.show(page(10, offset=4))
        self.on("row:3")
        self.press(shell.ACT_DOWN)
        self.assertEqual(self.w.focused(), "row:4")
        self.press(shell.ACT_DOWN)
        self.assertEqual(self.w.focused(), "row:5")
        self.press(shell.ACT_DOWN)
        self.assertEqual(self.w.focused(), "b:pause")

    def test_right_from_every_row(self):
        self.w.show(page(10, offset=2))
        for i in range(6):
            self.on("row:%d" % i)
            self.press(shell.ACT_RIGHT)
            self.assertEqual(self.w.focused(), "b:pause", "row:%d" % i)

    def test_down_right_after_a_rebuild(self):
        """After the page is made again the cursor is held for half a second; a press in that time was undone."""
        self.w.show(page(10, offset=4))
        self.on("row:5")
        self.w.show(page(9, offset=3), "row:5")  # a download gone: the page is made again
        self.press(shell.ACT_DOWN)
        self.assertEqual(self.w.focused(), "b:pause")

    def test_right_right_after_a_rebuild(self):
        self.w.show(page(10, offset=4))
        self.w.show(page(9, offset=3), "row:2")
        self.press(shell.ACT_RIGHT)
        self.assertEqual(self.w.focused(), "b:pause")

    def test_press_while_a_refresh_is_made(self):
        """The loop noted the cursor on row:5, then Down was pressed before the refreshed page went up."""
        self.w.show(page(10, offset=4))
        self.on("row:5")
        self.w.returned_at = time.time()
        noted = self.w.focused()
        self.kodi_moves(shell.ACT_DOWN)  # Kodi moved it; the add-on hasn't heard yet
        self.w.show(page(9, offset=3), noted)  # made again (a download gone)
        self.assertEqual(self.w.focused(), "b:pause")
        self.w.win.onAction(Action(shell.ACT_DOWN))
        self.w.show(page(9, offset=3, frac=0.5, started=(8,)), noted)  # and a refresh in place
        self.assertEqual(self.w.focused(), "b:pause")

    def test_a_chosen_place_still_wins(self):
        """Page down puts the cursor on the first row of the new page: not overruled."""
        self.w.show(page(20, offset=0))
        self.on("row:5")
        self.w.pressed_at = time.time() - 1
        self.w.returned_at = time.time()
        self.w.show(page(20, offset=6), "row:0")
        self.assertEqual(self.w.focused(), "row:0")

    def test_refresh_doesnt_make_buttons_again(self):
        p = page(10, offset=4)
        self.w.show(p)
        before = dict((k, self.w.controls[k]) for k in p.keys())
        self.w.show(page(10, offset=4, frac=0.4, counts=(10, 9), started=(5, 7)))  # bars start, a count changes
        self.w.show(page(10, offset=4, frac=0.5, counts=(10, 10), started=(5, 6, 7)))  # 9 -> 10
        for k, c in before.items():
            self.assertIs(self.w.controls[k], c, k)

    def test_up_from_the_buttons_comes_back(self):
        self.w.show(page(10, offset=4))
        self.on("b:retry")
        self.press(shell.ACT_UP)
        self.assertEqual(self.w.focused(), "row:5")


if __name__ == "__main__":
    unittest.main()
