"""2.3.0: Real-Debrid only - the phone's own downloader takes Real-Debrid and direct downloads, never a plain
torrent, and looks for no peers; the add-on sends torrents to BiglyBT instead. Also: the version comes from
addon.xml (Kodi's own answer lags after an update)."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
from test_helper_tor_endpoints import Base  # noqa: E402
import yt_helper  # noqa: E402


class Helper(Base):
    def setUp(self):
        Base.setUp(self)
        y = yt_helper
        saved = (y.TOR_RD_ONLY_FILE, y.aria_restart)
        self.addCleanup(lambda: (setattr(y, "TOR_RD_ONLY_FILE", saved[0]), setattr(y, "aria_restart", saved[1])))
        y.TOR_RD_ONLY_FILE = os.path.join(self.tmp, "rd-only")
        self.restarts = []
        y.aria_restart = lambda: self.restarts.append(1) or True

    def test_on_by_default(self):
        self.assertTrue(yt_helper.rd_only())
        self.assertIn("--enable-dht=false", yt_helper._p2p_flags())
        self.assertIn("--enable-peer-exchange=false", yt_helper._p2p_flags())

    def test_plain_torrent_refused(self):
        code, out = self.post("/tor/add", {"uri": "magnet:?xt=urn:btih:abc"})
        self.assertEqual(code, 409)
        self.assertTrue(out["rd_only"])
        code, out = self.post("/tor/add", {"uri": "https://site/x.torrent"})
        self.assertEqual(code, 409)
        self.assertFalse([c for c in self.calls if c[0] == "aria2.addUri"])

    def test_real_debrid_taken_without_following_a_torrent(self):
        self.answers["aria2.tellActive"] = []
        self.answers["aria2.tellWaiting"] = []
        code, out = self.post("/tor/add", {"uri": "https://rd.example/d/abc/file.mkv", "kind": "Real-Debrid",
                                           "name": "file.mkv"})
        self.assertEqual(code, 200)
        add = [c for c in self.calls if c[0] == "aria2.addUri"][0]
        self.assertEqual(add[2]["follow-torrent"], "false")

    def test_mode_off_takes_torrents_again(self):
        code, out = self.post("/tor/mode", {"rd_only": False})
        self.assertEqual(out, {"rd_only": False})
        self.assertEqual(self.restarts, [1])  # aria2 started again with peers on
        self.assertIn("--enable-dht=true", yt_helper._p2p_flags())
        code, out = self.post("/tor/add", {"uri": "magnet:?xt=urn:btih:abc"})
        self.assertEqual(code, 200)

    def test_mode_on_pauses_torrents(self):
        yt_helper.set_rd_only = yt_helper.set_rd_only  # the real one
        self.post("/tor/mode", {"rd_only": False})
        self.answers["aria2.getVersion"] = {"version": "1"}
        self.answers["aria2.tellActive"] = [{"gid": "t1", "bittorrent": {"info": {}}, "status": "active"},
                                            {"gid": "h1", "status": "active"}]
        self.answers["aria2.tellWaiting"] = []
        self.post("/tor/mode", {"rd_only": True})
        self.assertIn(("aria2.forcePause", "t1"), self.calls)
        self.assertNotIn(("aria2.forcePause", "h1"), self.calls)

    def test_mode_asks(self):
        self.assertEqual(self.post("/tor/mode", {})[1], {"rd_only": True})
        self.assertEqual(self.restarts, [])


class AddOn(unittest.TestCase):
    def setUp(self):
        from test_library_folders import load_default
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.on = True
        real = self.d.setting_on
        self.d.setting_on = lambda n, default=True: self.on if n == "phone_rd_only" else real(n, default)
        self.sent = []
        import torclients
        saved = torclients.send
        self.addCleanup(setattr, torclients, "send", saved)
        torclients.send = lambda c, uri, phone, sequential=False: self.sent.append((c["kind"], uri))
        self.d.toast = lambda *a, **k: None
        self.d._phone_quiet = lambda dlg=None: None

    def test_torrent_goes_to_biglybt(self):
        bigly = {"id": "b", "kind": "transmission", "name": "BiglyBT", "url": "http://phone:9093/transmission/rpc"}
        self.d.tor_targets = lambda: [("BiglyBT on the phone", bigly)]
        self.d._client_on_phone = lambda c, dlg=None: c
        took = self.d.tor_send(None, {"id": "phone", "kind": "phone"}, [{"title": "x", "magnet": "magnet:?a"}])
        self.assertEqual((took, self.sent), (1, [("transmission", "magnet:?a")]))

    def test_no_client_nothing_sent(self):
        self.d.tor_targets = lambda: []
        took = self.d.tor_send(None, {"id": "phone", "kind": "phone"}, [{"title": "x", "magnet": "magnet:?a"}])
        self.assertEqual((took, self.sent), (0, []))

    def test_switch_off_uses_the_phone(self):
        self.on = False
        self.d._client_on_phone = lambda c, dlg=None: c
        took = self.d.tor_send(None, {"id": "phone", "kind": "phone"}, [{"title": "x", "magnet": "magnet:?a"}])
        self.assertEqual(self.sent, [("phone", "magnet:?a")])

    def test_version_from_addon_xml(self):
        with open(os.path.join(HERE, "..", "addon", "script.kodisorter", "addon.xml")) as f:
            import re
            want = re.search(r'<addon\b[^>]*\bversion="([^"]+)"', f.read()).group(1)
        self.d.__dict__["__file__"] = os.path.join(HERE, "..", "addon", "script.kodisorter", "default.py")
        self.assertEqual(self.d.addon_version(), want)


if __name__ == "__main__":
    unittest.main()
