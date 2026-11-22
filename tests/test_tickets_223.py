"""2.2.3 tickets: a damaged archive isn't tried again, Auto move's progress stays in the corner, the Missing
episodes tab goes back to its list, YouTube videos keep their title, B gets out without walking round a loop,
an arrow that didn't move the cursor is finished by the page, a refresh leaves the cursor where it is."""
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402
import shell  # noqa: E402


class FakeFile(object):
    def __init__(self, data):
        self.data = data

    def readBytes(self, n):
        return self.data[:n]

    def close(self):
        pass


class Tickets223(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.store = {}
        self.d.load_cache = lambda p: dict(self.store.get(p, {}))
        self.d.save_cache = lambda p, c, verify=True: self.store.__setitem__(p, dict(c)) or True

    def with_file(self, data):
        vfs = self.d.xbmcvfs
        had = getattr(vfs, "File", None)
        vfs.File = lambda p, *a: FakeFile(data)
        self.addCleanup(setattr, vfs, "File", had)

    def test_an_all_zero_rar_is_marked_damaged(self):
        self.with_file(b"\x00" * 8)
        phone = "dav://k@1.2.3.4:8080/Real-Debrid/Zeds%20Dead%20%E2%80%93%20Else/Zeds.rar"
        self.assertTrue(self.d.note_damaged(phone, "D:/tmp/Zeds.rar"))
        bad = self.store[self.d.data_file(self.d.AUTOSORT)]["bad"]
        self.assertEqual(list(bad), ["Real-Debrid/Zeds Dead \u2013 Else"])

    def test_a_real_rar_is_not_damaged(self):
        self.with_file(b"Rar!\x1a\x07\x01\x00")
        self.assertFalse(self.d.note_damaged("dav://x/Real-Debrid/A/a.rar", "D:/a.rar"))
        self.assertNotIn(self.d.data_file(self.d.AUTOSORT), self.store)

    def test_auto_move_skips_a_damaged_download_listed_encoded(self):
        d = self.d
        d.store_bad = None
        self.store[d.data_file(d.AUTOSORT)] = {"v": d.ADDON, "bad": {"Real-Debrid/Zeds Dead \u2013 Else": "damaged"},
                                              "seen": {"Real-Debrid/Zeds%20Dead%20%E2%80%93%20Else": 5}}
        listings = {"Real-Debrid/": (["Zeds%20Dead%20%E2%80%93%20Else"], [])}
        self.addCleanup(setattr, d.xbmcvfs, "listdir", d.xbmcvfs.listdir)
        d.xbmcvfs.listdir = lambda p: listings.get(p.split("base/")[-1], ([], []))
        self.addCleanup(setattr, d, "_download_size", d._download_size)
        d._download_size = lambda p, is_dir: 5
        self.assertEqual(d._autosort_new("base/"), [])
        self.assertIn("Real-Debrid/Zeds Dead \u2013 Else", self.store[d.data_file(d.AUTOSORT)]["bad"])

    def test_auto_move_progress_is_the_corner_bar(self):
        self.assertIsInstance(self.d.progress_for(self.d._AutoDialog()), self.d.BgProgress)
        self.assertNotIsInstance(self.d.progress_for(object()), self.d.BgProgress)

    def test_missing_tab_goes_back_to_the_list(self):
        rows = [{"q": "Show S01E02"}]
        ui = {"search": {"missing": None, "miss_saved": rows, "miss_offset": 3, "query": "Show S01E02"}, "focus": {}}
        self.d.ui_missing_menu(ui, None)
        st = ui["search"]
        self.assertEqual((st["missing"], st["offset"], st["query"]), (rows, 3, ""))
        self.assertNotIn("miss_saved", st)
        self.assertEqual(ui["focus"]["search"], "miss:0")

    def test_youtube_video_listed_by_its_title(self):
        d = self.d
        moved = [{"kind": "TUTORIAL", "src": "dav://x/YouTube/How%20to%20Mix.mp4",
                  "target": "D:/Tutorials/YouTube videos/How to Mix.mp4"},
                 {"kind": "TUTORIAL", "src": "dav://x/Torrents/Course/01.mp4",
                  "target": "D:/Tutorials/Big Course/01.mp4"}]
        d.record_recent(moved, "D:/")
        items = self.store[d.data_file(d.RECENT)]["items"]
        self.assertEqual([i["name"] for i in items], ["How to Mix", "Big Course"])
        self.assertEqual(items[0]["src"], "YouTube")
        rows = d.ui_moved_entries([], now=time.time())
        self.assertEqual(rows[-1][1]["file"], "D:/Tutorials/YouTube videos/How to Mix.mp4")

    def test_youtube_details_shown(self):
        d = self.d
        import youtube
        self.store[d.data_file(d.YT_META)] = {youtube.meta_key("How to Mix.mp4"): {
            "title": "How to Mix", "uploader": "DJ School", "webpage_url": "https://youtu.be/x"}}
        e = ("lib", {"name": "How to Mix", "src": "YouTube", "file": "D:/Tutorials/YouTube videos/How to Mix.mp4"})
        text = d.yt_details(e)
        self.assertIn("https://youtu.be/x", text)
        self.assertEqual(d.yt_details(("lib", {"name": "Show S01E01"})), "")

    def test_youtube_row_without_title_uses_the_file(self):
        import dlview
        self.assertEqual(dlview.name_of(("yt", {"file": "/sdcard/Download/YouTube/A Video.mp4", "url": "u"})),
                         "A Video")

    def test_back_history_has_no_loops(self):
        ui = {"page": "home", "stack": []}
        for p in ("downloads", "search", "downloads", "search"):
            self.d.ui_go(ui, p)
        self.assertEqual((ui["stack"], ui["page"]), (["home", "downloads"], "search"))


class Win(object):
    def __init__(self):
        self.focus = None

    def getFocusId(self):
        return self.focus

    def setFocus(self, c):
        self.focus = c


class NavFallback(unittest.TestCase):
    def window(self):
        w = shell.Window.__new__(shell.Window)
        w.win, w.events, w.shown, w.page = Win(), [], True, None
        w.controls = {"row:5": 1, "b:pause": 2}
        w.ids = {1: "row:5", 2: "b:pause"}
        w.nav = {"row:5": ("row:4", "b:pause", "nav:x", "b:pause")}
        return w

    def test_down_that_did_not_move_is_finished(self):
        w = self.window()
        w.win.focus = 1
        w.seen = "row:5"
        w._action(shell.ACT_DOWN)
        w.expect = (w.expect[0], w.expect[1], time.time() - 1)
        w._nudge()
        self.assertEqual(w.win.focus, 2)

    def test_down_that_moved_is_left_alone(self):
        w = self.window()
        w.win.focus = 1
        w._action(shell.ACT_DOWN)
        w.win.focus = 2
        w.expect = (w.expect[0], w.expect[1], time.time() - 1)
        w._nudge()
        self.assertEqual(w.win.focus, 2)

    def test_kodi_moved_before_the_press_was_heard_moves_once(self):
        # 2.2.4 (ticket pmym): Kodi had moved the cursor already, and it was moved on a second place
        w = self.window()
        w.nav["b:pause"] = ("row:5", "b:pause", "row:5", "b:pause")
        w.controls["b:more"] = 3
        w.ids[3] = "b:more"
        w.nav["row:5"] = ("row:4", "b:pause", "nav:x", "b:pause")
        w.nav["b:pause"] = ("row:5", "b:more", "row:5", "b:more")
        w.seen = "row:5"
        w.win.focus = 2  # Kodi already took it to b:pause
        w._action(shell.ACT_DOWN)
        w.expect = (w.expect[0], w.expect[1], time.time() - 1)
        w._nudge()
        self.assertEqual(w.win.focus, 2)


if __name__ == "__main__":
    unittest.main()


class SecondRound(unittest.TestCase):
    def test_season_packs(self):
        import torclients as t
        for title, want in (("Show S02 1080p", True), ("Show Season 3", True), ("Show S01-S05", True),
                            ("Show S02E05 1080p", False), ("Movie 2019 1080p", False)):
            self.assertEqual(t.is_season_pack(title), want, title)

    def test_sequential_asked_for_and_dropped_if_refused(self):
        import torclients as t
        sent = []

        def fake(c, uri, opener, extra):
            sent.append(extra)
            if extra:
                raise t.ClientError("it said no")
            return True
        self.addCleanup(setattr, t, "_add_transmission", t._add_transmission)
        t._add_transmission = fake
        self.assertTrue(t.send({"kind": "transmission", "url": "u"}, "magnet:x", sequential=True))
        self.assertEqual(sent, [{"sequential_download": True, "sequential": True}, {}])

    def test_badge_counts_waiting_too(self):
        import dlview
        self.addCleanup(setattr, dlview, "filter_of", dlview.filter_of)
        dlview.filter_of = lambda e: e
        self.assertEqual(dlview.badge(["active", "waiting", "done", "failed"]), 2)

    def test_focus_is_easy_to_see(self):
        self.assertNotEqual(shell.CARD_FOCUS, "FF1B2A37")
        p = shell.downloads_page({}, filters=[("all", "All", 1)], shown="all", buttons=[("clear", "Clear finished")])
        chosen = [w for w in p.widgets if w["key"] == "f:all"][0]
        self.assertIn("eef2f53", chosen["on"])  # a white edge round the chosen one with the cursor on it
