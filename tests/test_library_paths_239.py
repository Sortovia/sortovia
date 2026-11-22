"""2.3.9 (ticket xgkc): folders saved twice (D:/TV/Show/ and D:\\\\TV\\Show\\) merged into the / spelling, and the
whole-drive Movies setting moved to the Movies folder."""
import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import library_paths as lp  # noqa: E402

R = "win-lib://removable/"
SCHEMA = """
CREATE TABLE path (idPath INTEGER PRIMARY KEY, strPath TEXT, strContent TEXT, strScraper TEXT, strHash TEXT,
  scanRecursive INTEGER, useFolderNames BOOL, strSettings TEXT, noUpdate BOOL, exclude BOOL, allAudio BOOL,
  dateAdded TEXT, idParentPath INTEGER);
CREATE TABLE files (idFile INTEGER PRIMARY KEY, idPath INTEGER, strFilename TEXT, playCount INTEGER, lastPlayed TEXT,
  dateAdded TEXT);
CREATE TABLE bookmark (idBookmark INTEGER PRIMARY KEY, idFile INTEGER, timeInSeconds REAL, type INTEGER);
CREATE TABLE movie (idMovie INTEGER PRIMARY KEY, idFile INTEGER, c00 TEXT, c22 TEXT, c23 TEXT);
CREATE TABLE episode (idEpisode INTEGER PRIMARY KEY, idFile INTEGER, c00 TEXT, c18 TEXT, c19 TEXT);
CREATE TABLE musicvideo (idMVideo INTEGER PRIMARY KEY, idFile INTEGER, c13 TEXT, c14 TEXT);
CREATE TABLE tvshowlinkpath (idShow INTEGER, idPath INTEGER);
CREATE TRIGGER delete_file AFTER DELETE ON files FOR EACH ROW BEGIN DELETE FROM bookmark WHERE idFile=old.idFile; END;
"""


def path(c, p, content="", exclude=None, scraper=""):
    return c.execute("INSERT INTO path (strPath, strContent, strScraper, scanRecursive, exclude) VALUES (?,?,?,1,?)",
                     (p, content, scraper, exclude)).lastrowid


def file_(c, id_path, name, plays=None):
    return c.execute("INSERT INTO files (idPath, strFilename, playCount) VALUES (?,?,?)", (id_path, name, plays)).lastrowid


