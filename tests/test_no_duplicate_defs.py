"""2.3.16: two top-level functions with one name means the later one silently wins (Look up channel and upload
date called the wrong yt_details and failed on the Xbox)."""
import glob
import os
import re
import unittest

ADDON = os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter")


class NoDuplicateDefs(unittest.TestCase):
    def test_each_top_level_function_name_once(self):
        for path in glob.glob(os.path.join(ADDON, "*.py")):
            names = re.findall(r"(?m)^def (\w+)", open(path, encoding="utf-8").read())
            dups = sorted(set(n for n in names if names.count(n) > 1))
            self.assertEqual(dups, [], os.path.basename(path))


if __name__ == "__main__":
    unittest.main()
