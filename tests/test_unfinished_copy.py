"""1.67.2: unfinished BiglyBT files (full size, empty parts), empty copies, and Auto move's retries."""
import os, shutil, tempfile, unittest
from test_bt_split import load_default


class LocalFile(object):
    def __init__(self, path, mode="r"):
        self.f = open(path, "rb" if mode == "r" else "wb")

    def seek(self, pos, whence=0):
        return self.f.seek(pos, whence)

    def readBytes(self, n=-1):
        return bytearray(self.f.read(n))

    def write(self, data):
        self.f.write(data if isinstance(data, (bytes, bytearray)) else data.encode())
        return True

    def close(self):
        self.f.close()


class Unfinished(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = load_default(os.path.join(self.tmp, "data"))
        self.d.xbmcvfs.File = LocalFile

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def make(self, name, hole_at=None):
        p = os.path.join(self.tmp, name)
        data = bytearray(os.urandom(2 * 1024 * 1024))
        if hole_at is not None:
            data[hole_at:hole_at + 200 * 1024] = bytes(200 * 1024)
        open(p, "wb").write(data)
        return p, len(data)

    def test_whole_file_has_no_holes(self):
        self.assertFalse(self.d.has_holes(*self.make("a.mkv")))

    def test_empty_middle_found(self):
        self.assertTrue(self.d.has_holes(*self.make("b.mkv", hole_at=1000 * 1024)))

    def test_empty_end_found(self):
        self.assertTrue(self.d.has_holes(*self.make("c.mkv", hole_at=2 * 1024 * 1024 - 200 * 1024)))

    def test_tries(self):
        self.assertEqual(self.d._tries(1), (self.d.AUTO_TRIES, 0.0))  # before 1.67.2: done
        self.assertFalse(self.d._due([1, 1000.0], 1000.0 + 60))  # too soon
        self.assertTrue(self.d._due([1, 1000.0], 1000.0 + self.d.RETRY_GAP))
        self.assertFalse(self.d._due([self.d.AUTO_TRIES, 0.0], 10 ** 9))  # tried enough


if __name__ == "__main__":
    unittest.main()


class ScanFolders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = load_default(os.path.join(self.tmp, "data"))

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def test_show_not_season(self):
        f = self.d.scan_folder_of("win-lib://removable/D:\\TV\\Show\\Season 01\\Show S01E01.mkv", "TV")
        self.assertEqual(f.replace("\\", "/").rstrip("/"), "win-lib://removable/D:/TV/Show")

    def test_movie_and_album(self):
        f = self.d.scan_folder_of("D:/Movies/Film (2020)/Film (2020).mkv", "MOVIE")
        self.assertEqual(f.replace("\\", "/").rstrip("/"), "D:/Movies/Film (2020)")
        f = self.d.scan_folder_of("D:/Music/Band/Album/01 Song.mp3", "MUSIC")
        self.assertEqual(f.replace("\\", "/").rstrip("/"), "D:/Music/Band/Album")


class RdDetails(unittest.TestCase):
    def test_lines(self):
        d = load_default(os.path.join(tempfile.mkdtemp(), "data"))
        lines = d.rd_detail_lines({"status": "downloading", "progress": 50, "bytes": 2e9, "speed": 1e6,
                                   "seeders": 7, "added": "2026-11-12T10:00:00.000Z"})
        self.assertIn("Real-Debrid: downloading - 50%", lines)
        self.assertIn("Seeders: 7", lines)
        self.assertIn("Time left: about 16 min", lines)
        stuck = d.rd_detail_lines({"status": "downloading", "progress": 99, "bytes": 1e9, "speed": 0})
        self.assertIn("Time left: unknown - nothing is coming in right now", stuck)
