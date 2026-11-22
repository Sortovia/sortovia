"""2.3.1: downloads go to the Sortovia Helper app (port 8082) when it answers; the Termux helper (8081)
keeps YouTube and its own downloads, and both lists show together."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402

d = load_default(os.path.join(tempfile.mkdtemp(), "data"))
import youtube  # noqa: E402


class Fake(youtube.Phone):
    def __init__(self, app=True, termux=True):
        youtube.Phone.__init__(self, "10.0.0.%d" % (id(self) % 250), "kodi", "pw")
        self.app, self.termux, self.sent = app, termux, []
        youtube._APP_SEEN.clear()

    def _call(self, base, path, body=None, timeout=20):
        who = "app" if base == self.app_base else "termux"
        if (who == "app" and not self.app) or (who == "termux" and not self.termux):
            raise RuntimeError("can't reach the phone (refused)")
        self.sent.append((who, path))
        if path == "/helper/ping":
            return {"app": "Sortovia Helper", "does": getattr(self, "does", ["downloads", "files"])}
        if path.startswith("/yt/") and who == "app" and getattr(self, "yt_starting", False):
            return {"error": "YouTube is still starting on the phone", "starting": True}
        if path == "/tor/jobs":
            return {"jobs": [{"id": "app-1" if who == "app" else "abc"}], "installed": who == "app"}
        if path == "/tor/add":
            return {"id": "app-2" if who == "app" else "g1"}
        if path == "/files/unpack" and who == "app":
            return {"error": "no-tool"} if body["src"].endswith(".rar") else {"ok": "Torrents/A"}
        if path.startswith("/files/") and who == "app" and getattr(self, "old_app", False):
            return {"error": "not found"}
        if path == "/tor/mode":
            return {"rd_only": who == "app" or False}
        return {"ok": 1}


class Routing(unittest.TestCase):
    def test_add_goes_to_the_app(self):
        p = Fake()
        self.assertEqual(p.call("/tor/add", {"uri": "https://x/y"})["id"], "app-2")

    def test_no_app_uses_termux(self):
        p = Fake(app=False)
        self.assertEqual(p.call("/tor/add", {"uri": "https://x/y"})["id"], "g1")

    def test_jobs_merged(self):
        r = Fake().call("/tor/jobs")
        self.assertEqual([j["id"] for j in r["jobs"]], ["app-1", "abc"])
        self.assertTrue(r["installed"])

    def test_jobs_with_termux_off(self):
        self.assertEqual([j["id"] for j in Fake(termux=False).call("/tor/jobs")["jobs"]], ["app-1"])

    def test_ids_route(self):
        p = Fake()
        p.call("/tor/pause", {"id": "app-9"})
        p.call("/tor/pause", {"id": "abc"})
        self.assertEqual([w for w, path in p.sent if path == "/tor/pause"], ["app", "termux"])

    def test_all_goes_to_both_and_adds_up(self):
        self.assertEqual(Fake().call("/tor/pause", {"all": True})["ok"], 2)

    def test_mode_is_termux_switch(self):
        self.assertEqual(Fake().call("/tor/mode", {})["rd_only"], False)

    def test_youtube_stays_on_termux(self):
        p = Fake()
        p.call("/yt/jobs")
        self.assertEqual(p.sent[-1], ("termux", "/yt/jobs"))

    def test_both_off_raises(self):
        with self.assertRaises(RuntimeError):
            Fake(app=False, termux=False).call("/tor/jobs")


class FilesRouting(unittest.TestCase):
    """2.3.2: moving / unpacking on the app; .rar and an older app fall back to Termux."""
    def test_move_on_app(self):
        p = Fake()
        p.call("/files/move", {"src": "a", "dst": "b"})
        self.assertEqual(p.sent[-1], ("app", "/files/move"))

    def test_zip_on_app(self):
        p = Fake()
        self.assertEqual(p.call("/files/unpack", {"src": "Torrents/A.zip"}), {"ok": "Torrents/A"})
        self.assertEqual(p.sent[-1][0], "app")

    def test_rar_goes_to_termux(self):
        p = Fake()
        p.call("/files/unpack", {"src": "Torrents/A.rar"})
        self.assertEqual(p.sent[-1], ("termux", "/files/unpack"))

    def test_rar_with_termux_off_keeps_no_tool(self):
        self.assertEqual(Fake(termux=False).call("/files/unpack", {"src": "x.rar"}).get("error"), "no-tool")

    def test_older_app_falls_back(self):
        p = Fake()
        p.old_app = True
        p.call("/files/delete", {"path": "Torrents/x"})
        self.assertEqual(p.sent[-1], ("termux", "/files/delete"))

    def test_put_to_app(self):
        p = Fake()
        got = []
        p._put = lambda base, path, to, data, timeout=300: got.append(base) or {"copied": 1}
        p.put("/phone/music/file", "A/b.mp3", b"x")
        self.assertEqual(got, [p.app_base])

    def test_put_older_app_falls_back(self):
        p = Fake()
        got = []
        p._put = lambda base, path, to, data, timeout=300: got.append(base) or ({"old": True} if base == p.app_base else {"copied": 1})
        self.assertEqual(p.put("/phone/music/file", "A/b.mp3", b"x"), {"copied": 1})
        self.assertEqual(got, [p.app_base, p.base])


class YouTubeRouting(unittest.TestCase):
    """Ticket ux2f: YouTube on the Sortovia Helper app (its own yt-dlp) when it says it does it."""
    def app(self, **kw):
        p = Fake(**kw)
        p.does = ["downloads", "files", "youtube"]
        return p

    def test_app_with_youtube(self):
        p = self.app()
        p.call("/yt/jobs")
        p.call("/yt/search?q=cats&n=15")
        p.call("/yt/add", {"url": "https://youtu.be/x"})
        self.assertEqual([w for w, path in p.sent if path.startswith("/yt/")], ["app", "app", "app"])

    def test_older_app_keeps_termux(self):
        p = Fake()
        p.call("/yt/jobs")
        self.assertEqual(p.sent[-1], ("termux", "/yt/jobs"))

    def test_app_off_uses_termux(self):
        p = self.app(app=False)
        p.call("/yt/jobs")
        self.assertEqual(p.sent[-1], ("termux", "/yt/jobs"))

    def test_starting_falls_back_to_termux(self):
        p = self.app()
        p.yt_starting = True
        self.assertEqual(p.call("/yt/jobs"), {"ok": 1})
        self.assertEqual([w for w, path in p.sent if path == "/yt/jobs"], ["app", "termux"])

    def test_starting_with_termux_off_says_so(self):
        p = self.app(termux=False)
        p.yt_starting = True
        self.assertTrue(p.call("/yt/jobs").get("starting"))


class RdAddWaiting(unittest.TestCase):
    """2.3.2 (ticket atvp): a hanging Real-Debrid can't hold the screen."""
    def test_gives_up(self):
        import threading

        class Slow(object):
            def add_source(self, r):
                threading.Event().wait(5)
        t0 = __import__("time").time()
        self.assertEqual(d.rd_add_waiting(Slow(), {}, wait=0.5), (None, False, "Real-Debrid didn't answer"))
        self.assertLess(__import__("time").time() - t0, 2)

    def test_error_raised(self):
        class Bad(object):
            def add_source(self, r):
                raise ValueError("no")
        with self.assertRaises(ValueError):
            d.rd_add_waiting(Bad(), {}, wait=2)


class AtOnceSplit(unittest.TestCase):
    def test_split(self):
        default = d
        self.assertEqual(default.at_once_split(6), (2, 4))
        self.assertEqual(default.at_once_split(3), (1, 2))
        self.assertEqual(default.at_once_split(1), (1, 1))
        self.assertEqual(default.at_once_split(16), (2, 14))


if __name__ == "__main__":
    unittest.main()
