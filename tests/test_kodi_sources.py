"""2.0.5: Sortovia adds Music Videos and YouTube videos to Kodi as video sources (sources.xml), sets what Kodi
files them as (its video database, as Kodi's Set content dialog does), and scans Music Videos after a restart."""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402

MV = "win-lib://removable/D:\\Music Videos\\"
YT = "win-lib://removable/D:\\YouTube videos\\"
OLD = """<sources>
    <programs>
        <default pathversion="1"></default>
    </programs>
    <video>
        <default pathversion="1"></default>
        <source>
            <name>TV</name>
            <path pathversion="1">win-lib://removable/D:/TV\\</path>
            <allowsharing>true</allowsharing>
        </source>
    </video>
    <music>
        <default pathversion="1"></default>
    </music>
</sources>
"""


def make_db(path):
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE path (idPath integer primary key, strPath text, strContent text, strScraper text, "
              "strHash text, scanRecursive integer, useFolderNames bool, strSettings text, noUpdate bool, "
              "exclude bool, allAudio bool, dateAdded text, idParentPath integer)")
    c.execute("INSERT INTO path (strPath, strContent, strScraper, scanRecursive, exclude) VALUES "
              "('win-lib://removable/', 'movies', 'metadata.themoviedb.org.python', 1, 0)")
    c.execute("INSERT INTO path (strPath, strContent, strScraper, exclude) VALUES (?, 'movies', 'x', 0)", (YT,))
    c.commit()
    c.close()


class Sources(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        store = self.store = {}
        d.load_cache = lambda path: dict(store.get(os.path.basename(path), {}))
        d.save_cache = lambda path, c, verify=True: store.__setitem__(os.path.basename(path), dict(c)) or True
        files = self.files = {}
        d.read_text = lambda path, limit=0: files.get(path, "")
        d.write_text = lambda path, text: files.__setitem__(path, text) or True
        self.db = os.path.join(self.tmp, "MyVideos131.db")
        make_db(self.db)
        d._db_path = lambda name: self.db
        d.backup.newest_db = lambda prefix="MyVideos": ("MyVideos131.db", 0)
        d.resolve_dest = lambda dest: ("win-lib://removable/D:\\", {})
        d.xbmcvfs.exists = lambda p: True
        self.sources = []
        d.video_sources = lambda: [d._lib_key(x) for x in self.sources]
        d.toast = lambda *a, **k: None
        props = self.props = {}
        d.home = lambda: type("H", (), {"getProperty": lambda s, k: props.get(k, ""),
                                        "setProperty": lambda s, k, v: props.__setitem__(k, v)})()
        self.built = []
        d.xbmc.executebuiltin = lambda c: self.built.append(c)

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def test_path_spelling(self):
        self.assertEqual(self.d._source_path("win-lib://removable/D:\\", "Music Videos"), MV)
        self.assertEqual(self.d._source_path("win-lib://removable/D:/", "Music Videos"), MV)

    def test_added_to_the_video_section_and_nothing_else_touched(self):
        out = self.d.sources_xml_add(OLD, [("Music Videos", MV), ("YouTube videos", YT)])
        video = out[out.index("<video>"):out.index("</video>")]
        self.assertIn("<name>Music Videos</name>", video)
        self.assertIn('<path pathversion="1">%s</path>' % MV, video)
        self.assertIn("<name>YouTube videos</name>", video)
        self.assertIn("win-lib://removable/D:/TV\\</path>", out)  # the TV source untouched
        self.assertEqual(out.count("<source>"), 3)
        self.assertNotIn("Music Videos", out[out.index("<music>"):])
        import xml.etree.ElementTree as ET
        ET.fromstring(out)  # still valid XML
        self.assertEqual(self.d.sources_xml_add(out, [("Music Videos", MV)]), out)  # twice: once

    def test_no_file_or_empty_video_section(self):
        import xml.etree.ElementTree as ET
        for text in ("", "<sources>\n    <video />\n</sources>\n", "<sources>\n</sources>\n"):
            out = self.d.sources_xml_add(text, [("Music Videos", MV)])
            root = ET.fromstring(out)
            self.assertEqual([s.find("path").text for s in root.find("video").findall("source")], [MV], text)

    def test_what_kodi_files_them_as(self):
        self.d.set_source_content(self.db, MV, "musicvideos")
        self.d.set_source_content(self.db, YT, None)
        c = sqlite3.connect(self.db)
        rows = dict((r[0], r[1:]) for r in c.execute(
            "SELECT strPath, strContent, strScraper, scanRecursive, exclude FROM path"))
        self.assertEqual(rows[MV], ("musicvideos", "metadata.local", 2147483647, 0))
        self.assertEqual(rows[YT], ("", "", 0, 1))  # (was set to movies: updated, not doubled)
        self.assertEqual(rows["win-lib://removable/"][0], "movies")  # the Movies source untouched
        self.assertEqual(c.execute("SELECT count(*) FROM path").fetchone()[0], 3)

    def test_whole_flow_then_scan_after_restart(self):
        self.store["last_settings.json"] = {"dest": "win-lib://removable/D:\\"}
        self.files[self.d.SOURCES_XML] = OLD
        self.d.add_kodi_sources(None, quiet=True)
        self.assertIn(MV, self.files[self.d.SOURCES_XML])
        self.assertEqual(self.files[self.d.SOURCES_XML + ".sortovia-bak"], OLD)  # the old one kept
        self.d.sources_after_restart()  # Kodi not restarted yet: not a source yet, nothing scanned
        self.assertEqual(self.built, [])
        self.props.clear()
        self.sources = [MV, YT]  # after the restart
        self.d.sources_after_restart()
        self.assertEqual(self.built, ["UpdateLibrary(video,%s)" % MV])
        self.props.clear()
        self.d.sources_after_restart()
        self.assertEqual(len(self.built), 1)  # once

    def test_already_there(self):
        self.store["last_settings.json"] = {"dest": "win-lib://removable/D:\\"}
        self.sources = [MV, YT]
        self.files[self.d.SOURCES_XML] = OLD
        said = []
        self.d.add_kodi_sources(type("D", (), {"ok": lambda s, *a: said.append(a)})())
        self.assertEqual(self.files[self.d.SOURCES_XML], OLD)
        self.assertIn("already", said[0][1])

    def test_moves_into_music_videos_are_scanned(self):
        self.assertTrue(self.d._is_music_video({"target": "win-lib://removable/D:\\Music Videos/x.mp4"}))
        self.assertFalse(self.d._is_music_video({"target": "win-lib://removable/D:\\Movies/x/x.mp4"}))


if __name__ == "__main__":
    unittest.main()
