"""The category menu: every entry opens a real folder or runs a real action."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class Menu(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        props = {}

        class Win:
            def getProperty(self, k): return props.get(k, "")
            def setProperty(self, k, v): props[k] = v
            def clearProperty(self, k): props.pop(k, None)
        sys.modules["xbmcgui"].Window = lambda n: Win()
        self.props = props
        saved = {"last_settings.json": {"src": "dav://kodi:pw@PHONE:8080/", "dest": "win-lib://removable/E:\\\\"}}
        d.load_cache = lambda path: saved.get(os.path.basename(path or ""), {})
        d.onboarding_state = lambda: None

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pages(self, ctx=None):
        """Every group page of the 2.0 window and what its cards lead to."""
        import ui_pages
        ctx = ctx or {"xbox": True, "dev": True, "last": "x", "resume": "y"}
        out, todo = {}, ["transfer", "music", "library", "settings", "rd_lists"]
        while todo:
            name = todo.pop()
            if name in out:
                continue
            got = ui_pages.cards(name, ctx)
            self.assertIsNotNone(got, name)
            out[name] = got[3]
            todo += [t[5:] for t in got[3].values() if t.startswith("page:")]
        return out

    def test_every_entry_leads_somewhere(self):
        for name, targets in self.pages().items():
            for key, t in targets.items():
                if t.startswith("act:"):
                    self.assertTrue(t[4:] in self.d.ACTIONS or t[4:] == "dev_menu", (name, key, t))
        root = self.d.menu_items("root")
        self.assertIn("home", [i["action"] for i in root])

    def test_the_old_menus_are_gone(self):
        for name in ("tags", "tools", "settings_help", "sort", "youtube", "realdebrid", "file", "library", "dj"):
            self.assertEqual(self.d.menu_items(name), [], name)
        self.assertNotIn("home_toggle", self.d.ACTIONS)

    def test_new_screens_fit_without_scrolling(self):
        import ui_pages
        for name in self.pages():
            self.assertLessEqual(len(ui_pages.cards(name, {"xbox": True, "dev": True, "last": "x", "resume": "y"})[2]),
                                 8, name)
        self.assertIn("act:drive_letter", ui_pages.cards("maintenance", {"xbox": True})[3].values())
        self.assertNotIn("act:drive_letter", ui_pages.cards("maintenance", {})[3].values())

    def test_music_tools_are_under_music(self):
        music = set()
        pages = self.pages()
        for name in ("music", "music_art", "dj", "music_undo"):
            music |= set(t[4:] for t in pages[name].values() if t.startswith("act:"))
        for a in ("music_tags", "music_tags_undo", "genre_dry_run", "phone_tags", "music_art", "audio_pick",
                  "tag_edit", "dj_order"):
            self.assertIn(a, music)
        lib = set(t[4:] for t in pages["library"].values())
        self.assertFalse(music & lib)

    def test_clean_asks_which_then_runs_each(self):
        ran = []
        self.d.clean_tv_library = lambda dlg: ran.append("TV")
        self.d.fix_wrong_movies = lambda dlg: ran.append("Movies")
        self.d.clean_music_library = lambda dlg: ran.append("Music")
        self.assertIn("act:clean_library", self.pages()["library"].values())
        self.d.clean_library(type("D", (), {"multiselect": lambda s, title, rows: [0, 2]})())
        self.assertEqual(ran, ["TV", "Music"])

    def test_dev_tools_only_appear_with_the_dev_file(self):
        real = self.d.devtools
        self.addCleanup(setattr, self.d, "devtools", real)
        self.d.devtools = None
        self.assertNotIn("Dev", [i["label"] for i in self.d.menu_items("root")])
        self.assertEqual(self.d.menu_items("dev"), [])

    def test_organise_runs_each_folder_ticked(self):
        ran = []
        self.d.tidy_library = lambda dlg, spath, kind: ran.append(kind)
        self.d._comics = lambda fn: (lambda dlg, spath: ran.append("Comics"))
        dlg = type("D", (), {"multiselect": lambda s, title, rows: [0, 2, 3]})()
        self.d.organise_folders(dlg, "s")
        self.assertEqual(ran, ["TV", "Music", "Comics"])
        dlg = type("D", (), {"multiselect": lambda s, title, rows: None})()
        ran.clear()
        self.d.organise_folders(dlg, "s")
        self.assertEqual(ran, [])

    def test_running_move_shows_first(self):
        self.props[self.d.PROP_RUN] = "3 of 41"
        first = self.d.menu_items("root")[0]
        self.assertEqual(first["action"], "running")

    def test_a_second_sort_is_not_started_during_a_move(self):
        self.props[self.d.PROP_RUN] = "3 of 41"
        called = []
        self.d.running_menu = lambda dlg, status: called.append(status)
        self.d.ACTIONS["same"] = lambda dlg, spath: called.append("ran")
        sys.modules["xbmcgui"].Dialog = lambda: None
        sys.modules["xbmc"].executebuiltin = lambda c: None
        self.d.do_action("same")
        self.assertEqual(called, ["3 of 41"])


class AfterAnUpdate(unittest.TestCase):
    def test_opening_goes_straight_to_the_window(self):
        """2.1.0: the window opens first (the start-up checks run on it once it's up), Kodi stays where it was
        and the old list is never shown."""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        d = load_default(os.path.join(tmp, "data"))
        calls = []
        plugin = type(sys)("xbmcplugin")
        plugin.endOfDirectory = lambda handle, succeeded=True, **k: calls.append(("end", succeeded))
        sys.modules["xbmcplugin"] = plugin
        self.addCleanup(sys.modules.pop, "xbmcplugin", None)
        d.xbmc.executebuiltin = lambda c: calls.append(("builtin", c))

        class Win:
            def getProperty(self, k): return ""
        d.home = lambda: Win()
        checks = []
        d.startup_checks = lambda dlg: checks.append(1)
        listed = []
        d.list_menu = lambda handle, name: listed.append(name)
        d.do_action = lambda name: calls.append(("action", name))
        d.plugin_main(["plugin://script.kodisorter/", "7", ""])
        self.assertEqual(calls, [("end", False), ("action", "home")])
        self.assertEqual((listed, checks), ([], []))  # checks wait for the first page


if __name__ == "__main__":
    unittest.main()