class Tidy(unittest.TestCase):
    def setUp(self):
        self.c = c = sqlite3.connect(":memory:", isolation_level=None)
        c.executescript(SCHEMA)
        self.root = path(c, R, "movies", scraper="metadata.themoviedb.org.python")
        self.tv = path(c, R + "D:/TV\\", "tvshows")
        path(c, R + "D:\\YouTube videos\\", "", exclude=1)
        # an episode on the / spelling, with a leftover copy on the \\ spelling holding the watched mark
        fwd = path(c, R + "D:/TV/Show/Season 01/")
        back = path(c, R + "D:\\\\TV\\Show\\Season 01\\")
        self.ep_file = file_(c, fwd, "Show S01E01.mkv")
        c.execute("INSERT INTO episode (idFile, c00, c18, c19) VALUES (?, 'Ep', ?, ?)",
                  (self.ep_file, R + "D:/TV/Show/Season 01/Show S01E01.mkv", str(fwd)))
        left = file_(c, back, "Show S01E01.mkv", plays=1)
        c.execute("INSERT INTO bookmark (idFile, timeInSeconds, type) VALUES (?, 300, 1)", (left,))
        file_(c, back, "junk.nfo")
        # an old movie only on the \\ spelling
        mback = path(c, R + "D:\\\\Movies\\Film (2020)\\")
        self.mfile = file_(c, mback, "Film (2020).mkv", plays=1)
        c.execute("INSERT INTO movie (idFile, c00, c22, c23) VALUES (?, 'Film', ?, ?)",
                  (self.mfile, R + "D:\\\\Movies\\Film (2020)\\Film (2020).mkv", str(mback)))

    def test_merge_and_move(self):
        n = lp.tidy(self.c, "D:\\Movies")
        c = self.c
        self.assertEqual(n["moved"], 1)
        self.assertEqual(n["leftovers"], 2)
        self.assertEqual(n["movies"], R + "D:/Movies\\")
        left = [p for (p,) in c.execute("SELECT strPath FROM path") if "\\\\" in p[len(R):] or "\\T" in p]
        self.assertEqual(left, [])
        # the episode keeps the watched mark and resume point from its leftover copy
        self.assertEqual(c.execute("SELECT playCount FROM files WHERE idFile=?", (self.ep_file,)).fetchone()[0], 1)
        self.assertEqual(c.execute("SELECT count(*) FROM bookmark WHERE idFile=?", (self.ep_file,)).fetchone()[0], 1)
        # the movie is on the / spelling, its path columns too, still watched
        p, pid = c.execute("SELECT c22, c23 FROM movie").fetchone()
        self.assertEqual(p, R + "D:/Movies/Film (2020)/Film (2020).mkv")
        self.assertEqual(c.execute("SELECT strPath FROM path WHERE idPath=?", (int(pid),)).fetchone()[0],
                         R + "D:/Movies/Film (2020)/")
        self.assertEqual(c.execute("SELECT playCount FROM files WHERE idFile=?", (self.mfile,)).fetchone()[0], 1)
        # Movies is the Movies folder, the whole drive isn't
        self.assertEqual(c.execute("SELECT strContent FROM path WHERE idPath=?", (self.root,)).fetchone()[0], "")
        self.assertEqual(c.execute("SELECT strContent, strScraper FROM path WHERE strPath=?",
                                   (R + "D:/Movies\\",)).fetchone(), ("movies", "metadata.themoviedb.org.python"))
        # library sources and the excluded folder stay as they were
        self.assertEqual(c.execute("SELECT strContent FROM path WHERE idPath=?", (self.tv,)).fetchone()[0], "tvshows")
        self.assertTrue(c.execute("SELECT 1 FROM path WHERE strPath=?", (R + "D:\\YouTube videos\\",)).fetchone())

    def test_twice_is_a_no_op(self):
        lp.tidy(self.c, "D:/Movies")
        n = lp.tidy(self.c, "D:/Movies")
        self.assertEqual((n["moved"], n["leftovers"], n["folders"], n["movies"]), (0, 0, 0, None))

    def test_both_spellings_in_the_library_left_alone(self):
        c = self.c
        back = c.execute("SELECT idPath FROM path WHERE strPath=?", (R + "D:\\\\TV\\Show\\Season 01\\",)).fetchone()[0]
        f = c.execute("SELECT idFile FROM files WHERE idPath=? AND strFilename='Show S01E01.mkv'", (back,)).fetchone()[0]
        c.execute("INSERT INTO episode (idFile, c00, c18, c19) VALUES (?, 'Ep again', 'x', ?)", (f, str(back)))
        n = lp.tidy(c, "D:/Movies")
        self.assertEqual(n["skipped"], 1)
        self.assertEqual(c.execute("SELECT count(*) FROM episode").fetchone()[0], 2)

    def test_not_a_drive_letter(self):
        self.assertIsNone(lp.tidy(self.c, "smb://nas/Movies")["movies"])

    def test_sources_xml(self):
        text = ("<sources>\n    <video>\n        <default pathversion=\"1\"></default>\n        <source>\n"
                "            <name>removable</name>\n            <path pathversion=\"1\">win-lib://removable/</path>\n"
                "        </source>\n        <source>\n            <name>TV</name>\n"
                "            <path pathversion=\"1\">win-lib://removable/D:/TV\\</path>\n        </source>\n"
                "    </video>\n    <music>\n        <source><name>x</name><path>win-lib://removable/</path></source>\n"
                "    </music>\n</sources>\n")
        out = lp.sources_xml_move(text, R, R + "D:/Movies\\")
        self.assertIn("<name>Movies</name>\n            <path pathversion=\"1\">win-lib://removable/D:/Movies\\</path>",
                      out)
        self.assertIn("<name>TV</name>", out)
        self.assertIn("<source><name>x</name><path>win-lib://removable/</path></source>", out)  # music untouched
        self.assertEqual(lp.sources_xml_move(out, R, R + "D:/Movies\\"), out)


if __name__ == "__main__":
    unittest.main()
