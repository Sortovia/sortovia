"""2.3.8 (ticket xgkc): a new show is scanned as its own folder, spelled like the shows beside it. Scanning the whole
TV folder (Kodi can't open D:/TV/) made Kodi scan each Season folder on its own, and each became a fake show."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class NewShow(unittest.TestCase):
    def setUp(self):
        self.d = load_default(os.path.join(tempfile.mkdtemp(), "data"))

    def test_beside_existing_show(self):
        got = self.d.new_show_spelling("D:\\TV\\New Show\\", ["win-lib://removable/D:/TV/Krapopolis/"])
        self.assertEqual(got, "win-lib://removable/D:/TV/New Show/")

    def test_backslash_spelling_kept(self):
        got = self.d.new_show_spelling("D:\\TV\\New Show\\", ["win-lib://removable/D:\\\\TV\\Krapopolis\\"])
        self.assertEqual(got, "win-lib://removable/D:\\\\TV\\New Show\\")

    def test_no_show_beside_it(self):
        self.assertIsNone(self.d.new_show_spelling("D:\\TV\\New Show\\", ["win-lib://removable/E:/Other/Show/"]))
        self.assertIsNone(self.d.new_show_spelling("D:\\TV\\New Show\\", []))

    def test_scan_path_uses_it(self):
        import missing
        real = missing._rpc
        missing._rpc = lambda m, p=None: {"tvshows": [{"file": "win-lib://removable/D:/TV/Krapopolis/"}]} \
            if m == "VideoLibrary.GetTVShows" else {"sources": []}
        try:
            self.assertEqual(self.d.kodi_scan_path("D:\\TV\\New Show\\", "TV", "video"),
                             "win-lib://removable/D:/TV/New Show/")
        finally:
            missing._rpc = real


if __name__ == "__main__":
    unittest.main()
