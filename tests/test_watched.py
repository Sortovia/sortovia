"""2.3.18: watched marks follow a moved video and show under every spelling of its folder."""
import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import watched  # noqa: E402


class WatchedTest(unittest.TestCase):
    def test_parse_both_spellings(self):
        self.assertEqual(watched.parse("win-lib://removable/D:/Tutorials/Claude/a.mp4"), ("D", ("Tutorials", "Claude"), "a.mp4"))
        self.assertEqual(watched.parse("win-lib://removable/D:\\\\Tutorials\\Claude\\a.mp4"),
                         ("D", ("Tutorials", "Claude"), "a.mp4"))
        self.assertIsNone(watched.parse("dav://x/a.mp4"))

    def test_moved_file_gets_mark_in_every_spelling(self):
        recs = [("win-lib://removable/D:/Tutorials/Other/", "Bitcoin basics.mp4", 1, "2026-11-20 10:00:00", None, None)]
        out = watched.plan(recs, ["win-lib://removable/D:\\Tutorials/Crypto Trading/Bitcoin basics.mp4"])
        paths = [p for p, _ in out]
        self.assertIn("win-lib://removable/D:/Tutorials/Crypto Trading/Bitcoin basics.mp4", paths)
        self.assertIn("win-lib://removable/D:\\Tutorials\\Crypto Trading\\Bitcoin basics.mp4", paths)
        self.assertEqual(len(paths), 3)
        self.assertEqual(watched.details(*out[0]), {"file": paths[0], "media": "video", "playcount": 1,
                                                    "lastplayed": "2026-11-20 10:00:00"})

    def test_existing_spelling_not_repeated_and_resume_kept(self):
        recs = [("win-lib://removable/D:/Tutorials/Claude/", "a.mp4", 0, "2026-11-20", 120.0, 600.0)]
        out = watched.plan(recs, ["win-lib://removable/D:/Tutorials/Claude/a.mp4"])
        self.assertNotIn("win-lib://removable/D:/Tutorials/Claude/a.mp4", [p for p, _ in out])
        self.assertEqual(watched.details(*out[0])["resume"], {"position": 120.0, "total": 600.0})

    def test_mark_follows_dated_rename(self):
        recs = [("win-lib://removable/D:/Tutorials/Claude/", "a.mp4", 1, "2026-11-20", None, None)]
        out = watched.plan(recs, ["win-lib://removable/D:/Tutorials/Claude/2025-01-02 - a.mp4"])
        self.assertIn("win-lib://removable/D:/Tutorials/Claude/2025-01-02 - a.mp4", [p for p, _ in out])

    def test_unwatched_files_untouched(self):
        self.assertEqual(watched.plan([], ["win-lib://removable/D:/Tutorials/Claude/a.mp4"]), [])

    def test_records_query_runs_on_kodi_schema(self):
        c = sqlite3.connect(":memory:")
        c.executescript("CREATE TABLE path (idPath INTEGER PRIMARY KEY, strPath TEXT);"
                        "CREATE TABLE files (idFile INTEGER PRIMARY KEY, idPath INT, strFilename TEXT, playCount INT,"
                        " lastPlayed TEXT, dateAdded TEXT);"
                        "CREATE TABLE bookmark (idBookmark INTEGER PRIMARY KEY, idFile INT, timeInSeconds REAL,"
                        " totalTimeInSeconds REAL, thumbNailImage TEXT, player TEXT, playerState TEXT, type INT);"
                        "INSERT INTO path VALUES (1, 'win-lib://removable/D:/Tutorials/Claude/');"
                        "INSERT INTO files VALUES (1, 1, 'a.mp4', 1, '2026-11-20', NULL);"
                        "INSERT INTO files VALUES (2, 1, 'b.mp4', NULL, NULL, NULL);"
                        "INSERT INTO files VALUES (3, 1, 'c.mp4', NULL, NULL, NULL);"
                        "INSERT INTO bookmark VALUES (1, 3, 60, 300, '', '', '', 1);")
        self.assertEqual(sorted(r[1] for r in watched.records(c)), ["a.mp4", "c.mp4"])

    def test_real_backup_if_present(self):
        db = "/sdcard/Download/SortoviaBackups/2026-11-20 1901/MyVideos131.db"
        if not os.path.exists(db):
            self.skipTest("no backup copy here")
        c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
        self.assertGreater(len(watched.records(c)), 0)


if __name__ == "__main__":
    unittest.main()
