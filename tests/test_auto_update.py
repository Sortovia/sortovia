"""2.2.5: updates install by themselves (switch, on by default); off, or a failed install, shows the banner."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402


class AutoUpdate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        d = self.d = load_default(os.path.join(tmp, "data"))
        self.installed, self.props, self.switch, self.fail = [], {}, {}, False
        d.latest_version_within = lambda wait, tick=None: "99.0.0"
        d.setting_on = lambda name, default=True: self.switch.get(name, default)

        def install(v, folder, step=None):
            if self.fail:
                raise IOError("no internet")
            self.installed.append(v)
        d.install_update = install
        d.toast = lambda *a, **k: None

        class Home(object):
            def setProperty(s, k, v):
                self.props[k] = v

            def clearProperty(s, k):
                self.props.pop(k, None)
        d.home = lambda: Home()

    def test_installs_by_itself(self):
        self.d._update_in_background()
        self.assertEqual(self.installed, ["99.0.0"])
        self.assertNotIn(self.d.PROP_UPDATE, self.props)

    def test_switch_off_shows_banner(self):
        self.switch["auto_update"] = False
        self.d._update_in_background()
        self.assertEqual(self.installed, [])
        self.assertEqual(self.props.get(self.d.PROP_UPDATE), "99.0.0")

    def test_failed_install_shows_banner(self):
        self.fail = True
        self.d._update_in_background()
        self.assertEqual(self.props.get(self.d.PROP_UPDATE), "99.0.0")

    def test_switch_listed(self):
        self.assertIn(("auto_update", True), self.d.UI_SWITCHES)


if __name__ == "__main__":
    unittest.main()
