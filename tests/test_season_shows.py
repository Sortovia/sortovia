"""Nov 15: Auto move scanned D:\\TV/Show/ (a spelling Kodi didn't know); Kodi made a "show" of each Season folder
(Club Friday from Always Sunny's), and the clean-up then removed the real show for holding them."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402

IASIP = "win-lib://removable/D:/TV/Its Always Sunny in Philadelphia/"


class Shows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = load_default(os.path.join(self.tmp, "data"))
        import missing
        self.real_rpc = missing._rpc

    def tearDown(self):
        import missing
        missing._rpc = self.real_rpc
        shutil.rmtree(self.tmp, True)

    def test_season_folders_go_the_real_show_stays(self):
        shows = [{"tvshowid": 1, "label": "It's Always Sunny in Philadelphia", "file": IASIP, "episode": 150},
                 {"tvshowid": 2, "label": "Club Friday Season 12", "file": IASIP + "Season 12/", "episode": 0},
                 {"tvshowid": 3, "label": "America's Funniest Home Videos", "file": IASIP + "Season 03/", "episode": 10},
                 {"tvshowid": 4, "label": "Paragon", "file": "win-lib://removable/D:/TV/Paragon/", "episode": 24}]
        bad = {sh["tvshowid"]: why for sh, why in self.d.wrong_shows(shows, "d:/tv")}
        self.assertEqual(sorted(bad), [2, 3])  # even the one with episodes; never the real show
        self.assertEqual(bad[3], "made from a season folder")

    def test_a_folder_called_videos_is_not_a_show(self):
        """2.0.8: anime extras in D:\\TV\\Videos\\Season 00 became America's Funniest Home Videos."""
        shows = [{"tvshowid": 5, "label": "America's Funniest Home Videos", "file": "win-lib://removable/D:\\\\TV\\Videos\\",
                  "episode": 1},
                 {"tvshowid": 6, "label": "Paragon", "file": "win-lib://removable/D:/TV/Paragon/", "episode": 24}]
        bad = {sh["tvshowid"]: why for sh, why in self.d.wrong_shows(shows, "d:/tv")}
        self.assertEqual(bad, {5: self.d.GENERIC_SHOW})

    def rpc(self, shows, sources):
        import missing
        missing._rpc = lambda method, params=None: {"tvshows": shows} if method == "VideoLibrary.GetTVShows" \
            else {"sources": sources}
        self.d.library_folder = lambda kind, dlg=None: "win-lib://removable/D:\\TV\\"

    def test_show_in_the_library_scanned_as_kodi_spells_it(self):
        self.rpc([{"file": IASIP}], [{"file": "win-lib://removable/D:\\TV\\"}])
        self.assertEqual(self.d.kodi_scan_path("win-lib://removable/D:\\\\TV/Its Always Sunny in Philadelphia/", "TV",
                                               "video"), IASIP)

    def test_new_show_scans_the_tv_folder(self):
        self.rpc([], [{"file": "win-lib://removable/D:\\TV\\"}])
        self.assertEqual(self.d.kodi_scan_path("win-lib://removable/D:\\\\TV/Its Always Sunny in Philadelphia/", "TV",
                                               "video"), "win-lib://removable/D:\\TV\\")

    def test_tv_folder_under_a_wider_source(self):
        self.rpc([], [{"file": "win-lib://removable/D:\\"}])
        self.assertEqual(self.d.kodi_scan_path("win-lib://removable/D:/TV/New Show/", "TV", "video"),
                         "win-lib://removable/D:\\TV\\")

    def test_movie_keeps_its_capitals_in_the_sources_spelling(self):
        self.rpc([], [{"file": "win-lib://removable/D:\\Movies\\"}])
        self.assertEqual(self.d.kodi_scan_path("win-lib://removable/D:/Movies/Film (2020)/", "MOVIE", "video"),
                         "win-lib://removable/D:/Movies/Film (2020)/")  # 2.3.9: Kodi's own / spelling

    def test_no_source_means_whole_library(self):
        self.rpc([], [])
        self.assertIsNone(self.d.kodi_scan_path("E:/Elsewhere/Film/", "MOVIE", "video"))


if __name__ == "__main__":
    unittest.main()


class DriveRootMovies(Shows):
    """Nov 18 (ticket xgkc): the movies source was the whole drive (win-lib://removable/); no match, and the
    whole-library update never reached The Odyssey (2026)."""

    def test_movie_under_a_drive_root_source_scans_its_own_folder(self):
        self.rpc([], [{"file": "win-lib://removable/"}, {"file": "win-lib://removable/D:\\Music Videos\\"}])
        self.d._kodi_path_spelling = lambda key: None
        self.assertEqual(self.d.kodi_scan_path("win-lib://removable/D:\\\\Movies/The Odyssey (2026)/", "MOVIE", "video"),
                         "win-lib://removable/D:/Movies/The Odyssey (2026)/")  # 2.3.9: / spelling

    def test_kodis_own_spelling_wins(self):
        self.rpc([], [{"file": "win-lib://removable/"}])
        known = "win-lib://removable/D:\\\\Movies\\The Odyssey (2026)\\"
        self.d._kodi_path_spelling = lambda key: known if key == "d:/movies/the odyssey (2026)" else None
        self.assertEqual(self.d.kodi_scan_path("win-lib://removable/D:/Movies/The Odyssey (2026)/", "MOVIE", "video"),
                         known)

    def test_tv_under_a_drive_root_still_whole_library(self):
        self.rpc([], [{"file": "win-lib://removable/"}])
        self.d._kodi_path_spelling = lambda key: None
        self.assertIsNone(self.d.kodi_scan_path("win-lib://removable/D:/TV/New/", "TV", "video"))


class UnscannedMovies(Shows):
    def test_queues_only_movies_not_in_the_library_once(self):
        import missing
        missing._rpc = lambda m, p=None: {"movies": [
            {"file": "win-lib://removable/D:\\\\Movies\\The Nightwarden (2022)\\The Nightwarden (2022).mkv"}]}
        self.d.library_folder = lambda kind, dlg=None: "win-lib://removable/D:\\\\Movies\\"
        self.d.xbmcvfs.listdir = lambda p: (["The Nightwarden (2022)", "The Odyssey (2026)", ".hidden"], [])
        store = {}
        self.d.load_cache = lambda path: dict(store.get(path, {}))
        self.d.save_cache = lambda path, c, verify=True: store.__setitem__(path, dict(c)) or True
        self.d.SCAN_LATER.clear()
        self.d._queue_unscanned_movies()
        got = sorted(f for f, k in self.d.SCAN_LATER.get("video", ()))
        self.assertEqual([self.d._lib_key(f) for f in got], ["d:/movies/the odyssey (2026)"])
        self.d.SCAN_LATER.clear()
        self.d._queue_unscanned_movies()
        self.assertEqual(self.d.SCAN_LATER, {})
