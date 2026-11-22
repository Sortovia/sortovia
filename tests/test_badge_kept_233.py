"""Ticket 7vaj: the side bar's Downloads number flashed and went when changing page: the Downloads button was
remade (its look changes) and drawn over the kept badge."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402,F401  (sets up the Kodi stubs)
import shell  # noqa: E402


class BadgeKept(unittest.TestCase):
    def test_badge_remade_with_the_downloads_button(self):
        st = {"downloads": 49, "drive": "D:\\", "version": "2.3"}
        old = shell.side_bar("downloads", st)
        new = shell.side_bar("search", st)
        made = set(w["key"] for w in old)
        kept = shell._kept(old, new, made)
        self.assertNotIn("nav:downloads", kept)
        self.assertNotIn("nav:badge", kept)
        self.assertNotIn("nav:badge:s", kept)

    def test_badge_kept_when_downloads_button_is(self):
        st = {"downloads": 3, "drive": "D:\\", "version": "2.3"}
        old = shell.side_bar("search", st)
        new = shell.side_bar("sort", st)
        kept = shell._kept(old, new, set(w["key"] for w in old))
        self.assertIn("nav:downloads", kept)
        self.assertIn("nav:badge:s", kept)
