"""Start-up: no dialog before the window, the update check in the background (a banner on Home), logs in the
background, no double start."""
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class StartUp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        os.makedirs(os.path.join(self.tmp, "data"))
        props = self.props = {}

        class Win:
            def getProperty(self, k): return props.get(k, "")
            def setProperty(self, k, v): props[k] = v
            def clearProperty(self, k): props.pop(k, None)
        gui = sys.modules["xbmcgui"]
        gui.Window = lambda n: Win()
        self.events = events = []
        self.cancel = False
        test = self

        class Prog:
            def create(self, *a): events.append("splash")
            def update(self, pct, msg=""): events.append("tick")
            def iscanceled(self): return test.cancel
            def close(self): events.append("closed")
        gui.DialogProgress = Prog
        d.toast = lambda msg, ms=0: events.append("toast:" + msg)
        d.log = lambda msg: None
        d.send_logs = lambda why, dlg=None: events.append("logs:" + why)
        d.phone_address = lambda dlg, ask=True, port=8080: ""

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_start(self, latest):
        self.d.latest_version = latest
        self.d.xbmcaddon.Addon = lambda *a: type("A", (), {"getAddonInfo": lambda self, k: "2.0.9"})()
        self.d._in_background = lambda fn: fn()
        return self.d.start_up(None)

    def test_no_dialog_in_front_of_the_window(self):
        """2.0.10: the check runs in the background; nothing is shown before the window opens."""
        self.assertFalse(self.run_start(lambda: "2.0.9"))
        self.assertNotIn("splash", self.events)
        self.assertNotIn(self.d.PROP_UPDATE, self.props)

    def test_a_newer_version_shows_on_home(self):
        self.run_start(lambda: "2.0.10")  # numbers, not letters: 2.0.10 is newer than 2.0.9
        self.assertEqual(self.props.get(self.d.PROP_UPDATE), "2.0.10")

    def test_no_internet_is_quiet(self):
        def fail():
            raise OSError("offline")
        self.assertFalse(self.run_start(fail))
        self.assertNotIn(self.d.PROP_UPDATE, self.props)

    def test_logs_go_in_the_background_when_password_saved(self):
        self.d.load_cache = lambda path: {"dav": {"pass": "x"}} if path.endswith("phone.json") else {}
        self.run_start(lambda: "2.0.9")
        self.assertIn("logs:start", self.events)

    def test_second_click_is_ignored_while_starting(self):
        self.assertFalse(self.d.already_starting())
        self.props[self.d.PROP_STARTING] = str(time.time())
        self.assertTrue(self.d.already_starting())
        self.props[self.d.PROP_STARTING] = str(time.time() - 600)  # stale after a crash
        self.assertFalse(self.d.already_starting())


if __name__ == "__main__":
    unittest.main()
