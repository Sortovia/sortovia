"""2.3.11 (board tickets qze7, uwtc): AI music and Claude model videos get real Tutorials folders, "from scratch" isn't
DJ scratching, the Tidy tool re-files loose lessons older rules left in Other, and "Season 1 Episode 1" is TV."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
import sortlib  # noqa: E402
from test_library_folders import load_default  # noqa: E402

T = "D:/Tutorials/"
FABLE = "I Tested Fable 5.2 vs Opus 5.5 on 5 Real Use Cases.mp4"
SUNO = "Best AI MUSIC Generator 2026： Suno vs Udio TIER List (20 Tools Tested).mp4"
ABLETON = "Learn Ableton Live from Scratch (Complete Beginner Course).mp4"
TREE = {
    T: (["Claude", "Other", "Music and DJing"], []),
    T + "Claude/": ([], ["x.mp4"]),
    T + "Other/": (["Some Course"], [FABLE, SUNO, SUNO[:-4] + ".nfo", "Knitting basics tutorial.mp4"]),
    T + "Other/Some Course/": ([], ["1.mp4"]),
    T + "Music and DJing/": (["DJing"], []),
    T + "Music and DJing/DJing/": ([], [ABLETON, "How to beatmatch.mp4"]),
}


def yt(name):
    return sortlib.plan_youtube(name, name.rsplit(".", 1)[0])[:-1]


class Rules(unittest.TestCase):
    def test_claude_model_names(self):
        self.assertEqual(yt(FABLE), ("Tutorials", "Claude"))
        self.assertEqual(yt("Sonnet 5 vs Opus Head-to-Head： The Results.mp4"), ("Tutorials", "Claude"))
        self.assertNotEqual(yt("Beethoven Opus 27 Moonlight Sonata Lesson.mp4")[1:], ("Claude",))

    def test_ai_music_has_its_own_folder(self):
        for n in (SUNO, "How To Use Your Voice In Sonauto Ai – Ultimate Tutorial.mp4",
                  "AI Music Is Better Than ＂Real＂ Music.mp4", "Sonauto AI Review — I Made a Full Song With AI.mp4"):
            self.assertEqual(yt(n), ("Tutorials", "AI Music"), n)

    def test_from_scratch_is_not_dj_scratching(self):
        self.assertEqual(yt(ABLETON), ("Tutorials", "Music and DJing", "Making music"))
        self.assertEqual(yt("How to Scratch on a DJ Controller.mp4"), ("Tutorials", "Music and DJing", "DJing"))

    def test_spelled_out_season_episode_is_tv(self):
        folder = "The Altruists 2026 S01 720p -PW"
        for n, ep in (("The Altruists (2026) Season 1 Episode 1- Inappropriate Relationships - PrimeWire.mp4", "S01E01"),
                      ("The Altruists (2026) Season 1 Episode 2- Episode 2 - PrimeWire.mp4", "S01E02")):
            parts, kind, note = sortlib.plan_name(n, folder)
            self.assertEqual((parts[:3], kind), (("TV", "The Altruists (2026)", "Season 01"), "tv"))
            self.assertIn(ep, parts[3])
            self.assertEqual(note, "")
        self.assertEqual(sortlib.plan_name("The Four Seasons (1981).mkv", "")[1], "movie")


class YouTubeSort(unittest.TestCase):
    """Ticket 8l4w: Sort by did nothing for YouTube videos (no timestamp or size in YouTube's search reply)."""
    def test_newest_and_largest_sort_videos(self):
        import searchview as sv
        now = 1800000000
        rows = [sv.from_youtube(x, now) for x in (
            {"title": "old", "published": "4 years ago", "duration": 60},
            {"title": "new", "published": "2 days ago", "duration": 900},
            {"title": "mid", "published": "3 months ago", "duration": 300},
            {"title": "unknown"})]
        self.assertEqual([r["title"] for r in sv.sorted_results(rows, "newest")], ["new", "mid", "old", "unknown"])
        self.assertEqual([r["title"] for r in sv.sorted_results(rows, "largest")], ["new", "mid", "old", "unknown"])
        tor = {"kind": "tor", "title": "t", "size": 5, "seeders": 1, "added": 0, "views": 0}
        self.assertEqual(sv.sorted_results(rows + [tor], "largest")[0]["title"], "t")


class Tidy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.d.load_cache = lambda p: {}

    def plan(self):
        def listdir(f):
            f = f.replace("\\\\", "/")
            if f not in TREE:
                raise OSError(f)
            return TREE[f]
        return dict((a.replace("\\\\", "/"), b.replace("\\\\", "/")) for a, b in self.d.yt_tidy_plan(T.rstrip("/"), "", "", listdir))

    def test_loose_lessons_move_to_their_folders(self):
        p = self.plan()
        self.assertEqual(p[T + "Other/" + FABLE], T + "Claude/" + FABLE)
        self.assertEqual(p[T + "Other/" + SUNO], T + "AI Music/" + SUNO)
        self.assertEqual(p[T + "Other/" + SUNO[:-4] + ".nfo"], T + "AI Music/" + SUNO[:-4] + ".nfo")
        self.assertEqual(p[T + "Music and DJing/DJing/" + ABLETON], T + "Music and DJing/Making music/" + ABLETON)

    def test_the_rest_stays(self):
        p = self.plan()
        self.assertNotIn(T + "Other/Knitting basics tutorial.mp4", p)
        self.assertNotIn(T + "Other/Some Course/1.mp4", p)
        self.assertNotIn(T + "Music and DJing/DJing/How to beatmatch.mp4", p)


if __name__ == "__main__":
    unittest.main()
