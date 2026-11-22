"""Phone space: finished downloads move into Download one file at a time and carry on after a full phone,
music archives are unpacked on the phone, and music read from inside an archive is named after the archive."""
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class Helper(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        import yt_helper
        self.y = yt_helper
        self.share = os.path.join(self.tmp, "share")
        os.makedirs(os.path.join(self.share, "Torrents"))
        self.old = yt_helper.SHARE, yt_helper._free
        yt_helper.SHARE = self.share
        yt_helper._free = lambda: 10 ** 12

    def tearDown(self):
        self.y.SHARE, self.y._free = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def work(self, name, files):
        src = os.path.join(self.tmp, "work", name)
        for f, data in files.items():
            os.makedirs(os.path.dirname(os.path.join(src, f)), exist_ok=True)
            with open(os.path.join(src, f), "wb") as h:
                h.write(data)
        return src

    def test_folder_moves_whole(self):
        src = self.work("Show S01", {"e1.mkv": b"a" * 10, "sub/e2.mkv": b"b" * 5})
        final = self.y._into_share(src, os.path.join(self.share, "Torrents", "Show S01"))
        self.assertTrue(os.path.isfile(os.path.join(final, "sub", "e2.mkv")))
        self.assertFalse(os.path.exists(src))

    def test_full_phone_stops_then_carries_on(self):
        src = self.work("Big", {"a.mkv": b"a" * 10, "b.mkv": b"b" * 10})
        room = [10 + self.y.KEEP_FREE]  # room for one file, then none

        def free():
            return room[0]
        self.y._free = free
        real = self.y._move_file

        def move(a, b):
            real(a, b)
            room[0] = 0
        self.y._move_file = move
        try:
            with self.assertRaises(OSError):
                self.y._into_share(src, os.path.join(self.share, "Torrents", "Big"))
        finally:
            self.y._move_file = real
        hidden = os.path.join(self.share, "Torrents", ".Big.part")
        self.assertEqual(len(os.listdir(hidden)), 1)  # one moved, nothing half-copied
        self.assertEqual(len(os.listdir(src)), 1)  # the other still in the work folder, not twice
        self.y._free = lambda: 10 ** 12
        final = self.y._into_share(src, os.path.join(self.share, "Torrents", "Big"))
        self.assertEqual(sorted(os.listdir(final)), ["a.mkv", "b.mkv"])
        self.assertFalse(os.path.exists(hidden))

    def test_unpack_zip_with_music(self):
        z = os.path.join(self.share, "Torrents", "Artist - Album.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("01 - One.mp3", b"x" * 100)
            f.writestr("cover.jpg", b"y" * 10)
        r = self.y.unpack_music("Torrents/Artist - Album.zip")
        self.assertEqual(r, {"ok": "Torrents/Artist - Album"})
        self.assertTrue(os.path.isfile(os.path.join(self.share, "Torrents", "Artist - Album", "01 - One.mp3")))
        self.assertFalse(os.path.exists(z))

    def test_no_music_left_alone(self):
        z = os.path.join(self.share, "Torrents", "Film.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("film.mkv", b"x" * 100)
        self.assertEqual(self.y.unpack_music("Torrents/Film.zip"), {"error": "no music inside"})
        self.assertTrue(os.path.exists(z))

    def test_never_outside_the_share(self):
        self.assertIn("error", self.y.unpack_music("../x.zip"))
        self.assertIn("error", self.y.move_in_share("Torrents", "../out"))


class ArchiveNames(unittest.TestCase):
    def test_named_after_the_archive(self):
        d = load_default(tempfile.mkdtemp())
        path = ("archive://win-lib%3A%2F%2Fremovable%2FD%3A%5C%5C_Sortovia%20temp%2Farc-1-0%2F"
                "big.gigantic.brighter.future.2.2022.rar/02 - Deja Vu.mp3")
        self.assertEqual(d.archive_folder(path), "/big.gigantic.brighter.future.2.2022/")
        self.assertEqual(d.archive_folder("archive://x%2FArtist%20-%20Album.zip/CD1/01.mp3"), "/Artist - Album/CD1/")


if __name__ == "__main__":
    unittest.main()


class Trackers(unittest.TestCase):
    def test_same_list_as_the_phone(self):
        import torclients
        import yt_helper
        self.assertEqual(torclients.TRACKERS, yt_helper.TRACKERS)

    def test_only_missing_ones_a_few_at_a_time(self):
        import torclients
        sent = []

        def rpc(c, method, opener=None, args=None):
            if method == "torrent-get":
                return {"arguments": {"torrents": [{"trackers": [
                    {"announce": "http://tracker.opentrackr.org:1337/announce"}, {"announce": "DHT: Running"}]}]}}
            sent.append(args["trackerAdd"])
            return {"result": "success"}
        real = torclients._rpc_transmission
        torclients._rpc_transmission = rpc
        try:
            n = torclients.tr_add_trackers({"url": "x"}, 1)
        finally:
            torclients._rpc_transmission = real
        self.assertEqual(n, len(torclients.TRACKERS) - 1)  # opentrackr already there (over http)
        self.assertTrue(all(len(b) <= 3 for b in sent))
        self.assertNotIn("udp://tracker.opentrackr.org:1337/announce", sum(sent, []))
