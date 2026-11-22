"""2.0.4: music videos, concerts and live sets go to Music Videos (from YouTube or anywhere), other YouTube videos
to YouTube videos instead of staying on the phone; A on a finished download moves it or deletes it."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import sortlib  # noqa: E402
from test_library_folders import load_default  # noqa: E402

YT = "Download/YouTube"
RD = "Download/Real-Debrid/x"


def where(name, folder=YT):
    parts = sortlib.plan_name(name, folder)[0]
    return "/".join(parts[:-1]) if parts else None


class MusicVideos(unittest.TestCase):
    def test_youtube(self):
        for name, folder in [
                ("Fred again... x Skrillex x Four tet - Live Coachella 2023.mp4", "Music Videos"),
                ("Skrillex - Rumble (Official Video).mp4", "Music Videos"),
                ("Boiler Room London DJ Set.mp4", "Music Videos"),
                ("Four Tet live at Alexandra Palace.mp4", "Music Videos"),
                ("Billie Eilish - Tiny Desk Concert.mp4", "Music Videos"),
                ("How to plan a DJ set.mp4", "Tutorials/Music and DJing/DJing"),  # a lesson about one
                ("Rekordbox beatgrid tutorial.mp4", "Tutorials/Music and DJing/DJing"),
                ("What's new in Ableton Live 13 - Feature Overview.mp4", "Tutorials/Music and DJing/Making music"),
                ("Recording live in Ableton tutorial.mp4", "Tutorials/Music and DJing/Making music"),
                ("Smart Closet Design Tips.mp4", "Tutorials/Closet design"),
                ("AI music is hitting boomers like crack in the 80's (River Caine).mp4", "Tutorials/AI Music"),  # 2.3.11: AI music has its own folder (ticket qze7)
                ("People Are Obsessed With Ai Music.mp4", "Tutorials/AI Music")]:
            self.assertEqual(where(name), folder, name)

    def test_other_downloads(self):
        self.assertEqual(where("Fred again... x Skrillex x Four tet - Live Coachella 2023.mp4", RD), "Music Videos")
        self.assertEqual(where("Metallica Live at Seattle 1989.mkv", RD), "Music Videos")
        self.assertEqual(where("The Concert (2009) 1080p.mkv", RD), "Movies/The Concert (2009)")  # a film
        self.assertEqual(where("Dune (2021).mkv", RD), "Movies/Dune (2021)")
        self.assertEqual(where("Live.at.Five.S01E02.mkv", RD), "TV/Live at Five/Season 01")  # an episode stays one

    def test_a_concert_search(self):
        self.assertEqual(sortlib.search_folder("boiler room sets"), ["Music Videos"])
        self.assertEqual(sortlib.search_folder("how to beatmatch"), ["Music and DJing", "DJing"])


class Dlg(object):
    def __init__(self, picks, yes=True):
        self.picks, self.yes, self.said = list(picks), yes, []

    def select(self, title, items, *a, **k):
        self.said.append(items)
        return self.picks.pop(0)

    def yesno(self, *a, **k):
        return self.yes

    def ok(self, *a, **k):
        self.said.append(a)


class Phone(object):
    def __init__(self, delete_ok=True):
        self.calls, self.delete_ok = [], delete_ok

    def call(self, path, body=None):
        self.calls.append((path, body))
        if path == "/files/delete":
            return {"ok": 1} if self.delete_ok else {"error": "busy"}
        return {"ok": 1}


class FinishedRow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.share = os.path.join(self.tmp, "share") + "/"
        os.makedirs(self.share + "Real-Debrid/Show S18E01")
        os.makedirs(self.share + "YouTube")
        open(self.share + "YouTube/Clip.mp4", "w").write("x")
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        d._phone_dav = lambda: self.share
        d.toast = lambda *a, **k: None
        self.moved = []
        d.move_picked = lambda dlg, picks: self.moved.append(picks)

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def rd(self):
        return ("phone", {"id": "g1", "name": "ep.mkv", "kind": "Real-Debrid", "folder": "Show S18E01",
                          "state": "complete", "size": 1, "pct": 100.0})

    def test_where_on_the_phone(self):
        self.assertEqual(self.d._phone_item(self.rd()), ("Real-Debrid", "Show S18E01"))
        self.assertEqual(self.d._phone_item(("yt", {"file": "/x/YouTube/Clip.mp4"})), ("YouTube", "Clip.mp4"))
        self.assertEqual(self.d._phone_item(("bt", {"name": "Album"})), ("Torrents", "Album"))
        self.assertIsNone(self.d._phone_item(("box", {"name": "x"})))

    def test_a_moves_it(self):
        dlg = Dlg([1])
        self.d.ui_download_menu(dlg, Phone(), self.rd())
        self.assertEqual(dlg.said[0], ["Show details", "Move it to the library now", "Remove from the list (keep the files)", "Remove from the list and delete the files"])
        self.assertEqual(self.moved, [[("Real-Debrid", "Show S18E01")]])

    def test_already_gone_says_so(self):
        shutil.rmtree(self.share + "Real-Debrid/Show S18E01")
        dlg = Dlg([1])
        self.d.ui_download_menu(dlg, Phone(), self.rd())
        self.assertEqual(self.moved, [])
        self.assertIn("isn't in Download/Real-Debrid", dlg.said[-1][1])

    def test_remove_and_delete(self):
        phone = Phone()
        self.d.ui_download_menu(Dlg([3]), phone, self.rd())
        self.assertEqual(phone.calls, [("/files/delete", {"path": "Real-Debrid/Show S18E01"}),
                                       ("/tor/remove", {"id": "g1"})])

    def test_remove_keeps_the_files(self):
        phone = Phone()
        self.d.ui_download_menu(Dlg([2]), phone, self.rd())
        self.assertEqual(phone.calls, [("/tor/remove", {"id": "g1"})])

    def test_a_failed_delete_keeps_it_on_the_list(self):
        phone, dlg = Phone(delete_ok=False), Dlg([3])
        self.d.ui_download_menu(dlg, phone, self.rd())
        self.assertEqual([c[0] for c in phone.calls], ["/files/delete"])
        self.assertIn("Couldn't delete", dlg.said[-1][1])

    def test_no_is_no(self):
        phone = Phone()
        self.d.ui_download_menu(Dlg([3], yes=False), phone, self.rd())
        self.assertEqual(phone.calls, [])

    def test_youtube_video_deleted(self):
        phone = Phone()
        j = {"id": "y1", "state": "done", "file": "/tmp/YouTube/Clip.mp4", "title": "Clip"}
        self.d.ui_download_menu(Dlg([3]), phone, ("yt", j))
        self.assertEqual(phone.calls, [("/files/delete", {"path": "YouTube/Clip.mp4"}), ("/yt/cancel", {"id": "y1"})])


class EveryDownloadHasAMenu(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = load_default(os.path.join(self.tmp, "data"))
        self.d.toast = lambda *a, **k: None

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def labels(self, e, pick=-1, phone=None):
        dlg = Dlg([pick])
        self.d.ui_download_menu(dlg, phone or Phone(), e)
        return dlg.said[0]

    def test_waiting_on_the_phone(self):
        phone = Phone()
        e = ("phone", {"id": "g7", "name": "Album", "kind": "Torrents", "state": "waiting"})
        self.assertEqual(self.labels(e)[1:3], ["Start now (ahead of the queue)", "Move to the top of the queue"])
        self.assertNotIn("Pause", self.labels(e))  # 2.1.0: only queued, so nothing to pause
        self.labels(e, 2, phone)
        self.assertEqual(phone.calls, [("/tor/position", {"id": "g7", "to": "top"})])

    def test_paused_resumes_and_downloading_pauses(self):
        self.assertEqual(self.labels(("phone", {"id": "g", "name": "x", "state": "paused"}))[1], "Resume")
        self.assertEqual(self.labels(("phone", {"id": "g", "name": "x", "kind": "Real-Debrid", "state": "active"}))[1],
                         "Pause")

    def test_biglybt_both_ways_off_the_list(self):
        called = []
        self.d._bt_client = lambda cid: {"kind": "transmission"}
        import torclients
        from unittest import mock
        p = mock.patch.object(torclients, "act", lambda c, tids, what, **k: called.append(what))
        p.start()
        self.addCleanup(p.stop)
        e = ("bt", {"client": "c1", "tid": 3, "name": "Season 1", "state": "active", "where": "BiglyBT"})
        labels = self.labels(e)
        self.assertIn("Remove from the list (keep the files)", labels)
        self.labels(e, labels.index("Remove from the list and delete the files"))
        self.assertEqual(called, ["remove_delete"])  # (asked first: yes)

    def test_youtube_queued(self):
        labels = self.labels(("yt", {"id": "y", "state": "queued", "title": "Clip"}))
        self.assertEqual(labels, ["Show details", "Pause", "Remove from the list (keep the files)",
                                  "Remove from the list and delete the files"])  # 2.1.0: no Start now/Stop


class FilterLook(unittest.TestCase):
    def test_count_bubbles_fit(self):
        import shell
        self.assertEqual(shell.badge_width(7), shell.badge_width(10))  # 2.2.7: 9 -> 10 is not a new page
        self.assertGreaterEqual(shell.badge_width(125), 37)
        self.assertGreater(shell.badge_width(1250), shell.badge_width(125))

    def test_choosing_a_filter_remakes_the_buttons(self):
        import shell
        from test_shell import fake_kodi
        saved = dict((k, sys.modules.get(k)) for k in ("xbmcgui", "xbmc"))
        self.addCleanup(lambda: [sys.modules.__setitem__(k, v) if v else sys.modules.pop(k, None)
                                 for k, v in saved.items()])
        sys.modules["xbmcgui"], sys.modules["xbmc"] = fake_kodi()
        w = shell.Window()
        filters = [("all", "All", 125), ("done", "Finished", 93)]
        w.show(shell.downloads_page({}, filters=filters, shown="all"))
        first = list(w.win.added)
        w.show(shell.downloads_page({}, filters=filters, shown="done"))
        self.assertNotEqual(w.win.added, first)  # made again, with the chosen look on Finished
        b = [c for c in w.win.added if c.getId() == w.controls["f:done"].getId()][0]
        self.assertIn("[B]Finished[/B]", b.a[4])

    def test_a_chosen_button_under_the_cursor_is_dark_green_with_white_text(self):
        import shell
        page = shell.search_page({}, sort="best")
        b = [x for x in page.widgets if x["key"] == "sort:best"][0]
        self.assertIn(shell.TEAL_FOCUS[2:].lower(), b["on"].lower())
        self.assertEqual(b["focus_color"], shell.FG)


class OldMusicVideosMove(unittest.TestCase):
    def test_sets_and_concerts_sorted_before_move_once(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        d = load_default(os.path.join(tmp, "data"))
        store = {}
        d.load_cache = lambda path: dict(store.get(path, {}))
        d.save_cache = lambda path, c, verify=True: store.__setitem__(path, dict(c)) or True
        drive = os.path.join(tmp, "D") + "/"
        for rel in ("Tutorials/Music and DJing/DJ sets and mixes/Boiler Room Set.mp4",
                    "Music and DJing/DJ sets and mixes/Essential Mix 2024.mp4",
                    "Tutorials/Music and DJing/Music videos/Song (Official Video).mp4",
                    "Tutorials/Music and DJing/DJing/Beatgrid lesson.mp4",
                    "Movies/Fred Again X Skrillex X Four Tet - Live Coachella 2023/Fred Again Coachella.mp4",
                    "Movies/Dune (2021)/Dune (2021).mkv"):
            os.makedirs(os.path.dirname(drive + rel), exist_ok=True)
            open(drive + rel, "w").write("x" * 10)
        last = {"dest": drive}
        d.move_file = lambda a, b, known_size=None: (os.rename(a, b) or True, "moved")
        self.assertEqual(d._rescue_music_videos(last), 4)
        self.assertEqual(sorted(os.listdir(drive + "Music Videos")),
                         ["Boiler Room Set.mp4", "Essential Mix 2024.mp4", "Fred Again Coachella.mp4",
                          "Song (Official Video).mp4"])
        self.assertTrue(os.path.exists(drive + "Tutorials/Music and DJing/DJing/Beatgrid lesson.mp4"))  # a lesson stays
        self.assertTrue(os.path.exists(drive + "Movies/Dune (2021)/Dune (2021).mkv"))
        self.assertEqual(d._rescue_music_videos(last), 0)  # once only


class HelperDeletes(unittest.TestCase):
    def test_youtube_folder_can_be_deleted_from_but_not_the_rest(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
        import yt_helper
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        os.makedirs(os.path.join(tmp, "YouTube"))
        open(os.path.join(tmp, "YouTube", "a.mp4"), "w").write("x")
        open(os.path.join(tmp, "notes.txt"), "w").write("x")
        old = yt_helper.SHARE
        yt_helper.SHARE = tmp
        yt_helper.log = lambda *a: None
        try:
            self.assertEqual(yt_helper.delete_in_share("YouTube/a.mp4"), {"ok": 1})
            self.assertFalse(os.path.exists(os.path.join(tmp, "YouTube", "a.mp4")))
            self.assertIn("error", yt_helper.delete_in_share("notes.txt"))
            self.assertIn("error", yt_helper.delete_in_share("YouTube/../notes.txt"))
            self.assertTrue(os.path.exists(os.path.join(tmp, "notes.txt")))
        finally:
            yt_helper.SHARE = old


if __name__ == "__main__":
    unittest.main()
