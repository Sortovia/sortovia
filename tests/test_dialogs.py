"""2.0.10: Kodi's OK, yes/no and pick-list boxes shown as pages in Sortovia's look (screens.Friendly)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.dirname(__file__))
from test_shell import fake_kodi  # noqa: E402


class Scripted(object):
    """shell.Window stand-in: wait() hands out the queued presses; show() keeps the pages."""
    presses, pages = [], []

    def show(self, page, focus=None):
        Scripted.pages.append(page)

    def wait(self, seconds=0):
        return Scripted.presses.pop(0) if Scripted.presses else ("quit",)

    def close(self):
        pass


class OldDialog(object):
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda *a, **k: self.calls.append(name) or "kodi"


class Dialogs(unittest.TestCase):
    def setUp(self):
        saved = dict((k, sys.modules.get(k)) for k in ("xbmcgui", "xbmc"))
        self.addCleanup(lambda: [sys.modules.__setitem__(k, v) if v else sys.modules.pop(k, None)
                                 for k, v in saved.items()])
        sys.modules["xbmcgui"], sys.modules["xbmc"] = fake_kodi()
        import shell
        import screens
        self.shell, self.screens = shell, screens
        real = shell.Window
        shell.Window = Scripted
        self.addCleanup(setattr, shell, "Window", real)
        Scripted.presses, Scripted.pages = [], []
        self.old = OldDialog()
        self.dlg = screens.Friendly(self.old)

    def test_yes_and_no(self):
        Scripted.presses = [("click", "b:1")]
        self.assertTrue(self.dlg.yesno("Sortovia", "Delete it?", nolabel="Keep", yeslabel="Delete"))
        self.assertEqual(Scripted.pages[0].focus, "b:1")  # the yes button is where the cursor starts
        Scripted.presses = [("click", "b:0")]
        self.assertFalse(self.dlg.yesno("Sortovia", "Delete it?"))
        Scripted.presses = [("back", "b:1")]
        self.assertFalse(self.dlg.yesno("Sortovia", "Delete it?"))
        self.assertEqual(self.old.calls, [])  # Kodi's own box never opened

    def test_pick_one_on_the_second_page(self):
        items = ["Item %d" % i for i in range(20)]
        Scripted.presses = [("scroll", "p:7", 8), ("click", "p:2")]
        self.assertEqual(self.dlg.select("Pick", items), 10)
        self.assertEqual(Scripted.pages[1].scroll["first"], "p:0")
        Scripted.presses = [("back", "p:0")]
        self.assertEqual(self.dlg.select("Pick", items), -1)

    def test_tick_several(self):
        Scripted.presses = [("click", "p:1"), ("click", "p:4"), ("click", "p:1"), ("click", "b:done")]
        self.assertEqual(self.dlg.multiselect("Tick", ["a", "b", "c", "d", "e"], preselect=[0]), [0, 4])
        Scripted.presses = [("click", "p:1"), ("click", "b:cancel")]
        self.assertIsNone(self.dlg.multiselect("Tick", ["a", "b"]))

    def test_list_items_with_two_lines(self):
        class Item(object):
            def getLabel(self): return "Title"
            def getLabel2(self): return "1.2 GB"
        Scripted.presses = [("click", "p:0")]
        self.assertEqual(self.dlg.select("Pick", [Item()]), 0)
        labels = [w["s"] for w in Scripted.pages[0].widgets if w["key"] in ("p:0:s", "p:0:s2")]
        self.assertEqual(labels, ["Title", "1.2 GB"])

    def test_long_text_pages_with_up_and_down(self):
        body = "\n".join("line %d" % i for i in range(40))
        Scripted.presses = [("scroll", "b:0", 16), ("scroll", "b:0", 16), ("scroll", "b:0", 16), ("click", "b:0")]
        self.dlg.textviewer("Guide", body)
        firsts = [[w["s"] for w in p.widgets if w["key"] == "line0"][0] for p in Scripted.pages]
        self.assertEqual(firsts, ["line 0", "line 16", "line 24", "line 24"])  # the last page ends on the last line

    def test_a_long_question_keeps_its_answers(self):
        Scripted.presses = [("click", "b:1")]
        self.assertTrue(self.dlg.yesno("Sortovia", "\n".join("x%d" % i for i in range(30))))
        self.assertEqual(Scripted.pages[0].name, "text")

    def test_progress_and_cancel(self):
        import screens

        class Win(Scripted):
            def __init__(self):
                self.events = []
        self.shell.Window = Win
        p = screens.Progress()
        p.create("Moving files", "starting")
        p.update(40, "3 of 10")
        self.assertFalse(p.iscanceled())
        p.win.events.append(("click", "b:cancel"))
        self.assertTrue(p.iscanceled())
        p.close()

    def test_real_debrid_sign_in_page_waits_for_approval(self):
        """2.0.10: the sign-in QR page asks Real-Debrid every few seconds until it says yes."""
        sys.path.insert(0, os.path.dirname(__file__))
        from test_library_folders import load_default
        import tempfile
        import shutil
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        d = load_default(os.path.join(tmp, "data"))
        d.shell = self.shell
        deleted = []
        d.xbmcvfs.delete = lambda p: deleted.append(p)
        polls = []

        class RD(object):
            def device_poll(self, dev):
                polls.append(1)
                return len(polls) == 3
        Scripted.presses = [("tick",), ("tick",), ("tick",)]
        d._rd_qr_page(RD(), {"user_code": "ABCD", "expires_in": 600, "interval": 5}, "special://temp/q.png", "bg")
        self.assertEqual(len(polls), 3)
        self.assertEqual(Scripted.pages[0].name, "qr")
        self.assertIn("ABCD", " ".join(w["s"] for w in Scripted.pages[0].widgets if w["t"] == "text"))
        self.assertEqual(deleted, ["special://temp/q.png", "bg"])
        Scripted.presses, polls[:] = [("back", "b:0")], []
        d._rd_qr_page(RD(), {"user_code": "ABCD", "expires_in": 600}, "q", "bg")
        self.assertEqual(polls, [])  # Back: stops at once

    def test_qr_pictures_made_now_keep_their_full_path(self):
        self.assertEqual(self.shell._src("special://temp/q.png"), "special://temp/q.png")
        self.assertTrue(self.shell._src("icon_logo.png").endswith("icon_logo.png"))

    def test_kodi_box_if_the_page_fails(self):
        self.shell.Window = None  # can't make the window: Kodi's own box instead
        self.assertEqual(self.dlg.select("Pick", ["a"]), "kodi")
        self.assertEqual(self.old.calls, ["select"])

    def test_keyboard_stays_kodis(self):
        self.assertEqual(self.dlg.input("Name"), "kodi")
        self.assertEqual(self.old.calls, ["input"])


class GenreGridNewLook(Dialogs):
    NAMES = ["Funk", "Trap"] + ["G%02d" % i for i in range(50)]
    KINDS = {"Funk": "both", "Trap": "discogs", "G00": "lastfm"}

    def go(self, presses, picks=("Funk",), one_track=True):
        Scripted.presses, Scripted.pages = list(presses), []
        return self.screens.pick_genres("GRiZ", "6 tracks", self.NAMES, self.KINDS, list(picks), one_track)

    def test_tick_in_order_then_save(self):
        got = self.go([("click", "c:1"), ("click", "c:2"), ("click", "c:0"), ("click", "c:0"), ("click", "b:save")])
        self.assertEqual(got, ("save", ["Trap", "G00", "Funk"]))

    def test_pages_keep_choices(self):
        got = self.go([("scroll", "c:39", 1), ("click", "c:11"), ("click", "b:skip")])
        self.assertEqual(got, ("skip", ["Funk", "G49"]))
        self.assertEqual(Scripted.pages[1].scroll["more_down"], False)
        self.assertEqual(Scripted.pages[0].scroll["more_down"], True)
        got = self.go([("click", "b:next"), ("click", "b:prev"), ("scroll", "c:0", -1), ("click", "b:save")])
        self.assertEqual(got, ("save", ["Funk"]))
        self.assertEqual(Scripted.pages[2].name, "genres")

    def test_track_button_and_one_track(self):
        self.assertEqual(self.go([("click", "b:track")])[0], "track")
        self.go([], one_track=False)
        self.assertNotIn("b:track", Scripted.pages[0].keys())

    def test_back_and_close_return_stop_with_picks(self):
        self.assertEqual(self.go([("click", "c:1"), ("back", "c:1")]), ("stop", ["Funk", "Trap"]))
        self.assertEqual(self.go([]), ("stop", ["Funk"]))  # Kodi closing

    def test_falls_back_to_the_old_window(self):
        real = self.shell.genre_page
        self.shell.genre_page = lambda *a, **k: 1 / 0
        self.addCleanup(setattr, self.shell, "genre_page", real)
        old = self.screens._pick_genres_classic
        self.screens._pick_genres_classic = lambda *a: ("skip", ["x"])
        self.addCleanup(setattr, self.screens, "_pick_genres_classic", old)
        self.assertEqual(self.go([]), ("skip", ["x"]))


if __name__ == "__main__":
    unittest.main()
