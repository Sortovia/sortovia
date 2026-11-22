"""The Sortovia Helper app runs tools/yt_helper.py for YouTube with its own Python (no Termux): how yt-dlp, the
JavaScript runtime and ffmpeg are found from YT_* settings, and YT_ONLY answering /yt/* only. Also a real run:
the helper started as the app starts it, on 127.0.0.1, answering /yt/ping with a stand-in yt-dlp."""
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from urllib.request import Request, urlopen

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import yt_helper  # noqa: E402


class Commands(unittest.TestCase):
    def test_ytdlp_cmd_from_app(self):
        with mock.patch.dict(os.environ, {"YT_DLP_CMD": json.dumps(["/app/libpython.so", "/app/yt-dlp"])}):
            self.assertEqual(yt_helper.ytdlp_cmd(), ["/app/libpython.so", "/app/yt-dlp"])
            self.assertEqual(yt_helper.base_cmd()[:3], ["/app/libpython.so", "/app/yt-dlp", "--no-warnings"])

    def test_bad_ytdlp_cmd_falls_back(self):
        for bad in ("not json", "[]", "\"yt-dlp\"", "[1, 2]"):
            with mock.patch.dict(os.environ, {"YT_DLP_CMD": bad}), \
                    mock.patch.object(yt_helper, "tool", lambda n: "/t/" + n):
                self.assertEqual(yt_helper.ytdlp_cmd(), ["/t/yt-dlp"], bad)

    def test_termux_defaults(self):
        env = dict((k, v) for k, v in os.environ.items() if not k.startswith("YT_"))
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(yt_helper, "tool", lambda n: "/t/" + n), \
                mock.patch.object(yt_helper, "COOKIES", "/nonexistent/cookies.txt"):
            self.assertEqual(yt_helper.base_cmd(), ["/t/yt-dlp", "--no-warnings", "--js-runtimes", "node:/t/node",
                                                    "--ffmpeg-location", "/t/ffmpeg"])

    def test_app_runtime_and_ffmpeg(self):
        with mock.patch.dict(os.environ, {"YT_DLP_CMD": "[\"py\", \"yd\"]", "YT_JS_RUNTIME": "quickjs:/app/libqjs.so",
                                          "YT_FFMPEG": "/app/bin"}), \
                mock.patch.object(yt_helper, "tool", lambda n: None), \
                mock.patch.object(yt_helper, "COOKIES", "/nonexistent/cookies.txt"):
            self.assertEqual(yt_helper.base_cmd(), ["py", "yd", "--no-warnings", "--js-runtimes",
                                                    "quickjs:/app/libqjs.so", "--ffmpeg-location", "/app/bin"])

    def test_no_runtime_no_flag(self):
        env = dict((k, v) for k, v in os.environ.items() if not k.startswith("YT_"))
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(yt_helper, "tool", lambda n: None), \
                mock.patch.object(yt_helper, "COOKIES", "/nonexistent/cookies.txt"):
            self.assertNotIn("--js-runtimes", yt_helper.base_cmd())
            self.assertNotIn("--ffmpeg-location", yt_helper.base_cmd())


class FakeHandler(yt_helper.Handler):
    def __init__(self, path, body=None):  # no socket
        self.path = path
        self.sent = None
        self._b = body or {}

    def _authed(self):
        return True

    def _body(self):
        return self._b

    def _send(self, obj, code=200):
        self.sent = (code, obj)


class YtOnly(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(yt_helper, "YT_ONLY", True)
        p.start()
        self.addCleanup(p.stop)

    def test_tor_and_files_refused(self):
        for meth, path in (("do_GET", "/tor/jobs"), ("do_POST", "/tor/add"), ("do_POST", "/files/move"),
                           ("do_POST", "/phone/music"), ("do_PUT", "/phone/music/file?to=a")):
            h = FakeHandler(path)
            getattr(h, meth)()
            self.assertEqual(h.sent[0], 404, path)

    def test_yt_still_answers(self):
        saved = list(yt_helper.JOBS)
        self.addCleanup(lambda: yt_helper.JOBS.__setitem__(slice(None), saved))
        yt_helper.JOBS[:] = [{"id": "1", "state": "queued", "file": ""}]
        h = FakeHandler("/yt/jobs")
        h.do_GET()
        self.assertEqual(h.sent, (200, {"jobs": [{"id": "1", "state": "queued", "file": ""}]}))


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class RealRun(unittest.TestCase):
    """Started the way the app starts it: env only, no Termux, no HOME config."""

    def test_ping_through_a_real_process(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        conf, share = os.path.join(tmp, "conf"), os.path.join(tmp, "share")
        os.makedirs(conf)
        os.makedirs(share)
        with open(os.path.join(conf, "password"), "w") as f:
            f.write("pw\n")
        fake = os.path.join(tmp, "fake_ytdlp.py")
        with open(fake, "w") as f:
            f.write("import sys\nprint('2099.01.01' if '--version' in sys.argv else 'x')\n")
        port = _free_port()
        env = {"PATH": "/usr/bin:/bin", "HOME": os.path.join(tmp, "home"), "YT_ONLY": "1", "YT_HOST": "127.0.0.1",
               "YT_HELPER_PORT": str(port), "YT_CONF": conf, "YT_TMP": os.path.join(tmp, "yt"), "YT_SHARE": share,
               "YT_DLP_CMD": json.dumps([sys.executable, fake]), "YT_JS_RUNTIME": "quickjs:/nowhere/libqjs.so"}
        proc = subprocess.Popen([sys.executable, os.path.join(TOOLS, "yt_helper.py")], env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)
        auth = "Basic " + base64.b64encode(b"kodi:pw").decode()
        got, err = None, None
        for _ in range(100):
            try:
                with urlopen(Request("http://127.0.0.1:%d/yt/ping" % port, headers={"Authorization": auth}),
                             timeout=5) as r:
                    got = json.loads(r.read().decode())
                break
            except Exception as e:  # not listening yet
                err = e
                time.sleep(0.1)
        self.assertIsNotNone(got, err)
        self.assertEqual(got["yt_dlp"], "2099.01.01")
        self.assertTrue(got["node"])
        self.assertEqual(got["by"], "app")
        self.assertEqual(got["folder"], os.path.join(share, "YouTube"))
        with self.assertRaises(Exception) as e:
            urlopen(Request("http://127.0.0.1:%d/tor/jobs" % port, headers={"Authorization": auth}), timeout=5)
        self.assertEqual(getattr(e.exception, "code", None), 404)
        self.assertFalse(os.path.exists(os.path.join(share, "Torrents")))  # no torrent folders made


if __name__ == "__main__":
    unittest.main()
