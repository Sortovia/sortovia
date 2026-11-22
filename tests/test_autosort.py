"""Finished downloads moved to the Xbox by themselves: the stand-in dialog moves in the background and never
replaces, and each finished download is sorted once."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class AutoSort(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.d = load_default(self.data)
        store = {}  # the stubbed Kodi can't write files: keep them in memory
        self.d.load_cache = lambda path: dict(store.get(path, {}))
        self.d.save_cache = lambda path, c, verify=True: store.__setitem__(path, dict(c)) or True
        self.share = tempfile.mkdtemp() + "/"
        os.makedirs(self.share + "Torrents/Album A")
        os.makedirs(self.share + "Real-Debrid")

    def tearDown(self):
        shutil.rmtree(self.data, True)
        shutil.rmtree(self.share, True)

    def test_dialog_answers(self):
        q = self.d._AutoDialog()
        self.assertEqual(q.select("Sortovia - scan finished: 2 files (music)", ["bg", "full"]), 0)
        self.assertEqual(q.select("Sortovia - scan finished: 0 files () - nothing to move", ["list", "Done"]), -1)
        self.assertFalse(q.yesno("Sortovia", "Replace existing copy?"))

    def test_each_download_once(self):
        open(self.share + "Torrents/Album A/01.mp3", "w").write("x" * 10)
        self.assertEqual(self.d._autosort_new(self.share), [])  # first look: is it still growing?
        new = self.d._autosort_new(self.share)
        self.assertEqual(new, [("Torrents", ["Album A"])])
        self.d.save_cache(self.d.data_file(self.d.AUTOSORT), {"v": 2, "tried": {"Torrents/Album A": 1}})
        self.assertEqual(self.d._autosort_new(self.share), [])
        os.makedirs(self.share + "Torrents/Album B")
        open(self.share + "Torrents/Album B/01.mp3", "w").write("x" * 10)
        self.d._autosort_new(self.share)
        self.assertEqual([f for f, _ in self.d._autosort_new(self.share)], ["Torrents"])

    def test_waits_for_unfinished(self):
        open(self.share + "Torrents/Album A/01.mp3", "w").write("x" * 10)
        open(self.share + "Torrents/movie.mkv", "w").close()  # BiglyBT has only made the empty file so far
        for _ in range(3):
            self.assertEqual(self.d._autosort_new(self.share), [])
            self.assertTrue(self.d.WAITING[0])
        open(self.share + "Torrents/movie.mkv", "w").write("y" * 5)  # growing
        self.assertEqual(self.d._autosort_new(self.share), [])
        open(self.share + "Torrents/movie.mkv", "w").write("y" * 50)
        self.assertEqual(self.d._autosort_new(self.share), [])
        self.assertEqual(self.d._autosort_new(self.share), [("Torrents", ["Album A", "movie.mkv"])])

    def test_busy_in_biglybt(self):
        open(self.share + "Torrents/Album A/01.mp3", "w").write("x" * 10)
        self.d._autosort_new(self.share, ["Album A"])
        self.assertEqual(self.d._autosort_new(self.share, ["Album A"]), [])
        self.d._autosort_new(self.share)
        self.assertEqual(self.d._autosort_new(self.share), [("Torrents", ["Album A"])])

    def test_empty_for_good_is_left(self):
        open(self.share + "Torrents/Album A/01.mp3", "w").write("x" * 10)
        open(self.share + "Torrents/broken.mkv", "w").close()
        found = []
        for _ in range(self.d.EMPTY_LOOKS + 1):
            found = self.d._autosort_new(self.share) or found
        self.assertEqual(found, [("Torrents", ["Album A"])])

    def test_youtube_too(self):
        os.makedirs(self.share + "YouTube")
        open(self.share + "YouTube/.Lesson 1.mp4.part", "w").close()  # still being copied in
        self.assertNotIn("YouTube", [f for f, _ in self.d._autosort_new(self.share)])
        open(self.share + "YouTube/Lesson 1.mp4", "w").write("v" * 10)
        self.d._autosort_new(self.share)
        self.assertIn(("YouTube", ["Lesson 1.mp4"]), self.d._autosort_new(self.share))

    def test_turned_off(self):
        self.assertTrue(self.d.autosort_on())
        self.d.save_cache(self.d.data_file(self.d.AUTOSORT), {"off": True})
        self.assertFalse(self.d.autosort_on())


    def test_only_the_folder_still_downloading_waits(self):
        todo = [("Real-Debrid", ["Show S18E01", "Course"]), ("Torrents", ["Album A"])]
        tor = [{"kind": "Real-Debrid", "state": "active", "folder": "Course"},
               {"kind": "Real-Debrid", "state": "paused", "folder": "Show S18E01"}]  # paused: not arriving
        self.assertEqual(self.d._rd_hold_back(todo, tor), [("Real-Debrid", ["Show S18E01"]), ("Torrents", ["Album A"])])
        old_helper = [{"kind": "Real-Debrid", "state": "active"}]  # no "folder": everything waits, as before
        self.assertEqual(self.d._rd_hold_back(todo, old_helper), [("Torrents", ["Album A"])])
        self.assertEqual(self.d._rd_hold_back(todo, []), todo)
        self.assertEqual(self.d._rd_hold_back([("Real-Debrid", ["Course"])], tor), [])

    def test_watcher_moves_a_finished_episode_while_a_course_downloads(self):
        d = self.d
        os.makedirs(self.share + "Real-Debrid/Show S18E01")
        os.makedirs(self.share + "Real-Debrid/Course")
        open(self.share + "Real-Debrid/Show S18E01/ep.mkv", "w").write("x" * 100)
        open(self.share + "Real-Debrid/Course/part.rar", "w").write("x" * 50)
        d.save_cache(d.data_file("last_settings.json"), {"dest": "D:\\"})
        tor = [{"kind": "Real-Debrid", "state": "active", "folder": "Course", "name": "part.rar"}]
        ran = []
        d.autosort_on = lambda: True
        d._phone_quiet = lambda dlg=None: object()
        d._phone_tor_jobs = lambda phone: (tor, "")
        d.bt_jobs = lambda phone=None: []
        d.phone_unpack_music = lambda phone: None
        d._phone_dav = lambda: self.share
        d.resolve_src = lambda src, dlg: src
        d._rescue_courses = d._rescue_short_shows = lambda last: None
        d.unpack_phone_albums = lambda dlg, src, only=None: (None,)
        d.toast = lambda *a, **k: None
        d.run = lambda dlg, spath, src, *a: ran.append((src, sorted(d.RUN_ONLY[0] or []) if d.RUN_ONLY[0] else None))
        props = {}
        d.home = lambda: type("H", (), {"getProperty": lambda s, k: props.get(k, ""),
                                        "setProperty": lambda s, k, v: props.__setitem__(k, v),
                                        "clearProperty": lambda s, k: props.pop(k, None)})()
        d._version_on_disk = lambda: "2"
        looks = []
        sys.modules["xbmc"].Monitor = lambda: type("M", (), {
            "abortRequested": lambda s: False, "waitForAbort": lambda s, t: looks.append(t) or len(looks) >= 3})()
        d.phone_autosort()
        self.assertEqual(ran, [(self.share + "Real-Debrid/", ["show s18e01"])])  # settled on the second look; only it
        self.assertIn("Real-Debrid/Show S18E01", d.load_cache(d.data_file(d.AUTOSORT))["tried"])
        self.assertNotIn("Real-Debrid/Course", d.load_cache(d.data_file(d.AUTOSORT))["tried"])

    def test_a_new_version_tries_again_what_was_left(self):
        d = self.d
        open(self.share + "Torrents/Album A/01.mp3", "w").write("x" * 10)
        d.save_cache(d.data_file(d.AUTOSORT), {"v": "Sortovia 1.0", "tried": {"Torrents/Album A": [3, 0]}})
        d._autosort_new(self.share)
        self.assertEqual(d.load_cache(d.data_file(d.AUTOSORT))["tried"], {})


if __name__ == "__main__":
    unittest.main()


class StuckOnRealDebrid(unittest.TestCase):
    def setUp(self):
        self.d = load_default(tempfile.mkdtemp())
        store = {}
        self.d.load_cache = lambda path: dict(store.get(path, {}))
        self.d.save_cache = lambda path, c, verify=True: store.__setitem__(path, __import__("copy").deepcopy(c)) or True
        self.sent = []
        self.d.rd_fallback = lambda dlg, rel, to=None: self.sent.append(rel) or True
        self.d.toast = lambda *a: None

        class RD(object):
            deleted = []
            last = {"status": "downloading", "progress": 0}

            def delete(s, tid):
                s.deleted.append(tid)
        self.rd = RD()
        self.item = {"id": "T1", "name": "Pillz", "uri": "magnet:?xt=urn:btih:1", "folder": "x/"}
        self.d.rd_queue_save([dict(self.item)])

    def test_gives_up_after_no_progress(self):
        d = self.d
        self.assertFalse(d._rd_stalled(self.rd, self.item, now=1000))
        self.assertFalse(d._rd_stalled(self.rd, self.item, now=1000 + d.RD_STALL - 1))
        self.assertTrue(d._rd_stalled(self.rd, self.item, now=1000 + d.RD_STALL + 1))
        self.assertEqual(self.rd.deleted, ["T1"])
        self.assertEqual(self.sent[0][0]["magnet"], "magnet:?xt=urn:btih:1")
        self.assertEqual(d.rd_queue(), [])

    def test_progress_resets_the_clock(self):
        d = self.d
        d._rd_stalled(self.rd, self.item, now=1000)
        self.rd.last = {"status": "downloading", "progress": 5}
        self.assertFalse(d._rd_stalled(self.rd, self.item, now=1000 + d.RD_STALL + 1))
        self.assertFalse(d._rd_stalled(self.rd, self.item, now=1000 + 2 * d.RD_STALL))
        self.assertEqual(self.sent, [])


class AlbumPictures(unittest.TestCase):
    def setUp(self):
        self.d = load_default(tempfile.mkdtemp())

    def test_main_picture_becomes_cover(self):
        n = self.d.cover_name
        self.assertEqual(n("cover (1).jpg", ["cover (1).jpg"]), "cover.jpg")
        self.assertEqual(n("Cover by V.....jpg", ["Cover by V.....jpg"]), "cover.jpg")
        self.assertEqual(n("Skrillex - Album.JPEG", ["Skrillex - Album.JPEG"]), "cover.jpg")
        self.assertEqual(n("art.png", ["art.png"]), "cover.png")

    def test_others_keep_their_names(self):
        n = self.d.cover_name
        pics = ["back.jpg", "Front scan.jpg", "inlay.jpg"]
        self.assertEqual(n("Front scan.jpg", pics), "cover.jpg")
        self.assertEqual(n("back.jpg", pics), "back.jpg")
        self.assertEqual(n("inlay.jpg", ["folder.jpg", "inlay.jpg"]), "inlay.jpg")  # it has a cover already
        self.assertEqual(n("folder.jpg", ["folder.jpg", "inlay.jpg"]), "folder.jpg")


class LeftoverArt(unittest.TestCase):
    """Pictures left behind by an older sort find their album in the library by the folder's name."""
    def setUp(self):
        self.d = load_default(tempfile.mkdtemp())
        self.lib = tempfile.mkdtemp() + "/"
        self.src = tempfile.mkdtemp() + "/"
        os.makedirs(self.lib + "Music/Skrillex/Recess")
        os.makedirs(self.lib + "Music/Excision/Onyx")
        open(self.lib + "Music/Excision/Onyx/folder.jpg", "w").close()
        d = self.d

        def listdir(p):
            names = os.listdir(p) if os.path.isdir(p) else []
            return ([n for n in names if os.path.isdir(os.path.join(p, n))],
                    [n for n in names if os.path.isfile(os.path.join(p, n))])
        d.xbmcvfs.listdir = listdir
        d.kind_root = lambda kind, dest: dest + kind + "/"
        d.MUSIC_SEEN.clear()

    def pic(self, folder, name):
        os.makedirs(self.src + folder, exist_ok=True)
        open(self.src + folder + "/" + name, "w").close()
        return self.src + folder + "/" + name

    def test_goes_to_its_album_as_cover(self):
        p = self.pic("Skrillex - Recess [2014] [Mp3-320]-V3nom [GLT]", "Cover by V.....jpg")
        target, kind, _ = self.d.plan_cover(p, "Cover by V.....jpg", self.lib)
        self.assertEqual(target, self.lib + "Music/Skrillex/Recess/cover.jpg")
        self.assertEqual(kind, "MUSIC")

    def test_album_with_a_cover_keeps_it(self):
        p = self.pic("Excision - Onyx (2022) Mp3 320kbps [PMEDIA]", "cover (1).jpg")
        # the album has its art already: this picture is a leftover (to _Unpacked), not copied in
        self.assertIsNone(self.d.plan_cover(p, "cover (1).jpg", self.lib))

    def test_encoded_folder_name_still_finds_the_album(self):
        p = self.pic("Skrillex%20-%20Recess%20%5B2014%5D%20%5BMp3-320%5D", "front.jpg")
        self.assertEqual(self.d.plan_cover(p, "front.jpg", self.lib)[0], self.lib + "Music/Skrillex/Recess/cover.jpg")

    def test_unknown_album_stays(self):
        p = self.pic("Nobody - Nothing (2020)", "cover.jpg")
        self.assertIsNone(self.d.plan_cover(p, "cover.jpg", self.lib))
        p = self.pic("Holiday photos", "beach.jpg")
        self.assertIsNone(self.d.plan_cover(p, "beach.jpg", self.lib))
