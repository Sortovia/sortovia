"""2.1.2 (ticket n8d2): A on any download shows everything known about it."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402
import dlqueue  # noqa: E402


class Details(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))

    def test_season_pack_lists_each_file_and_whats_in_the_library(self):
        e = ("phone", {"id": "g1", "name": "Show S01", "kind": "Torrents", "state": "active", "pct": 50,
                       "size": 2000, "added": 1794950000, "seeds": 3, "peers": 5})
        extra = {"files": [{"name": "Show S01/Show S01E01.mkv", "length": 1000, "done": 1000},
                           {"name": "Show S01/Show S01E02.mkv", "length": 1000, "done": 0}]}
        text = "\n".join(self.d.details_lines(e, {dlqueue._key("Show S01E01.mkv")}, extra))
        for want in ("From: Torrent on the phone", "Size:", "State: downloading (50%)", "Added:",
                     "Sources: 3 seeds, 5 connected", "On the phone: Download/Torrents/Show S01",
                     "Files: 2, 1 done, 1 in your library", "Show S01E01.mkv", "in your library", "0%"):
            self.assertIn(want, text)

    def test_youtube_and_library_rows_have_details_too(self):
        text = "\n".join(self.d.details_lines(("yt", {"title": "Clip", "state": "done", "file": "YouTube/Clip.mp4",
                                                       "finished": "2026-11-17 14:02"}), set()))
        self.assertIn("Finished: 2026-11-17 14:02", text)
        self.assertIn("Download/YouTube/Clip.mp4", text)
        self.assertIn("Moved to your library", "\n".join(self.d.details_lines(("lib", {"name": "x", "t": 1794950000}),
                                                                              set())))


if __name__ == "__main__":
    unittest.main()
