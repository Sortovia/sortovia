"""1.67.3: "IASIP S01E01.mp4" goes to It's Always Sunny in Philadelphia, not TV/IASIP."""
import os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import sortlib  # noqa: E402
from test_library_folders import load_default  # noqa: E402


class ShortNames(unittest.TestCase):
    def test_initials(self):
        self.assertEqual(sortlib.initials("It's Always Sunny in Philadelphia"), "IASIP")

    def test_from_folder(self):
        parts = sortlib.plan_name("IASIP S14E07 The Gang Solves Global Warming.mp4",
                                  "Download/Real-Debrid/It's Always Sunny in Philadelphia Season 1-14 - threesixtyp")[0]
        self.assertEqual(parts[1:3], ("It's Always Sunny in Philadelphia", "Season 14"))
        parts = sortlib.plan_name("IASIP S09E05 Mac Day.mp4", "It's Always Sunny in Philadelphia S01-S14 (2005-)")[0]
        self.assertEqual(parts[1], "It's Always Sunny in Philadelphia")

    def test_normal_names_unchanged(self):
        self.assertEqual(sortlib.plan_name("ER S01E01.mkv", "Some.Folder")[0][1], "ER")
        self.assertEqual(sortlib.plan_name("Its.Always.Sunny.in.Philadelphia.S13E02.mp4", "x")[0][1],
                         "Its Always Sunny in Philadelphia")

    def test_library_folder_wins_over_short_folder(self):
        tmp = tempfile.mkdtemp()
        try:
            d = load_default(os.path.join(tmp, "data"))
            for show in ("Its Always Sunny in Philadelphia", "IASIP", "ER"):
                os.makedirs(os.path.join(tmp, "TV", show))
            d.kind_root = lambda kind, dest: os.path.join(tmp, kind) + "/"
            d._subdirs = lambda p: sorted(os.listdir(p))
            out = d.use_library_names(("TV", "IASIP", "Season 14", "IASIP S14E07.mp4"), tmp)
            self.assertEqual(out[1], "Its Always Sunny in Philadelphia")
            self.assertEqual(out[3], "Its Always Sunny in Philadelphia S14E07.mp4")
            self.assertEqual(d.use_library_names(("TV", "ER", "Season 01", "ER S01E01.mkv"), tmp)[1], "ER")
        finally:
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
