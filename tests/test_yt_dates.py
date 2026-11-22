"""2.3.14 (ticket xnld): Set file dates to upload dates."""
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class Dlg(object):
    def __init__(self):
        self.said = []

    def ok(self, *a):
        self.said.append(a[1])


class Prog(object):
    def create(self, *a): pass
    def update(self, *a): pass
    def iscanceled(self): return False
    def close(self): pass


class YtDatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = load_default(os.path.join(self.tmp, "data"))
        self.root = os.path.join(self.tmp, "drive")
        self.d.screens.Progress = Prog
        root = self.root
        self.d.load_cache = lambda p: {"dest": root} if p.endswith("youtube.json") else {}
        self.d.resolve_dest = lambda x: (x,)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_dated_names_plan(self):
        import youtube
        folder = os.path.join(self.root, "Tutorials", "Crypto Trading")
        os.makedirs(folder)
        names = ["Lesson.mp4", "Lesson.nfo", "Lesson-thumb.jpg", "Lesson two.mp4", "No info.mp4",
                 "2023-01-01 - Already.mp4"]
        for n in names:
            open(os.path.join(folder, n), "w").close()
        idx = {youtube.meta_key("Lesson.mp4"): {"upload_date": "20230709"},
               youtube.meta_key("Already.mp4"): {"upload_date": "20230101"}}
        plan = self.d.yt_date_renames([folder], idx, listdir=lambda f: ([], os.listdir(f)))
        got = sorted((os.path.basename(a), os.path.basename(b)) for a, b in plan)
        self.assertEqual(got, [("Lesson-thumb.jpg", "2023-07-09 - Lesson-thumb.jpg"),
                               ("Lesson.mp4", "2023-07-09 - Lesson.mp4"), ("Lesson.nfo", "2023-07-09 - Lesson.nfo")])

    def test_key_ignores_date(self):
        import youtube
        self.assertEqual(youtube.meta_key("2023-07-09 - Lesson.mp4"), youtube.meta_key("Lesson.mp4"))


class LookUpOnlyNew(unittest.TestCase):
    def test_skips_known_and_recent_misses(self):
        d = load_default(tempfile.mkdtemp())
        import youtube
        known, miss, old_miss = "Known one.mp4", "Not on YouTube.mp4", "Missed long ago.mp4"
        idx = {youtube.meta_key(known): {}}
        now = 1000000000
        misses = {youtube.meta_key(miss): now - 86400, youtube.meta_key(old_miss): now - 40 * 86400}
        self.assertEqual(d.yt_to_look_up([known, miss, old_miss, "New.mp4"], idx, misses, now),
                         [old_miss, "New.mp4"])


if __name__ == "__main__":
    unittest.main()
