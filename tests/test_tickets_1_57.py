"""1.57: folders from YouTube searches, the downloads list's order, and a TV folder scanned twice."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402

d = load_default(os.path.join(tempfile.mkdtemp(), "data"))
import sortlib  # noqa: E402
import youtube  # noqa: E402


class SearchFolders(unittest.TestCase):
    def test_names(self):
        for q, want in [("how to build a house", ["House building"]), ("how to cut tile", ["Tile cutting"]),
                        ("sourdough bread for beginners", ["Sourdough bread"]), ("revit walls", ["Revit"]),
                        ("beatmatching tips", ["Music and DJing", "DJing"]), ("how to", [])]:
            self.assertEqual(sortlib.search_folder(q), want, q)

    def test_an_existing_folder_that_means_the_same_is_used(self):
        self.assertEqual(sortlib.similar_folder("House building", ["Revit", "Building a house"]), "Building a house")
        self.assertIsNone(sortlib.similar_folder("Tile cutting", ["Revit", "Other"]))


class TwiceScanned(unittest.TestCase):
    def test_the_doubled_spelling_is_stopped(self):
        rows = [(36, "win-lib://removable/D:\\\\TV\\", "tvshows"), (133, "win-lib://removable/D:/TV\\", "tvshows"),
                (122, "win-lib://removable/", "movies"), (30, "win-lib://removable/D:\\\\TV\\North Quay\\", "")]
        self.assertEqual(d.duplicate_tv_sources(rows), [(36, "win-lib://removable/D:\\\\TV\\")])

    def test_a_show_folder_set_to_tv_shows_is_stopped(self):  # 2.1.2: it made a fake show of each Season folder
        rows = [(133, "win-lib://removable/D:/TV\\", "tvshows"),
                (40, "win-lib://removable/D:/TV/Rick and Morty/", "tvshows"),
                (41, "win-lib://removable/D:/TV/Rick and Morty/Season 04/", ""),
                (30, "win-lib://removable/D:\\TV\\North Quay\\", ""), (122, "win-lib://removable/D:/Movies/", "movies")]
        self.assertEqual(d.nested_tv_sources(rows, "d:/tv"), [(40, "win-lib://removable/D:/TV/Rick and Morty/")])
        self.assertEqual(d.nested_tv_sources(rows, ""), [])

    def test_the_only_tv_source_is_never_stopped(self):
        self.assertEqual(d.duplicate_tv_sources([(36, "win-lib://removable/D:\\\\TV\\", "tvshows")]), [])

    def test_whole_tv_folder_with_doubled_backslash_is_a_wrong_show(self):
        shows = [{"tvshowid": 1, "label": "TV Animal Farm", "file": "win-lib://removable/D:\\\\TV\\"},
                 {"tvshowid": 2, "label": "Ted Lasso", "file": "win-lib://removable/D:\\TV\\Ted Lasso\\"}]
        self.assertEqual([s["label"] for s, _ in d.wrong_shows(shows, "d:/tv")], ["TV Animal Farm"])
        shows = [{"tvshowid": 3, "label": "America's Funniest Home Videos", "episode": 0,
                  "file": "win-lib://removable/D:\\TV\\Home Videos\\"},
                 {"tvshowid": 2, "label": "Ted Lasso", "episode": 34, "file": "win-lib://removable/D:\\TV\\Ted Lasso\\"}]
        self.assertEqual([(s["label"], why) for s, why in d.wrong_shows(shows, "d:/tv")],
                         [("America's Funniest Home Videos", "it has no episodes")])


if __name__ == "__main__":
    unittest.main()


class PhoneMusic(unittest.TestCase):
    def test_copies_for_music_moved_off_the_phone(self):
        src, dest = "dav://kodi:pw@PHONE:8080/", "E:\\\\"
        plan = [{"kind": "MUSIC", "arc": None, "src": src + "music/Big%20Gigantic/01.mp3",
                 "target": d.join(dest, "Music", "Big Gigantic", "Brighter Future 2", "01.mp3")},
                {"kind": "TV", "arc": None, "src": src + "x.mkv", "target": d.join(dest, "TV", "x.mkv")}]
        self.assertEqual(d.phone_music_copies(src, dest, plan),
                         [{"from": "music/Big Gigantic/01.mp3", "to": "Big Gigantic/Brighter Future 2/01.mp3"}])

    def test_music_packed_in_an_archive_is_read_by_the_xbox(self):
        src, dest = "dav://kodi:pw@PHONE:8080/", "E:\\\\"
        rar = src + "Real-Debrid/Pretty%20Lights/album.rar"
        plan = [{"kind": "MUSIC", "arc": rar, "src": "archive://x/01.mp3",
                 "target": d.join(dest, "Music", "Pretty Lights", "A Color Map", "01.mp3")}]
        self.assertEqual(d.phone_music_copies(src, dest, plan),
                         [{"read": "archive://x/01.mp3", "to": "Pretty Lights/A Color Map/01.mp3"}])

    def test_not_from_the_phone(self):
        self.assertEqual(d.phone_music_copies("E:\\\\Downloads\\\\", "E:\\\\", [{"kind": "MUSIC"}]), [])


class HelperMusicCopy(unittest.TestCase):
    def test_copies_inside_music_only(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
        import yt_helper as h
        tmp = tempfile.mkdtemp()
        share, music = os.path.join(tmp, "dl"), os.path.join(tmp, "Music")
        os.makedirs(os.path.join(share, "music"))
        open(os.path.join(share, "music", "a.mp3"), "wb").write(b"x" * 10)
        h.SHARE, h.MUSIC_DIR = share, music
        r = h.copy_to_music([{"from": "music/a.mp3", "to": "Artist/Album/a.mp3"}, {"from": "music/a.mp3", "to": "../evil.mp3"}])
        self.assertEqual((r["copied"], len(r["failed"])), (1, 1))
        self.assertTrue(os.path.exists(os.path.join(music, "Artist", "Album", "a.mp3")))
        self.assertEqual(h.copy_to_music([{"from": "music/a.mp3", "to": "Artist/Album/a.mp3"}])["already"], 1)


class TorrentReaders(unittest.TestCase):
    def test_apibay_and_rss(self):
        import torrents
        rows = b'[{"name":"Artist - Album","info_hash":"' + b"A" * 40 + b'","seeders":"5","size":"1000"}]'
        hits = torrents.search_apibay("x", "Music", get=lambda *a, **k: rows)
        self.assertTrue(hits[0]["magnet"].startswith("magnet:?xt=urn:btih:" + "a" * 40))
        rss = (b'<rss xmlns:torznab="http://torznab.com/schemas/2015/feed"><channel><item><title>T</title>'
               b'<torznab:attr name="seeders" value="7"/><torznab:attr name="infohash" value="' + b"b" * 40 + b'"/>'
               b'<size>2048</size></item></channel></rss>')
        h = torrents._rss(rss, "Mine")[0]
        self.assertEqual((h["seeders"], h["size"], h["hash"]), (7, 2048, "b" * 40))

    def test_categories_and_turning_off(self):
        import torrents
        prefs = {"off": ["tpb"], "custom": [{"id": "c9", "name": "Mine", "kind": "rss", "url": "u{q}"}],
                 "groups": {"My releases": ["c9", "knaben"]}}
        self.assertEqual([i["id"] for i in torrents.in_group(prefs, "My releases")], ["knaben", "c9"])
        self.assertNotIn("tpb", [i["id"] for i in torrents.in_group(prefs, "Music")])
        self.assertIn("c9", [i["id"] for i in torrents.in_group(prefs, "Everything")])


class PhoneTagChoices(unittest.TestCase):
    def test_keep_or_replace_each_part(self):
        now = {"TKEY": "8A", "TBPM": "", "TCON": "House", "EnergyLevel": "5"}
        phone = {"TKEY": "9A", "TBPM": "128", "TCON": "Techno", "EnergyLevel": "5"}
        texts, users, lines = d.tag_changes(now, phone, {"TKEY": False, "TBPM": False, "TCON": True, "EnergyLevel": True})
        self.assertEqual(texts, {"TBPM": "128", "TCON": "Techno"})
        self.assertEqual(users, {})  # energy is already the same
        self.assertEqual(lines, ["Tempo (BPM): (none) -> 128", "Genre: House -> Techno"])

    def test_parts_not_chosen_are_left_alone(self):
        self.assertEqual(d.tag_changes({}, {"TKEY": "9A", "TBPM": "128"}, {"TBPM": True})[0], {"TBPM": "128"})


class PlainFeeds(unittest.TestCase):
    FEED = (b'<rss><channel><item><title>Big.Gigantic-Brighter.Future.2-2022</title><link>https://t/1.torrent</link></item>'
            b'<item><title>Other Band - Album</title><link>https://t/2.torrent</link></item></channel></rss>')

    def test_a_whole_feed_is_searched_by_its_titles(self):
        import torrents
        hits = torrents.search_rss({"url": "https://t/rss", "name": "Mine"}, "big gigantic", "x", get=lambda *a, **k: self.FEED)
        self.assertEqual([(h["title"], h["torrent_url"]) for h in hits], [("Big.Gigantic-Brighter.Future.2-2022", "https://t/1.torrent")])

    def test_your_real_debrid_feeds_are_a_category(self):
        import torrents
        prefs = {"feeds": [{"name": "Tracker", "url": "https://t/rss"}]}
        self.assertEqual([i["name"] for i in torrents.in_group(prefs, "My feeds")], ["Tracker (your feed)"])
        self.assertIn("Tracker (your feed)", [i["name"] for i in torrents.in_group(prefs, "Everything")])


class FileHostLinks(unittest.TestCase):
    PATTERNS = ["/(http|https):\\/\\/(\\w+\\.)?rapidgator\\.net\\/file\\/[0-9a-z]{32}/",
                "/(http|https):\\/\\/(\\w+\\.)?nitroflare\\.com\\/view\\/[A-Z0-9]+/i", "/broken(/"]

    def test_links_real_debrid_can_unlock_are_found_once(self):
        import realdebrid
        hosts = realdebrid.compile_hosts(self.PATTERNS)
        self.assertEqual(len(hosts), 2)  # the broken pattern is skipped
        page = ('<a href="https://rapidgator.net/file/' + "a" * 32 + '/Album.rar.html">x</a> text '
                'https://nitroflare.com/view/ABC123/Album.rar, https://example.com/other '
                '<a href="https://rapidgator.net/file/' + "a" * 32 + '/Album.rar.html">again</a>')
        self.assertEqual(realdebrid.find_links(page, hosts),
                         ["https://rapidgator.net/file/" + "a" * 32 + "/Album.rar.html", "https://nitroflare.com/view/ABC123/Album.rar"])
        self.assertEqual(realdebrid.link_label("https://rapidgator.net/file/x/Album.rar.html"), "rapidgator.net - Album.rar")

    def test_a_download_sites_post_in_a_feed(self):
        import torrents
        feed = (b'<rss><channel><item><title>Big Gigantic - Brighter Future 2</title><link>https://blog/post/1</link>'
                b'<description>https://rapidgator.net/file/abc/x.rar</description></item></channel></rss>')
        h = torrents._rss(feed, "Blog")[0]
        self.assertEqual((h["page"], "rapidgator" in h["text"]), ("https://blog/post/1", True))
        self.assertEqual(torrents.result_lines(h)[1], "file-host links   Blog")


class TorrentClients(unittest.TestCase):
    def test_transmission_asks_for_its_session_id_first(self):
        import torclients
        calls = []

        class Resp:
            def __init__(self, code, body, headers):
                self.code, self.body, self.headers = code, body, headers

            def getcode(self):
                return self.code

            def read(self):
                return self.body

            def close(self):
                pass

        class Opener:
            def open(self, req, timeout=20):
                sid = req.get_header("X-transmission-session-id")
                calls.append(sid)
                if not sid:
                    return Resp(409, b"", {"X-Transmission-Session-Id": "abc"})
                return Resp(200, b'{"result": "success"}', {})
        self.assertTrue(torclients.add_transmission({"url": "http://phone:9091/transmission/rpc"}, "magnet:?xt=1", Opener()))
        self.assertEqual(calls, [None, "abc"])

    def test_phone_jobs_read_plainly(self):
        import torclients
        self.assertEqual(torclients.job_lines({"name": "Album", "state": "active", "size": 100, "pct": 42, "speed": 1200000,
                                               "eta": 180, "peers": 12}),
                         ("Album", "Downloading - 42% - 1.2 MB/s - 3 min left - 12 peers"))

    def test_phone_is_offered_when_set_up(self):
        store = {"phone.json": {"dav": {"pass": "x"}}, "torclients.json": {"clients": [
            {"id": "t1", "name": "BiglyBT", "kind": "transmission", "url": "u"}]}}
        old = (d.load_cache, d.phone_rd_only)
        d.load_cache = lambda path: dict(store.get(os.path.basename(path), {}))
        d.phone_rd_only = lambda: False  # 2.3.0: with "Real-Debrid only" on, torrents never go to the phone itself
        try:
            self.assertEqual([c["id"] for _, c in d.tor_targets()], ["phone", "t1"])
            d.phone_rd_only = lambda: True
            self.assertEqual([c["id"] for _, c in d.tor_targets()], ["t1"])
        finally:
            d.load_cache, d.phone_rd_only = old


class PhoneDownloadFolders(unittest.TestCase):
    def test_torrents_move_whole_and_real_debrid_files_one_by_one(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
        import yt_helper as h
        tmp = tempfile.mkdtemp()
        h.TOR_WORK, h.SHARE = os.path.join(tmp, "work"), os.path.join(tmp, "share")
        os.makedirs(os.path.join(h.TOR_WORK, "Torrents", "Album"))
        open(os.path.join(h.TOR_WORK, "Torrents", "Album", "01.mp3"), "w").close()
        os.makedirs(os.path.join(h.TOR_WORK, "Real-Debrid", "Group"))
        open(os.path.join(h.TOR_WORK, "Real-Debrid", "Group", "a.rar"), "w").close()
        h.tor_publish({"files": [{"path": os.path.join(h.TOR_WORK, "Torrents", "Album", "01.mp3")}]})
        h.tor_publish({"files": [{"path": os.path.join(h.TOR_WORK, "Real-Debrid", "Group", "a.rar")}]})
        self.assertTrue(os.path.exists(os.path.join(h.SHARE, "Torrents", "Album", "01.mp3")))
        self.assertTrue(os.path.exists(os.path.join(h.SHARE, "Real-Debrid", "Group", "a.rar")))


class RealDebridFirst(unittest.TestCase):
    def test_what_real_debrid_cant_get_goes_to_the_phone_by_default(self):
        sent = []
        store = {"phone.json": {"dav": {"pass": "x"}}}
        old = (d.load_cache, d.tor_send, d.phone_rd_only)
        d.load_cache = lambda path: dict(store.get(os.path.basename(path), {}))
        d.tor_send = lambda dlg, client, rel: sent.append((client["id"], [r["title"] for r in rel])) or len(rel)
        d.phone_rd_only = lambda: False  # 2.3.0: the switch off, as before it
        try:
            self.assertTrue(d.rd_fallback(None, [{"title": "A", "magnet": "magnet:?x"}]))
            self.assertTrue(d.rd_fallback(None, [{"title": "B", "magnet": "magnet:?y"}], to="phone"))
        finally:
            d.load_cache, d.tor_send, d.phone_rd_only = old
        self.assertEqual(sent, [("phone", ["A"]), ("phone", ["B"])])


    def test_kept_on_the_list_when_the_torrent_app_doesnt_answer(self):
        """2.3.6: BiglyBT closed on the phone: The Mandalorian was dropped, now it waits under Couldn't get."""
        store = {"torclients.json": {"clients": [{"id": "b", "name": "BiglyBT", "kind": "transmission",
                                                  "url": "http://10.0.0.2:9091"}], "fallback": "auto", "to": "b"}}
        old = (d.load_cache, d.save_cache, d.tor_send, d.toast, d.log)
        d.load_cache = lambda path: dict(store.get(os.path.basename(path), {}))
        d.save_cache = lambda path, v, verify=True: store.__setitem__(os.path.basename(path), dict(v)) or True
        d.tor_send = lambda dlg, client, rel: 0
        d.toast = d.log = lambda *a, **k: None
        try:
            rel = [{"title": "The Mandalorian", "magnet": "magnet:?m"}]
            self.assertTrue(d.rd_fallback(None, rel, to="b"))
            self.assertTrue(d.rd_fallback(None, rel, to="b"))  # not listed twice
        finally:
            d.load_cache, d.save_cache, d.tor_send, d.toast, d.log = old
        self.assertEqual([r["title"] for r in store["rd_failed.json"]["items"]], ["The Mandalorian"])


