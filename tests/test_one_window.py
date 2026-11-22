"""2.1.0: one window. Dialogs are layers on Sortovia's open window (no flash of Kodi's empty list, the page is
back at once), focus is set after the window is up, switching pages keeps the side bar, and the download
menus offer what fits each state."""
import os
import sys
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.path.insert(0, HERE)
import dlview  # noqa: E402
import shell  # noqa: E402
import ui_samples  # noqa: E402
from test_shell import fake_kodi  # noqa: E402


class OneWindow(unittest.TestCase):
    def setUp(self):
        saved = dict((k, sys.modules.get(k)) for k in ("xbmcgui", "xbmc"))
        self.addCleanup(lambda: [sys.modules.__setitem__(k, v) if v else sys.modules.pop(k, None)
                                 for k, v in saved.items()])
        sys.modules["xbmcgui"], sys.modules["xbmc"] = fake_kodi()
        self.w = shell.Window()
        shell.MAIN[:] = [self.w]
        self.addCleanup(lambda: shell.MAIN.__delitem__(slice(None)))

    def test_dialog_is_a_layer_and_the_page_comes_back(self):
        self.w.show(shell.downloads_page(ui_samples.STATUS, rows=[{"name": "a", "tag": "PHONE", "frac": .5}]),
                    focus="row:0")
        page_controls = list(self.w.win.added)
        layer = shell.open_window()
        self.assertIsInstance(layer, shell.Layer)
        layer.show(shell.message_page("Hi", "A message", ["No", "Yes"]))
        self.assertEqual(self.w.win.added[:len(page_controls)], page_controls)  # the page stays under it
        self.assertEqual(self.w.focused(), "b:1")
        self.w.win.onControl(self.w.controls["b:0"])
        self.assertEqual(layer.wait(), ("click", "b:0"))
        layer.close()
        self.assertEqual(self.w.win.added, page_controls)  # only the dialog's controls went
        self.assertEqual(self.w.focused(), "row:0")  # focus back where it was
        self.assertEqual(self.w.win.shows, 1)  # never closed and opened again

    def test_no_window_open_gives_a_window(self):
        del shell.MAIN[:]
        self.assertIsInstance(shell.open_window(), shell.Window)

    def test_focus_is_set_after_the_window_is_up(self):
        order = []
        win = self.w.win
        real_show, real_focus = win.show, win.setFocus
        win.show = lambda: (order.append("show"), real_show())
        win.setFocus = lambda c: (order.append("focus"), real_focus(c))
        self.w.show(shell.home_page(ui_samples.STATUS, **ui_samples.HOME))
        self.assertEqual(order[:2], ["show", "focus"])

    def test_switching_pages_keeps_the_side_bar(self):
        self.w.show(shell.home_page(ui_samples.STATUS, **ui_samples.HOME))
        side = [self.w.controls[k] for k in ("nav:search", "nav:music", "logo")]
        self.w.show(shell.downloads_page(ui_samples.STATUS, rows=[]))
        self.assertEqual([self.w.controls[k] for k in ("nav:search", "nav:music", "logo")], side)
        self.assertEqual(len(self.w.win.added), len(self.w.controls))  # nothing left over

    def test_hide_doesnt_close(self):
        self.w.show(shell.home_page(ui_samples.STATUS, **ui_samples.HOME))
        self.w.hide()
        self.assertTrue(self.w.shown)


class Actions(unittest.TestCase):
    def keys(self, e, moved=False):
        return [a for a, _ in dlview.actions(e, moved)]

    def test_queued_says_start_now_not_pause_or_stop(self):
        for e in (("phone", {"state": "waiting", "name": "x"}), ("bt", {"state": "waiting"})):
            k = self.keys(e)
            self.assertIn("start_now", k, e)
            self.assertNotIn("pause", k, e)
            self.assertEqual(k[-2:], ["remove_keep", "remove_delete"])
        # YouTube's queue has no order to jump: a queued one can be paused (the helper allows it), not started
        self.assertEqual(self.keys(("yt", {"state": "queued"})), ["details", "pause", "remove_keep", "remove_delete"])

    def test_paused_resumes(self):
        self.assertEqual(self.keys(("yt", {"state": "paused"}))[1], "resume")
        self.assertEqual(self.keys(("phone", {"state": "paused", "name": "x"}))[1], "resume")

    def test_running_torrent_has_client_controls(self):
        k = self.keys(("bt", {"state": "active", "peers": 2, "speed": 5, "name": "x"}))
        for a in ("pause", "limit_item", "files", "details", "recheck"):
            self.assertIn(a, k)

    def test_finished_moves_unless_in_the_library(self):
        e = ("yt", {"state": "done"})
        self.assertEqual(self.keys(e)[:2], ["details", "move"])  # 2.1.2: Details first
        self.assertNotIn("move", self.keys(e, moved=True))
        self.assertNotIn("move", self.keys(("yt", {"state": "done", "gone": True})))

    def test_failed(self):
        k = self.keys(("phone", {"state": "error", "error": "boom", "name": "x"}))
        self.assertEqual(k[:3], ["details", "retry", "error"])

    def test_common_actions(self):
        both = [("yt", {"state": "paused"}), ("yt", {"state": "done"})]
        self.assertEqual(dlview.common_actions(both), ["move", "resume", "remove_keep", "remove_delete"])
        self.assertEqual(len(dlview.failed([("phone", {"state": "error"}), ("yt", {"state": "done"})])), 1)


if __name__ == "__main__":
    unittest.main()
