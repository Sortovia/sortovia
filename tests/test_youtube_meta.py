"""YouTube video details: matching a download to its sorted file, series names, the .nfo, and the hand-picked sort."""
import os
import sys
import types
import unittest

ADDON = os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter")
for n in ("xbmc", "xbmcgui"):
    sys.modules.setdefault(n, types.ModuleType(n))
sys.path.insert(0, ADDON)
import youtube as y  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import yt_helper as h  # noqa: E402


class Meta(unittest.TestCase):
    def test_download_and_sorted_file_share_a_key(self):
        self.assertEqual(y.meta_key("What is Song Structure？ The 5 (w⧸ Real!!) (2).mp4"),
                         y.meta_key("What is Song Structure The 5 (w- Real!!).mp4"))
        self.assertEqual(h._key("Beatmatching vs Sync： Which.mp4"), h._key("Beatmatching vs Sync： Which (2).mp4"))

    def test_merge_counts_new_videos(self):
        idx = {}
        self.assertEqual(y.merge_meta(idx, {"A.mp4": {"channel": "x"}, "B.mp4": {"channel": "y"}}), 2)
        self.assertEqual(y.merge_meta(idx, {"A (2).mp4": {"channel": "x"}}), 0)

    def test_series(self):
        self.assertTrue(y.same_series("Start a Closet Design - Step 1", "Start a Closet Design - Step 4"))
        self.assertTrue(y.same_series("DJUCED ｜ Organize your music ｜ 05 Song Analysis",
                                      "DJUCED ｜ Organize your music ｜ 02 Playlists"))
        self.assertTrue(y.same_series("Phrases - TWO MINUTE MUSIC THEORY #35", "Rhythm - TWO MINUTE MUSIC THEORY #12"))
        self.assertFalse(y.same_series("Claude 2.0 Is Here", "How to Beatmatch in 2026"))
        self.assertIsNone(y.series_base("5 Steps To Your First Beat Match"))

    def test_info_and_nfo(self):
        m = {"title": "T & U", "channel": "Chan", "upload_date": "20251014", "webpage_url": "https://y/v"}
        self.assertIn("Uploaded to YouTube:[/B] 2025-10-14", y.info_text(m))
        x = y.nfo_xml(m)
        self.assertIn("<title>T &amp; U</title>", x)
        self.assertIn("<premiered>2025-10-14</premiered>", x)
        self.assertIn("<studio>Chan</studio>", x)

    def test_helper_trims_single_video_playlists(self):
        self.assertEqual(h.trim_meta({"id": "a", "playlist_id": "a", "playlist_title": "a", "uploader": "",
                                      "channel": "C"}), {"id": "a", "channel": "C"})


if __name__ == "__main__":
    unittest.main()
