"""Anime files named with "Ep15" (no dash, no S01E15) are episodes, not "can't tell TV vs movie"."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import sortlib  # noqa: E402


class AnimeEp(unittest.TestCase):
    def test_group_underscores_ep(self):
        self.assertEqual(sortlib.parse_episode("[Exiled-Destiny]_Paragon_The_Maxim_Ep15_(29232299)")[:3],
                         ("Paragon The Maxim", 1, "S01E15"))

    def test_episode_word(self):
        self.assertEqual(sortlib.parse_episode("Show Episode 3")[2], "S01E03")
        self.assertEqual(sortlib.episode_tag("[Exiled-Destiny]_Paragon_The_Maxim_Ep20_(E06632E3).mkv"), "S01E20")

    def test_dash_form_still_works(self):
        self.assertEqual(sortlib.parse_episode("[Underwater] Paragon - the motto - 15 (720p) [74A9B8F9]")[2], "S01E15")

    def test_plain_number_not_an_episode(self):
        self.assertIsNone(sortlib.parse_episode("Keep It 100"))


if __name__ == "__main__":
    unittest.main()
