"""Downloads as rows (every source, the five filters) and the one Search (ticks, merged results, sorts, links)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import dlview  # noqa: E402
import searchview  # noqa: E402

PHONE_ACTIVE = ("phone", {"name": "Show S01", "state": "active", "pct": 42, "speed": 2100000, "eta": 360, "peers": 5,
                          "seeds": 3, "size": 4.3e9})
RD_PHONE = ("phone", {"name": "Movie 2024", "state": "active", "kind": "Real-Debrid", "pct": 10, "speed": 0})
PEERS = ("phone", {"name": "Lonely", "state": "active", "pct": 0, "speed": 0, "peers": 0})
QUEUED = ("phone", {"name": "Next", "state": "waiting", "pct": 0})
GAVE_UP = ("phone", {"name": "Old EP", "state": "gaveup", "tries": 4})
DONE = ("phone", {"name": "Done Thing", "state": "complete", "size": 1.4e9})
BT = ("bt", {"name": "Saga", "state": "paused", "pct": 12, "where": "BiglyBT"})
BOX = ("box", {"name": "Big File", "state": "failed", "size": 100, "got": 40, "error": "the connection dropped"})
YT = ("yt", {"title": "Blender Basics", "state": "downloading", "pct": 41, "speed": "1.5MiB/s", "eta": "04:10",
             "quality": "1080p"})
ALL = [PHONE_ACTIVE, RD_PHONE, PEERS, QUEUED, GAVE_UP, DONE, BT, BOX, YT]


class Rows(unittest.TestCase):
    def test_five_filters(self):
        self.assertEqual([dlview.filter_of(e) for e in ALL],
                         ["active", "active", "waiting", "waiting", "failed", "done", "waiting", "failed", "active"])
        n = dlview.counts(ALL)
        self.assertEqual((n["all"], n["active"], n["waiting"], n["done"], n["failed"]), (9, 3, 3, 1, 2))

    def test_tags(self):
        self.assertEqual([dlview.tag_of(e) for e in (PHONE_ACTIVE, RD_PHONE, BT, BOX, YT)],
                         ["PHONE", "REAL-DEBRID", "BIGLYBT", "REAL-DEBRID", "YOUTUBE"])

    def test_downloading_row(self):
        r = dlview.row(PHONE_ACTIVE)
        self.assertEqual(r["frac"], 0.42)
        self.assertEqual(r["state"], "")
        self.assertEqual(r["right"], "2.1 MB/s  ·  6 min")
        self.assertIn("4.3 GB", r["info"])

    def test_youtube_speed_and_quality(self):
        r = dlview.row(YT)
        self.assertIn("1080p", r["info"])
        self.assertTrue(r["right"].startswith("1.6 MB/s"))
        self.assertEqual(dlview.speed_bytes(YT), 1.5 * 1024 * 1024)

    def test_waiting_failed_done(self):
        self.assertEqual(dlview.row(PEERS)["state"], "Waiting")
        self.assertEqual(dlview.row(QUEUED)["state"], "Queued")
        self.assertEqual(dlview.row(BT)["state"], "Paused")
        f = dlview.row(BOX)
        self.assertEqual((f["state"], f["right"]), ("Failed", "Select to retry"))
        self.assertIn("the connection dropped", f["info"])
        self.assertEqual(f["frac"], 0.4)
        self.assertEqual(dlview.row(DONE, moved=True)["right"], "In your library")
        self.assertEqual(dlview.row(DONE)["right"], "Not moved yet")
        self.assertEqual(dlview.row(DONE)["frac"], 1.0)

    def test_order_and_home(self):
        names = [dlview.name_of(e) for e in dlview.ordered(ALL)]
        self.assertEqual(names[:3], ["Show S01", "Movie 2024", "Blender Basics"])
        self.assertEqual(names[-1], "Done Thing")
        self.assertEqual(len(dlview.home_rows(ALL)), 4)
        self.assertNotIn("Done Thing", [r["name"] for r in dlview.home_rows(ALL, 20)])
        self.assertEqual([dlview.name_of(e) for e in dlview.ordered(ALL, "failed")], ["Old EP", "Big File"])

    def test_summary(self):
        n, speed = dlview.summary(ALL)
        self.assertEqual(n, 3)
        self.assertEqual(speed, "3.7 MB/s")
        self.assertEqual(dlview.summary([]), (0, ""))

    def test_metadata_names(self):
        self.assertEqual(dlview.name_of(("phone", {"name": "[METADATA]Some+Album"})), "Some Album")


class Search(unittest.TestCase):
    GROUPS = {"Everything": [], "TV": [], "Movies": [], "Music": [], "Anime": []}

    def test_ticks_to_category(self):
        g = lambda *c: searchview.torrent_group(c, self.GROUPS)  # noqa: E731
        self.assertEqual(g("tv"), "TV")
        self.assertEqual(g("music"), "Music")
        self.assertEqual(g("tv", "movies"), "Everything")
        self.assertEqual(g(), "Everything")
        self.assertEqual(g("tutorials"), "Everything")
        self.assertEqual(searchview.torrent_group(["tv"], {"TV": []}), "TV")

    def test_tutorials_start_on_both(self):
        self.assertEqual(searchview.source_for(["tutorials"]), "both")
        self.assertEqual(searchview.source_for(["tutorials"], "torrents"), "torrents")
        self.assertEqual(searchview.source_for([], None), "both")

    def results(self):
        tor = [searchview.from_torrent({"title": "B torrent", "seeders": 5, "size": 3e9, "added": 100, "source": "tpb",
                                        "hash": "h1"}, "TV"),
               searchview.from_torrent({"title": "a torrent", "seeders": 50, "size": 1e9, "added": 300,
                                        "source": "knaben", "hash": "h2"})]
        yt = [searchview.from_youtube({"title": "C video", "views": 1200000, "duration": 2538, "channel": "Guru",
                                       "url": "u1"}),
              searchview.from_youtube({"title": "d video", "views": 5, "url": "u2", "timestamp": 200})]
        return tor, yt

    def test_meta_lines(self):
        tor, yt = self.results()
        self.assertEqual(tor[0]["meta"], "TV  ·  3.0 GB  ·  5 seeders  ·  tpb")
        self.assertEqual(yt[0]["meta"], "Guru  ·  42:18  ·  1.2M views")
        self.assertEqual(searchview.from_youtube({"title": "x", "duration": 7084})["meta"], "1:58:04")

    def test_best_match_weaves_both(self):
        tor, yt = self.results()
        m = searchview.merged(tor, yt)
        self.assertEqual([r["title"] for r in m], ["C video", "a torrent", "d video", "B torrent"])

    def test_sorts(self):
        tor, yt = self.results()
        res = searchview.merged(tor, yt)
        t = lambda how: [r["title"] for r in searchview.sorted_results(res, how)]  # noqa: E731
        self.assertEqual(t("seeders")[:2], ["a torrent", "B torrent"])
        self.assertEqual(t("views")[:2], ["C video", "d video"])
        self.assertEqual(t("largest")[:2], ["B torrent", "a torrent"])
        self.assertEqual(t("newest")[:3], ["a torrent", "d video", "B torrent"])
        self.assertEqual(t("name"), ["a torrent", "B torrent", "C video", "d video"])
        self.assertEqual(t("best"), [r["title"] for r in res])

    def test_summary(self):
        tor, yt = self.results()
        self.assertEqual(searchview.summary(tor + yt), "4 results  ·  2 YouTube  ·  2 torrents")
        self.assertEqual(searchview.summary([]), "")

    def test_links(self):
        k = searchview.link_kind
        self.assertEqual(k("https://www.youtube.com/watch?v=abcdefghijk"), "youtube")
        self.assertEqual(k("youtu.be/abcdefghijk"), "youtube")
        self.assertEqual(k("https://youtube.com/playlist?list=PL123"), "playlist")
        self.assertEqual(k("dQw4w9WgXcQ"), "youtube")
        self.assertEqual(k("aBcdefghijk"), "youtube")
        for word in ("mandalorian", "Mandalorian", "MANDALORIAN", "abcdefghijk"):  # 2.3.4: 11 letters is a search
            self.assertEqual(k(word), "", word)
        self.assertEqual(k("magnet:?xt=urn:btih:abc"), "magnet")
        self.assertEqual(k("https://rapidgator.net/file/abc"), "web")
        self.assertEqual(k("forum.example.org/thread/12"), "web")
        self.assertEqual(k("blender geometry nodes"), "")
        self.assertEqual(k("deadmau5"), "")


if __name__ == "__main__":
    unittest.main()


class MissingNotDownloading(unittest.TestCase):
    """2.0.10: Missing episodes can leave out what's already downloading or queued."""

    def setUp(self):
        import tempfile
        import shutil
        sys.path.insert(0, os.path.dirname(__file__))
        from test_library_folders import load_default
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))

    def test_episode_season_and_range_downloads_count(self):
        d = self.d
        rows = [{"q": q, "meta": ""} for q in ("It's Always Sunny in Philadelphia S16E03", "Euphoria S02E01",
                                                "Euphoria S03E02", "Sam's Sandwiches S05E01", "Sam's Sandwiches S16E02")]
        names = ["It's Always Sunny in Philadelphia S01-S16 (2005-)", "Euphoria.S02.1080p.WEB",
                 "Sam's Sandwiches 16x02 720p"]
        self.assertEqual([r["q"] for r in d.missing_not_downloading(rows, names)],
                         ["Euphoria S03E02", "Sam's Sandwiches S05E01"])

    def test_another_episode_of_the_season_does_not_count(self):
        d = self.d
        rows = [{"q": "Euphoria S02E01", "meta": ""}]
        self.assertEqual(len(d.missing_not_downloading(rows, ["Euphoria S02E05 1080p"])), 1)
