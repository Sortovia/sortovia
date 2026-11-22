"""Cookies from Download (Nov 21 bug): a cookies file that isn't signed in to YouTube must never replace signed-in
cookies. It's refused and removed from Download, and the add-on hears about it."""
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import yt_helper  # noqa: E402

HEAD = "# Netscape HTTP Cookie File\n"
OUT = HEAD + ".youtube.com\tTRUE\t/\tTRUE\t1800000000\tYSC\tabc\n.youtube.com\tTRUE\t/\tTRUE\t1800000000\tPREF\tf=1\n"
IN = OUT + ".youtube.com\tTRUE\t/\tTRUE\t1800000000\tSAPISID\tx\n.youtube.com\tTRUE\t/\tTRUE\t1800000000\tLOGIN_INFO\ty\n"


class Cookies(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.share, self.conf = os.path.join(self.tmp, "Download"), os.path.join(self.tmp, "conf")
        os.makedirs(self.share)
        for name, value in (("SHARE", self.share), ("CONF", self.conf), ("COOKIES", os.path.join(self.conf, "youtube-cookies.txt"))):
            p = mock.patch.object(yt_helper, name, value)
            p.start()
            self.addCleanup(p.stop)
        for d in (yt_helper.LAST_IMPORT, yt_helper.LAST_REFUSED):
            p = mock.patch.dict(d, {"name": None, "when": 0})
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(yt_helper, "log", lambda m: None).start()

    def drop(self, name, text, age=0):
        path = os.path.join(self.share, name)
        with open(path, "w") as f:
            f.write(text)
        t = time.time() - age
        os.utime(path, (t, t))
        return path

    def installed(self):
        with open(yt_helper.COOKIES) as f:
            return f.read()

    def test_signed_in_file_is_imported(self):
        self.drop("cookies.txt", IN)
        st = yt_helper.cookies_status()
        self.assertEqual((st["imported"], st["signed_in"], st["refused"]), ("cookies.txt", True, None))
        self.assertEqual(os.listdir(self.share), [])

    def test_signed_out_file_never_replaces_signed_in_cookies(self):
        self.drop("youtube.com_cookies.txt", IN)
        yt_helper.import_cookies()
        bad = self.drop("cookies.firefox-private.txt", OUT)
        st = yt_helper.cookies_status()
        self.assertEqual(self.installed(), IN, "the working cookies stay")
        self.assertEqual((st["imported"], st["refused"], st["signed_in"]), (None, "cookies.firefox-private.txt", True))
        self.assertFalse(os.path.exists(bad), "the signed-out file is taken out of Download")

    def test_newest_good_file_wins_over_an_older_signed_out_one(self):
        """Nov 21: the signed-out export sat in Download under the good one; after the good one was taken, the
        next check took the signed-out one and broke downloads."""
        self.drop("cookies.firefox-private.txt", OUT, age=240)
        self.drop("cookies.firefox-private(1).txt", IN)
        self.assertEqual(yt_helper.import_cookies(), "cookies.firefox-private(1).txt")
        self.assertIsNone(yt_helper.import_cookies())
        self.assertEqual(self.installed(), IN)
        self.assertEqual(os.listdir(self.share), [])

    def test_signed_out_file_is_still_taken_when_there_is_nothing_better(self):
        self.drop("cookies.txt", OUT)
        st = yt_helper.cookies_status()
        self.assertEqual((st["imported"], st["signed_in"]), ("cookies.txt", False))

    def test_other_text_files_are_left_alone(self):
        keep = self.drop("cookie-recipe.txt", "chocolate chip, no youtube here")
        yt_helper.import_cookies()
        self.assertTrue(os.path.exists(keep))


if __name__ == "__main__":
    unittest.main()