class PhoneJobLines(unittest.TestCase):
    def test_finished_says_its_own_folder(self):
        import torclients
        self.assertEqual(torclients.job_lines({"name": "Album", "kind": "Real-Debrid", "state": "complete"})[1],
                         "Done - in Download/Real-Debrid")

    def test_a_magnet_finding_its_details_reads_plainly(self):
        import torclients
        self.assertEqual(torclients.job_lines({"name": "[METADATA]Zomboy+-+Game+Time+EP", "state": "active", "peers": 1}),
                         ("Zomboy - Game Time EP", "Finding peers for its details - 1 peers"))

    def test_saves_a_file_sent_by_the_xbox(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
        import io
        import yt_helper as h
        h.MUSIC_DIR = os.path.join(tempfile.mkdtemp(), "Music")
        self.assertEqual(h.save_to_music("A/B/01.mp3", 5, io.BytesIO(b"12345")), {"copied": 1})
        self.assertEqual(open(os.path.join(h.MUSIC_DIR, "A", "B", "01.mp3"), "rb").read(), b"12345")
        self.assertEqual(h.save_to_music("A/B/01.mp3", 5, io.BytesIO(b"12345")), {"already": 1})
        self.assertIn("error", h.save_to_music("../x.mp3", 5, io.BytesIO(b"12345")))
        self.assertIn("error", h.save_to_music("A/B/02.mp3", 9, io.BytesIO(b"123")))
        self.assertFalse(os.path.exists(os.path.join(h.MUSIC_DIR, "A", "B", "02.mp3.part")))
