"""The 2.0 window driven from default.py: every page builds from the add-on's real data (with no phone), clicks
lead to the right page or action, Back walks back, and New in your library remembers what a move put there."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class Win(object):
    def __init__(self):
        self.hidden = 0

    def hide(self):
        self.hidden += 1


class UiMain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        props = self.props = {}

        class Home:
            def getProperty(self, k): return props.get(k, "")
            def setProperty(self, k, v): props[k] = v
            def clearProperty(self, k): props.pop(k, None)
        sys.modules["xbmcgui"].Window = lambda n: Home()
        store = self.store = {}
        d.load_cache = lambda path: dict(store.get(os.path.basename(path or ""), {}))
        d.save_cache = lambda path, c, verify=True: store.__setitem__(os.path.basename(path), c) or True
        d._phone_quiet = lambda dlg=None: None
        d.bt_jobs = lambda phone=None: []
        d.on_xbox = lambda: True
        self.ran = []
        d.do_action = lambda name: self.ran.append(name)
        self.ui = {"page": "home", "stack": [], "focus": {}, "phone": None, "phone_at": 0,
                   "dl": {"shown": "all", "offset": 0}, "search": d.ui_search_state()}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_every_page_builds(self):
        import ui_pages
        names = ["home", "downloads", "search"] + [n for n in ("transfer", "music", "library", "settings")] + \
            sorted(set(ui_pages.PARENT))
        for name in names:
            self.ui["page"] = name
            page = self.d.ui_build(self.ui)
            self.assertEqual(page.name, name)
            self.assertTrue(page.keys(), name)

    def test_home_without_a_phone(self):
        texts = [w.get("s") for w in self.d.ui_build(self.ui).widgets if w["t"] == "text"]
        self.assertNotIn("Phone not answering", texts)  # none set up: nothing said about it
        self.store["phone.json"] = {"dav": {"pass": "x"}}
        page = self.d.ui_build(self.ui)
        texts = [w.get("s") for w in page.widgets if w["t"] == "text"]
        self.assertIn("Phone not answering", texts)
        self.assertIn("nothing downloading", texts)

    def test_cards_open_pages_and_actions(self):
        self.ui["page"] = "music"
        page = self.d.ui_build(self.ui)
        self.d.ui_event(self.ui, Win(), page, ("click", "dj"))
        self.assertEqual((self.ui["page"], self.ui["stack"]), ("dj", ["music"]))
        page = self.d.ui_build(self.ui)
        self.assertEqual(page.place, "music")
        win = Win()
        self.d.ui_event(self.ui, win, page, ("click", "order"))
        self.assertEqual(self.ran, ["dj_order"])
        self.assertEqual(win.hidden, 1)

    def test_side_bar_resets_the_way_back(self):
        self.ui["stack"] = ["music"]
        self.d.ui_go(self.ui, "library", top=True)
        self.assertEqual((self.ui["page"], self.ui["stack"]), ("library", []))

    def test_downloads_filter_and_rd_lists(self):
        self.ui["page"] = "downloads"
        page = self.d.ui_build(self.ui)
        self.d.ui_event(self.ui, Win(), page, ("click", "f:failed"))
        self.assertEqual(self.ui["dl"]["shown"], "failed")
        self.d.ui_event(self.ui, Win(), page, ("click", "b:rd"))
        self.assertEqual(self.ui["page"], "rd_lists")

    def test_search_ticks_and_sort(self):
        self.ui["page"] = "search"
        page = self.d.ui_build(self.ui)
        self.d.ui_event(self.ui, Win(), page, ("click", "cat:tutorials"))
        self.assertEqual(self.ui["search"]["cats"], ["tutorials"])
        self.assertEqual(self.ui["search"]["source"], "both")
        self.d.ui_event(self.ui, Win(), page, ("click", "sort:newest"))
        self.assertEqual(self.ui["search"]["sort"], "newest")
        st = self.ui["search"]
        st["results"] = [{"kind": "yt", "key": "y:1", "title": "A", "meta": "", "seeders": 0, "size": 0, "added": 0,
                          "views": 0, "raw": {}}]
        page = self.d.ui_build(self.ui)
        self.d.ui_event(self.ui, Win(), page, ("click", "res:0"))
        self.assertIn("y:1", st["ticked"])
        page = self.d.ui_build(self.ui)
        self.assertIn("[B]Download the 1 ticked[/B]", [w.get("s") for w in page.widgets])

    def test_recent_moves(self):
        d = self.d
        d.record_recent([{"kind": "TV", "target": "D:\\TV\\Show\\Season 01\\Show S01E02.mkv"},
                         {"kind": "MUSIC", "target": "D:\\Music\\Artist\\Album\\01 - a.mp3"},
                         {"kind": "MUSIC", "target": "D:\\Music\\Artist\\Album\\02 - b.mp3"}], "D:\\")
        data = d.ui_home_data(None, [], False)
        self.assertEqual([n for n, _ in data["new"]], ["Artist - Album", "Show S01E02"])
        self.assertTrue(data["new"][0][1].startswith("Music"))
        self.assertIn("files", data["last"])


    def test_drive_letter_for_the_side_bar(self):
        d = self.d
        self.assertEqual(d.native_drive("win-lib://removable/D:\\"), "D:\\")
        self.assertEqual(d.native_drive("win-lib://removable/e:\\Music\\"), "E:\\")
        self.assertEqual(d.native_drive("G:/TV"), "G:\\")
        self.assertEqual(d.native_drive("dav://kodi@PHONE:8080/x/"), "")

    def test_side_bar_never_asks_for_free_space(self):
        """2.0.10: the Xbox refuses it every way, so the side bar doesn't show or ask for it."""
        d, calls = self.d, []
        self.store["last_settings.json"] = {"dest": "win-lib://removable/D:\\"}
        d.drive_space = lambda dest: calls.append(dest) or {"free": "1 TB free", "used": 0.5}
        self.assertEqual(d.ui_status()["free"], "")
        self.assertEqual(calls, [])

    def test_paging_puts_the_cursor_on_the_new_page(self):
        import shell
        rows = [{"name": "n%d" % i, "tag": "PHONE", "frac": 0.1} for i in range(20)]
        page = shell.downloads_page({}, rows=rows)
        self.ui["dl"] = {"offset": 0}
        self.d.ui_scroll(self.ui, page, ("scroll", "row:5", 6))
        self.assertEqual((self.ui["dl"]["offset"], self.ui["focus"]["downloads"]), (6, "row:0"))
        self.d.ui_scroll(self.ui, page, ("scroll", "row:0", -6))
        self.assertEqual((self.ui["dl"]["offset"], self.ui["focus"]["downloads"]), (0, "row:5"))


    def drive(self, presses, start="downloads", jobs=20):
        """Runs the real ui_main loop with a controller: each press reaches the add-on (onAction) and Kodi
        moves the focus along the buttons' navigation, as on the Xbox. Returns [(press, focus after)]."""
        import shell
        from test_shell import fake_kodi
        gui, _ = fake_kodi()
        xg = sys.modules["xbmcgui"]
        for k in ("WindowDialog", "ControlImage", "ControlLabel", "ControlButton"):
            setattr(xg, k, getattr(gui, k))
        d = self.d
        d.ui_fetcher = lambda ui: None
        entries = [("phone", {"id": "g%d" % n, "name": "Download %02d.mkv" % n, "kind": "Real-Debrid",
                              "state": "active", "size": 10 ** 9, "pct": 10.0, "speed": 1000}) for n in range(jobs)]
        d.UI_STATE.clear()
        clicked, trail = [], []
        d.ui_downloads_button = lambda ui, what: clicked.append(what)
        orig = d.ui_main.__globals__.get("UI_STATE")
        script = list(presses)
        nav_of = {3: 0, 4: 1, 1: 2, 2: 3}

        class Driver(shell.Window):
            def wait(self, seconds=0):
                ui = UI_STATE_ref()
                if ui is not None and not ui.get("entries"):
                    ui.update(entries=entries, phone_ok=True, fetched=1)
                    return ("tick",)
                if self.events:
                    return self.events.pop(0)
                if not script:
                    return ("quit",)
                aid = script.pop(0)
                key = self.focused()
                self._action(aid)
                if aid in nav_of:
                    self.win.setFocus(self.controls[key].nav[nav_of[aid]])
                elif aid == 7:
                    self._click(self.controls[key].getId())
                trail.append((aid, self.focused()))
                return self.events.pop(0) if self.events else ("tick",)

        UI_STATE_ref = lambda: orig.get("ui")
        real = shell.Window
        shell.Window = Driver
        sys.modules["xbmc"].executebuiltin = getattr(sys.modules["xbmc"], "executebuiltin", lambda *a: None)
        try:
            d.ui_main(start)
        finally:
            shell.Window = real
        return trail, clicked, orig.get("ui")

    def test_controller_reaches_move_finished_through_a_long_list(self):
        trail, clicked, ui = self.drive([4] * 30)  # hold Down
        keys = [k for _, k in trail]
        n = keys.index("b:pause") + 1  # the buttons, under the last page
        self.assertLessEqual(n, 24, keys[:n])  # 20 downloads: pages of 6 (was: never, the scroll pulled it back)
        self.assertEqual(ui["dl"]["offset"], 14)  # on the last page
        trail, clicked, ui = self.drive([4] * n + [2, 2, 7])  # then Right, Right, A
        self.assertEqual(trail[-1][1], "b:move")
        self.assertEqual(clicked, ["move"])

    def test_page_down_key_is_quicker(self):
        trail, clicked, ui = self.drive([6, 6, 6, 6, 4])  # Page down to the end, once more to its last row, Down
        self.assertEqual(ui["dl"]["offset"], 14)
        self.assertEqual(trail[-1][1], "b:pause")

    def test_controller_right_from_a_row_reaches_the_buttons_and_up_comes_back(self):
        trail, clicked, ui = self.drive([4, 2, 2, 1, 3])
        self.assertEqual([k for _, k in trail], ["row:1", "b:pause", "b:retry", "b:pause", "row:5"])

    def test_controller_pages_back_up(self):
        trail, clicked, ui = self.drive([4] * 6 + [5] + [3] * 7)  # a page on, Page up, then Up to the top
        self.assertEqual(ui["dl"]["offset"], 0)
        self.assertEqual(trail[-1][1].split(":")[0], "f")  # back at the filters on top


if __name__ == "__main__":
    unittest.main()
