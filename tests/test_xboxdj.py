"""DJ tools on the Xbox, against a fake Kodi."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import djkeys  # noqa: E402
import xboxdj  # noqa: E402

TAGS = {
    "/m/a.mp3": {"key": "8A", "bpm": "124", "energy": "5"},
    "/m/b.mp3": {"key": "9A", "bpm": "125", "energy": "6"},
    "/m/c.mp3": {"key": "8B", "bpm": "123", "energy": "7"},
    "/m/d.mp3": {"key": "3B", "bpm": "124"},
    "/m/e.mp3": {"comment": "7A - Energy 4", "bpm": "124"},
    "/m/f.mp3": {},
}


class FakeKodi(object):
    def __init__(self, playing_at=None):
        self.calls, self.queue, self.settings = [], [], {xboxdj.CROSSFADE: 0}
        self.playing_at = playing_at

    def __call__(self, method, params):
        self.calls.append((method, params))
        if method == "AudioLibrary.GetSongs":
            start = params["limits"]["start"]
            songs = [{"file": p, "artist": ["DJ %s" % p[3]], "title": "Song " + p[3], "genre": ["House"]}
                     for p in sorted(TAGS)]
            return {"songs": songs[start:start + 2], "limits": {"total": len(songs)}}
        if method == "Playlist.Clear":
            self.queue = []
        elif method == "Playlist.Add":
            self.queue += [i["file"] for i in params["item"]]
        elif method == "Playlist.Insert":
            self.queue.insert(params["position"], params["item"]["file"])
        elif method == "Player.GetActivePlayers":
            return [{"playerid": 0, "type": "audio"}] if self.playing_at is not None else []
        elif method == "Player.GetProperties":
            return {"position": self.playing_at}
        elif method == "Player.GetItem":
            return {"item": {"file": self.queue[self.playing_at]}}
        elif method == "Settings.GetSettingValue":
            return {"value": self.settings[params["setting"]]}
        elif method == "Settings.SetSettingValue":
            self.settings[params["setting"]] = params["value"]
        elif method == "Files.GetDirectory":
            if params["directory"] == xboxdj.PLAYLISTS:
                return {"files": [{"label": "b.m3u8", "file": xboxdj.PLAYLISTS + "b.m3u8"},
                                  {"label": "notes.txt", "file": xboxdj.PLAYLISTS + "notes.txt"},
                                  {"label": "A party.xsp", "file": xboxdj.PLAYLISTS + "A party.xsp"}]}
            return {"files": [{"file": "/m/c.mp3", "title": "Song c", "artist": ["DJ c"]},
                              {"file": "/m/a.mp3", "title": "Song a", "artist": ["DJ a"]}]}
        return {}


def details(songs, cache=None):
    reads = []

    def read(path):
        reads.append(path)
        return TAGS[path]
    return xboxdj.dj_details(songs, {} if cache is None else cache, read), reads


class XboxDJ(unittest.TestCase):
    def test_library_is_read_page_by_page(self):
        xboxdj.PAGE, page = 2, xboxdj.PAGE
        try:
            songs = xboxdj.library_songs(FakeKodi())
        finally:
            xboxdj.PAGE = page
        self.assertEqual([s["path"] for s in songs], sorted(TAGS))
        self.assertEqual(songs[0]["artist"], "DJ a")

    def test_tags_are_read_once_and_cached(self):
        songs = xboxdj.library_songs(FakeKodi())
        cache = {}
        details(songs, cache)
        self.assertEqual(songs[0]["camelot"], "8A")
        self.assertEqual(songs[4]["camelot"], "7A")  # Mixed In Key's key in the comment
        again, reads = details(xboxdj.library_songs(FakeKodi()), cache)
        self.assertEqual(reads, [])
        self.assertEqual(again[1]["bpm"], 125.0)

    def test_what_mixes_after_a_song(self):
        songs, _ = details(xboxdj.library_songs(FakeKodi()))
        current, picks = xboxdj.what_mixes_after("/m/a.mp3", songs)
        self.assertEqual(current["title"], "Song a")
        self.assertEqual([(s["path"], r) for s, r in picks],
                         [("/m/b.mp3", "One step up"), ("/m/e.mp3", "One step down"), ("/m/c.mp3", "Relative major")])
        self.assertEqual(xboxdj.what_mixes_after("/m/f.mp3", songs)[1], [])
        self.assertEqual(xboxdj.what_mixes_after("/m/zz.mp3", songs), (None, []))

    def test_play_next_goes_after_the_song_playing(self):
        kodi = FakeKodi(playing_at=0)
        xboxdj.play(kodi, [{"path": "/m/a.mp3"}, {"path": "/m/c.mp3"}])
        self.assertTrue(xboxdj.play_next(kodi, {"path": "/m/b.mp3"}))
        self.assertEqual(kodi.queue, ["/m/a.mp3", "/m/b.mp3", "/m/c.mp3"])
        idle = FakeKodi()
        self.assertFalse(xboxdj.play_next(idle, {"path": "/m/b.mp3"}))
        self.assertEqual(idle.queue, ["/m/b.mp3"])
        self.assertIn(("Player.Open", {"item": {"playlistid": 0, "position": 0}}), idle.calls)

    def test_build_up_order_plays_softest_first(self):
        kodi = FakeKodi()
        songs, _ = details(xboxdj.library_songs(kodi))
        ordered = djkeys.reorder([s for s in songs if s["path"] in ("/m/a.mp3", "/m/b.mp3", "/m/e.mp3")], "harder")
        self.assertEqual([s["path"] for s in ordered], ["/m/e.mp3", "/m/a.mp3", "/m/b.mp3"])

    def test_crossfade(self):
        kodi = FakeKodi()
        self.assertEqual(xboxdj.crossfade(kodi), 0)
        self.assertTrue(xboxdj.set_crossfade(kodi, 6))
        self.assertEqual(xboxdj.crossfade_label(xboxdj.crossfade(kodi)), "6 seconds")
        self.assertIs(kodi.settings[xboxdj.CROSSFADE_ALBUM], True)  # or one album's songs play gapless
        self.assertEqual(xboxdj.crossfade_label(0), "off")

    def test_saved_playlists_and_their_songs(self):
        kodi = FakeKodi()
        self.assertEqual([n for n, _ in xboxdj.saved_playlists(kodi)], ["A party", "b"])
        self.assertEqual([s["path"] for s in xboxdj.playlist_songs(kodi, xboxdj.PLAYLISTS + "b.m3u8")],
                         ["/m/c.mp3", "/m/a.mp3"])

    def test_a_csv_export_becomes_your_own_files(self):
        songs = xboxdj.library_songs(FakeKodi())
        csv = "Track Name,Artist Name(s)\nSong b,DJ b\nSong a,\"DJ a, Someone\"\nSong b,DJ b\nNot Here,Nobody\n"
        tracks, missing = xboxdj.convert(csv, songs)
        self.assertEqual([t["path"] for t in tracks], ["/m/b.mp3", "/m/a.mp3"])
        self.assertEqual(xboxdj.missing_text(missing), "Nobody - Not Here")

    def test_adding_to_a_playlist(self):
        songs = [{"path": "/m/a.mp3", "artist": "DJ a", "title": "Song a"}, {"path": "/m/b.mp3", "artist": "DJ b", "title": "Song b"}]
        new = xboxdj.added("", "Warm up", songs[:1])
        self.assertTrue(new.startswith("#EXTM3U\n#PLAYLIST:Warm up\n"))
        both = xboxdj.added(new, "Warm up", songs)  # a is there already
        self.assertEqual([l for l in both.splitlines() if not l.startswith("#")], ["/m/a.mp3", "/m/b.mp3"])
        self.assertIn("#EXTINF:-1,DJ b - Song b", both)

    def test_songs_of_a_held_down_song_or_album(self):
        calls = []

        def rpc(method, params):
            calls.append((method, params))
            if method == "AudioLibrary.GetSongDetails":
                return {"songdetails": {"file": "/m/a.mp3", "artist": ["DJ a"], "title": "Song a"}}
            return {"songs": [{"file": "/m/b.mp3", "artist": ["DJ b"], "title": "Song b"}]}
        self.assertEqual(xboxdj.song_details(rpc, "song", "7")[0]["path"], "/m/a.mp3")
        self.assertEqual(xboxdj.song_details(rpc, "album", "3")[0]["path"], "/m/b.mp3")
        self.assertEqual(calls[1][1]["filter"], {"albumid": 3})

    def test_tags_from_the_phone_fill_in_or_replace(self):
        import id3write
        audio = b"\xff\xfb\x90\x00" * 20
        song = id3write.build([("TIT2", id3write.text_frame(["Song"])), ("TKEY", id3write.text_frame(["8A"]))]) + audio
        texts, users = {"TKEY": "Am", "TBPM": "124", "TCON": ""}, {"EnergyLevel": "7"}
        filled, old = id3write.set_frames(song, texts, users, only_missing=True)
        frames = id3write.parse(filled[:id3write.tag_size(filled[:10])])[1]
        self.assertEqual(id3write.text_values(frames, "TKEY"), ["8A"])  # Mixed In Key's stays
        self.assertEqual(id3write.text_values(frames, "TBPM"), ["124"])
        self.assertEqual(id3write.user_values(frames, "EnergyLevel"), ["7"])
        self.assertEqual(id3write.text_values(frames, "TCON"), [])  # nothing sent, nothing written
        self.assertTrue(filled.endswith(audio))
        replaced = id3write.set_frames(filled, texts, users)[0]
        frames = id3write.parse(replaced[:id3write.tag_size(replaced[:10])])[1]
        self.assertEqual(id3write.text_values(frames, "TKEY"), ["Am"])
        self.assertEqual(len([n for n, _ in frames if n == "TXXX"]), 1)

    def test_playlist_names_are_safe_file_names(self):
        self.assertEqual(xboxdj.file_name('Party: "best" / 2026?'), "Party best 2026")
        self.assertEqual(xboxdj.file_name("..."), "Playlist")


if __name__ == "__main__":
    unittest.main()
