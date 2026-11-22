"""2.2.0 (ticket 2ylky, "C, both"): Tidy YouTube folders - lessons out of YouTube videos into Tutorials, the old
Music and DJing folder into Tutorials, folders with near the same name merged."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402

T, Y, M = "D:/Tutorials/", "D:/YouTube videos/", "D:/Music and DJing/"
TREE = {
    T: (["Claude", "Claude Code", "Other", "Ableton Live"], []),
    T + "Claude/": ([], ["a.mp4", "b.mp4"]),
    T + "Claude Code/": ([], ["c.mp4", "d.mp4", "e.mp4"]),
    T + "Other/": ([], ["o.mp4"]),
    T + "AutoCAD/": ([], ["x.mp4"]),
    Y: (["Cooking"], ["AutoCAD 2024 tutorial for beginners.mp4", "AutoCAD 2024 tutorial for beginners.nfo",
                      "My holiday.mp4"]),
    Y + "Cooking/": ([], ["Pasta.mp4"]),
    M: (["DJing"], []),
    M + "DJing/": ([], ["Beatmatching.mp4"]),
}


class Tidy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.d.load_cache = lambda p: {}

    def plan(self, old=M):
        def listdir(f):
            f = f.replace("\\\\", "/")
            if f not in TREE:
                raise OSError(f)
            return TREE[f]
        return [(a.replace("\\\\", "/"), b.replace("\\\\", "/")) for a, b in
                self.d.yt_tidy_plan(T.rstrip("/"), Y.rstrip("/"), old.rstrip("/"), listdir)]

    def test_lessons_move_with_their_nfo_the_rest_stays(self):
        plan = dict(self.plan())
        src = Y + "AutoCAD 2024 tutorial for beginners.mp4"
        self.assertTrue(plan[src].startswith(T + "AutoCAD/"))
        self.assertEqual(plan[Y + "AutoCAD 2024 tutorial for beginners.nfo"],
                         T + "AutoCAD/AutoCAD 2024 tutorial for beginners.nfo")
        self.assertNotIn(Y + "My holiday.mp4", plan)
        self.assertNotIn(Y + "Cooking/Pasta.mp4", plan)

    def test_old_music_and_djing_goes_into_tutorials(self):
        self.assertEqual(dict(self.plan())[M + "DJing/Beatmatching.mp4"], T + "Music and DJing/DJing/Beatmatching.mp4")
        self.assertNotIn(M + "DJing/Beatmatching.mp4", dict(self.plan(old="")))

    def test_similar_folders_merge_into_the_bigger(self):
        plan = dict(self.plan())
        self.assertEqual(plan[T + "Claude/a.mp4"], T + "Claude Code/a.mp4")
        self.assertNotIn(T + "Claude Code/c.mp4", plan)
        self.assertNotIn(T + "Other/o.mp4", plan)

    def test_tool_is_on_the_youtube_settings(self):
        import ui_pages
        self.assertIn("yt_tidy", self.d.ACTIONS)
        self.assertTrue(any(c[-1] == "act:yt_tidy" for c in ui_pages.menu("yt_settings", {})[2]))


if __name__ == "__main__":
    unittest.main()
