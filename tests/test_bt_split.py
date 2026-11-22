"""A season BiglyBT is still downloading: finished episodes are marked Do not download in BiglyBT, moved into
Download/Torrents for Auto move, and their leftovers removed when the season finishes."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
from test_library_folders import load_default  # noqa: E402
import torclients  # noqa: E402

VIDEO = {".mkv", ".mp4"}


class FinishedEpisodes(unittest.TestCase):
    def test_pick(self):
        f = lambda i, n, length, done, wanted=True: {"index": i, "name": n, "length": length, "done": done,
                                                    "wanted": wanted}
        files = [f(0, "Show S01/Show.S01E01.mkv", 100, 100), f(1, "Show S01/Show.S01E02.mkv", 100, 40),
                 f(2, "Show S01/Show.S01E03.mkv", 100, 100, False), f(3, "Show S01/sample.mkv", 10, 10),
                 f(4, "Show S01/Show.S01E04.nfo", 5, 5)]
        self.assertEqual([x["index"] for x in torclients.finished_episodes(files, VIDEO)], [0])
        self.assertEqual(torclients.finished_episodes(files[:1], VIDEO), [])  # one file: the normal way


class Split(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        store = self.store = {}
        d.load_cache = lambda path: __import__("copy").deepcopy(store.get(path, {}))
        d.save_cache = lambda path, c, verify=True: store.__setitem__(path, __import__("copy").deepcopy(c)) or True
        self.base = os.path.join(self.tmp, "Download") + "/"
        os.makedirs(self.base + "BiglyBT/Show S01")
        for n in ("Show.S01E01.mkv", "Show.S01E02.mkv"):
            open(self.base + "BiglyBT/Show S01/" + n, "w").write("x" * 100)
        d._phone_dav = lambda: "dav"
        d.resolve_src = lambda *a: self.base
        d.toast = lambda *a: None
        d.xbmcvfs.rename = lambda a, b: os.rename(a, b) or True
        d.xbmcvfs.delete = os.remove
        self.calls = []
        self.saved = torclients.tr_files, torclients.tr_want
        files = [{"index": 0, "name": "Show S01/Show.S01E01.mkv", "length": 100, "done": 100, "wanted": True},
                 {"index": 1, "name": "Show S01/Show.S01E02.mkv", "length": 100, "done": 30, "wanted": True}]
        torclients.tr_files = lambda c, tid: files
        torclients.tr_want = lambda c, tid, idx, wanted: self.calls.append((idx, wanted))
        self.job = {"tid": 7, "name": "Show S01", "dir": "/storage/emulated/0/Download/BiglyBT", "client": "t1"}

    def tearDown(self):
        torclients.tr_files, torclients.tr_want = self.saved
        shutil.rmtree(self.tmp, True)

    def split2(self):
        """First look marks it Do not download and waits; the next look (after the wait) moves it."""
        first = self.d._bt_split({}, self.job)
        for st in self.store.values():
            for k in st.get("split_wait", {}):
                st["split_wait"][k] -= 100
        return first, self.d._bt_split({}, self.job)

    def test_moves_finished_episode_only(self):
        self.assertEqual(self.split2(), (0, 1))  # waits one look: BiglyBT may not have written it all yet
        self.assertEqual(self.calls, [([0], False)])  # Do not download before it is moved
        self.assertTrue(os.path.exists(self.base + "Torrents/Show.S01E01.mkv"))
        self.assertTrue(os.path.exists(self.base + "BiglyBT/Show S01/Show.S01E02.mkv"))
        self.assertEqual(self.d._bt_split({}, self.job), 0)  # already moved: not again

    def test_dnd_folder(self):  # BiglyBT moved the Do-not-download file into .dnd_az!
        os.makedirs(self.base + "BiglyBT/Show S01/.dnd_az!")
        os.rename(self.base + "BiglyBT/Show S01/Show.S01E01.mkv", self.base + "BiglyBT/Show S01/.dnd_az!/Show.S01E01.mkv")
        self.assertEqual(self.split2(), (0, 1))
        self.assertTrue(os.path.exists(self.base + "Torrents/Show.S01E01.mkv"))

    def test_too_soon_waits(self):
        self.d._bt_split({}, self.job)
        self.assertEqual(self.d._bt_split({}, self.job), 0)  # not 90 seconds yet
        self.assertFalse(os.path.exists(self.base + "Torrents/Show.S01E01.mkv"))

    def test_empty_parts_download_again(self):
        self.d.has_holes = lambda *a: True
        self.assertEqual(self.split2(), (0, 0))
        self.assertEqual(self.calls, [([0], False), ([0], True)])
        self.assertTrue(os.path.exists(self.base + "BiglyBT/Show S01/Show.S01E01.mkv"))

    def test_leftover_removed_when_season_finishes(self):
        self.split2()
        open(self.base + "BiglyBT/Show S01/Show.S01E01.mkv", "w").write("x" * 3)  # BiglyBT made a part file again
        self.d._bt_leftovers("Show S01", self.base + "BiglyBT/Show S01/")
        self.assertFalse(os.path.exists(self.base + "BiglyBT/Show S01/Show.S01E01.mkv"))
        self.assertTrue(os.path.exists(self.base + "BiglyBT/Show S01/Show.S01E02.mkv"))

    def test_move_fails_wants_it_again(self):
        os.remove(self.base + "BiglyBT/Show S01/Show.S01E01.mkv")
        self.assertEqual(self.split2(), (0, 0))
        self.assertEqual(self.calls, [([0], False), ([0], True)])



class OddNames(unittest.TestCase):
    """2.1.0 (Dandadan loop): a name with [ ] and spaces is encoded in the share's address, and the phone helper
    moves it first."""
    def test_helper_moves_it_with_the_plain_names(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        d = load_default(os.path.join(tmp, "data"))
        calls = []

        class Ph(object):
            def call(self, path, body=None):
                calls.append((path, body))
                return {"ok": True}
        d._phone_quiet = lambda dlg=None: Ph()
        ok = d._bt_move_one((("BiglyBT/[EMBER] Dandadan/E01.mkv", "x"), ("h", "y")), "Torrents/E01.mkv", "z", "dav://p/")
        self.assertTrue(ok)
        self.assertEqual(calls, [("/files/move", {"src": "BiglyBT/[EMBER] Dandadan/E01.mkv", "dst": "Torrents/E01.mkv"})])

if __name__ == "__main__":
    unittest.main()
