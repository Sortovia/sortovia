"""The 2.0 window: every page builds, every picture it asks for exists, every button can be reached with the
D-pad (and the side bar from every page), the window updates a page in place and turns keys into events."""
import os
import sys
import types
import unittest

HERE = os.path.dirname(__file__)
ADDON = os.path.join(HERE, "..", "addon", "script.kodisorter")
sys.path.insert(0, ADDON)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import shell  # noqa: E402
import ui_pages  # noqa: E402
import ui_samples  # noqa: E402

MEDIA = os.path.join(ADDON, "resources", "media", "ui")


class Pages(unittest.TestCase):
    def test_every_picture_exists(self):
        missing = set()
        for name, page in ui_samples.all_pages():
            for w in page.widgets:
                for src in (w.get("src"), w.get("on"), w.get("off")):
                    if src and not os.path.exists(os.path.join(MEDIA, src)):
                        missing.add((name, src))
        self.assertEqual(missing, set(), "run tools/make_ui_images.py")

    def test_pictures_dont_depend_on_live_numbers(self):
        """Bars at any amount, counts of any length and either Pause label use pictures that exist (2.0.6: the
        fill of a part-way bar had no picture, so it didn't show on the Xbox)."""
        import random
        rnd = random.Random(4)
        missing = set()
        for _ in range(40):
            rows = [{"name": "n", "tag": "PHONE", "frac": rnd.random()} for _ in range(6)]
            status = dict(ui_samples.STATUS, used=rnd.random())
            filters = [(k, l, rnd.randint(0, 9999)) for k, l in __import__("dlview").FILTERS]
            pause = rnd.choice(["Pause all", "Resume all"])
            page = shell.downloads_page(status, rows=rows, filters=filters, shown=rnd.choice(filters)[0],
                                        buttons=[("pause", pause)] + list(ui_samples.DOWNLOADS["buttons"][1:]))
            for w in page.widgets:
                for src in (w.get("src"), w.get("on"), w.get("off")):
                    if src and not os.path.exists(os.path.join(MEDIA, src)):
                        missing.add(src)
        self.assertEqual(missing, set())

    def test_keys_are_unique(self):
        for name, page in ui_samples.all_pages():
            keys = [w["key"] for w in page.widgets]
            self.assertEqual(len(keys), len(set(keys)), name)

    def test_everything_inside_the_screen(self):
        for name, page in ui_samples.all_pages():
            for w in page.widgets:
                self.assertTrue(0 <= w["x"] and w["x"] + w["w"] <= shell.W and 0 <= w["y"] and
                                w["y"] + w["h"] <= shell.H, (name, w["key"]))

    def test_every_button_reachable_and_side_bar_both_ways(self):
        for name, page in ui_samples.all_pages():
            nav = shell.navigation(page)
            buttons = set(page.keys())
            seen, todo = set(), [page.focus]
            while todo:
                k = todo.pop()
                if k in seen:
                    continue
                seen.add(k)
                todo += [n for n in nav.get(k, ()) if n in buttons]
            self.assertEqual(buttons - seen, set(), name)
            if not any(k.startswith("nav:") for k in buttons):
                continue  # 2.0.10: a dialog page (message, pick list) has no side bar
            # 2.0.8: Left from a row's first button goes to the side bar place level with it, Right from the
            # side bar to the page button level with it, Left in the side bar to the top row
            mid = dict((w["key"], w["y"] + w["h"] / 2.0) for w in page.widgets if w["t"] == "btn")
            side = [k for k in nav if k.startswith("nav:")]
            firsts = [r[0] for r in page.rows if r]
            for f in firsts:
                left = nav[f][2]
                self.assertTrue(left.startswith("nav:"), (name, f))
                self.assertEqual(abs(mid[left] - mid[f]), min(abs(mid[s] - mid[f]) for s in side), (name, f))
            for s in side:
                self.assertEqual(nav[s][2], firsts[0], name)
                self.assertIn(nav[s][3], firsts, name)

    def test_right_at_a_row_end_goes_to_the_bottom_row(self):
        for name, page in ui_samples.all_pages():
            nav = shell.navigation(page)
            rows = [r for r in page.rows if r]
            for r in rows[:-1]:
                right = nav[r[-1]][3]
                self.assertTrue(right in rows[-1] or right in page.jump.values(), (name, r[-1], right))

    def test_at_most_eight_cards_per_group(self):
        for g in ui_samples.GROUPS:
            self.assertLessEqual(len(ui_pages.cards(g, ui_samples.CTX)[2]), 8, g)

    def test_sub_pages_light_their_group(self):
        self.assertEqual(ui_pages.side_place("dj"), "music")
        self.assertEqual(ui_pages.side_place("maintenance"), "library")
        self.assertEqual(ui_pages.side_place("rd_lists"), "downloads")
        self.assertEqual(ui_pages.side_place("music"), "music")

    def test_targets_are_pages_or_actions(self):
        for g in ui_samples.GROUPS:
            for key, target in ui_pages.cards(g, ui_samples.CTX)[3].items():
                kind, _, what = target.partition(":")
                self.assertIn(kind, ("page", "act", "toggle"), (g, key))
                if kind == "page":
                    self.assertIsNotNone(ui_pages.menu(what, ui_samples.CTX), what)

    def test_shown_only_sometimes(self):
        names = lambda g, ctx: [k for k, *_ in ui_pages.menu(g, ctx)[2]]  # noqa: E731
        self.assertNotIn("resume", names("transfer", {}))
        self.assertIn("resume", names("transfer", {"resume": "from x"}))
        self.assertNotIn("drive_letter", names("maintenance", {}))
        self.assertIn("drive_letter", names("maintenance", {"xbox": True}))
        self.assertNotIn("dev", names("settings", {}))

    def test_bar_never_wider_than_its_track(self):
        for frac in (-1, 0, 0.004, 0.5, 1, 7):
            parts = shell.bar("b", 0, 0, 200, 6, frac)
            self.assertTrue(all(p["w"] <= 200 for p in parts))
        self.assertEqual(len(shell.bar("b", 0, 0, 200, 6, 0)), 2)  # 2.2.7: the fill is always there

    def test_downloads_page_scrolls(self):
        rows = [{"name": "n%d" % i, "tag": "PHONE", "frac": 0.1} for i in range(10)]
        p = shell.downloads_page(ui_samples.STATUS, rows=rows, offset=0)
        self.assertTrue(p.scroll["more_down"])
        self.assertFalse(p.scroll["more_up"])
        p = shell.downloads_page(ui_samples.STATUS, rows=rows, offset=4)
        self.assertFalse(p.scroll["more_down"])
        self.assertTrue(p.scroll["more_up"])
        self.assertIn("n4", [w["s"] for w in p.widgets if w["key"] == "row:0:name"])

    def test_right_from_a_download_reaches_the_buttons(self):
        rows = [{"name": "n%d" % i, "tag": "PHONE", "frac": 0.1} for i in range(10)]
        p = shell.downloads_page(ui_samples.STATUS, rows=rows, buttons=[("move", "Move finished"), ("pause", "Pause")])
        nav = shell.navigation(p)
        self.assertEqual(nav["row:3"][3], "b:move")


class Control(object):
    n = 1000

    def __init__(self, *a, **kw):
        Control.n += 1
        self.cid, self.a, self.kw = Control.n, a, kw
        self.label = a[4] if len(a) > 4 and isinstance(a[4], str) else None
        self.width = a[2] if len(a) > 2 else None

    def getId(self):
        return self.cid

    def setNavigation(self, *a):
        self.nav = a

    def setLabel(self, s, **kw):
        self.label = s

    def setWidth(self, w):
        self.width = w

    def setImage(self, *a):
        pass

    def setColorDiffuse(self, *a):
        pass

    def setPosition(self, *a):
        pass


def fake_kodi():
    gui = types.ModuleType("xbmcgui")

    class WindowDialog(object):
        def __init__(self):
            self.added, self.focus_id, self.shows = [], None, 0

        def addControls(self, cs):
            self.added += cs

        def removeControls(self, cs):
            for c in cs:
                self.added.remove(c)

        def setFocus(self, c):
            self.focus_id = c.getId()

        def getFocusId(self):
            return self.focus_id

        def show(self):
            self.shows += 1

        def close(self):
            pass

    gui.WindowDialog = WindowDialog
    gui.ControlImage = type("ControlImage", (Control,), {})
    gui.ControlLabel = type("ControlLabel", (Control,), {})
    gui.ControlButton = type("ControlButton", (Control,), {})
    xbmc = types.ModuleType("xbmc")

    class Monitor(object):
        def waitForAbort(self, t):
            return False
    xbmc.Monitor = Monitor
    return gui, xbmc


class Action(object):
    def __init__(self, n):
        self.n = n

    def getId(self):
        return self.n


class WindowTest(unittest.TestCase):
    def setUp(self):
        saved = dict((k, sys.modules.get(k)) for k in ("xbmcgui", "xbmc"))
        self.addCleanup(lambda: [sys.modules.__setitem__(k, v) if v else sys.modules.pop(k, None)
                                 for k, v in saved.items()])
        sys.modules["xbmcgui"], sys.modules["xbmc"] = fake_kodi()
        self.w = shell.Window()

    def test_same_page_updates_in_place(self):
        page = shell.home_page(ui_samples.STATUS, **ui_samples.HOME)
        self.w.show(page)
        before = list(self.w.win.added)
        rows = [dict(r) for r in ui_samples.HOME["rows"]]
        rows[0]["frac"] = 0.9
        self.w.show(shell.home_page(ui_samples.STATUS, **dict(ui_samples.HOME, rows=rows)))
        self.assertEqual(self.w.win.added, before)  # nothing rebuilt
        self.assertEqual(self.w.controls["dl:0:pct"].label, "[B]90%[/B]")
        self.assertEqual(self.w.win.shows, 1)

    def test_a_row_whose_tag_changes_gets_a_new_label(self):
        """2.0.8: a reused row kept the old tag's colour and width (a teal, cut-off "YOUT...")."""
        self.w.show(shell.home_page(ui_samples.STATUS, **ui_samples.HOME))
        old = self.w.controls["dl:0:tag:s"]
        rows = [dict(r) for r in ui_samples.HOME["rows"]]
        rows[0]["tag"] = "YOUTUBE"
        self.w.show(shell.home_page(ui_samples.STATUS, **dict(ui_samples.HOME, rows=rows)))
        new = self.w.controls["dl:0:tag:s"]
        self.assertIsNot(new, old)
        self.assertIn(new, self.w.win.added)
        self.assertNotIn(old, self.w.win.added)
        self.assertEqual(self.w.ids[new.getId()], "dl:0:tag:s")
        self.assertEqual(self.w.win.shows, 1)

    def test_down_on_a_missing_episodes_search_button_pages_the_list(self):
        """2.0.10: Down on the last row's Search button did nothing, so the list couldn't be scrolled."""
        miss = [{"q": "Show S01E%02d" % i, "meta": "aired"} for i in range(20)]
        page = shell.search_page(ui_samples.STATUS, missing=miss)
        self.w.show(page)
        last = page.scroll["last"]
        self.w.win.setFocus(self.w.controls[last + ":go"])
        self.w._action(shell.ACT_DOWN)
        self.assertEqual(self.w.events[-1][0], "scroll")
        self.w.events[:] = []
        self.w.win.setFocus(self.w.controls["miss:0:go"])
        self.w._action(shell.ACT_UP)
        self.assertEqual(self.w.events, [])  # already at the top: nothing to page

    def test_another_page_rebuilds(self):
        self.w.show(shell.home_page(ui_samples.STATUS, **ui_samples.HOME))
        title, sub, items, _ = ui_pages.cards("music", ui_samples.CTX)
        self.w.show(shell.cards_page("music", title, sub, items, ui_samples.STATUS))
        self.assertIn("tag_edit", self.w.controls)
        self.assertNotIn("home:box", self.w.controls)
        self.assertEqual(len(self.w.win.added), len(self.w.controls))

    def test_keys_become_events(self):
        title, sub, items, _ = ui_pages.cards("music", ui_samples.CTX)
        self.w.show(shell.cards_page("music", title, sub, items, ui_samples.STATUS))
        self.w.win.onControl(self.w.controls["genres"])
        self.w.win.onAction(Action(11))
        self.w.win.onAction(Action(117))
        self.w.win.onAction(Action(92))
        got = [self.w.wait() for _ in range(4)]
        self.assertEqual([g[0] for g in got], ["click", "y", "x", "back"])
        self.assertEqual(got[0][1], "genres")

    def test_a_gone_focus_falls_back_to_the_page_start(self):
        page = shell.downloads_page(ui_samples.STATUS, rows=[{"name": "a", "tag": "PHONE", "frac": 0.1}])
        self.w.show(page, focus="row:7")
        self.assertEqual(self.w.focused(), page.focus)

    def test_scroll_at_the_last_row(self):
        rows = [{"name": "n%d" % i, "tag": "PHONE", "frac": 0.1} for i in range(10)]
        self.w.show(shell.downloads_page(ui_samples.STATUS, rows=rows), focus="row:5")
        self.w.win.onAction(Action(4))
        self.assertEqual(self.w.wait()[:3], ("scroll", "row:5", 1))  # 2.1.0: one row on (a page jumped to the top)
        self.w.win.setFocus(self.w.controls["row:2"])
        self.w.win.onAction(Action(4))  # not the last row: Kodi moves the focus itself
        self.assertEqual(self.w.wait(0.1), ("tick",))
        self.w.win.onAction(Action(6))  # Page down from anywhere
        self.assertEqual(self.w.wait()[:3], ("scroll", "row:2", 6))
        self.w.win.onAction(Action(112))  # a trigger's Scroll down too
        self.assertEqual(self.w.wait()[:3], ("scroll", "row:2", 6))

    def test_last_row_down_stays_while_more_then_reaches_the_buttons(self):
        rows = [{"name": "n%d" % i, "tag": "PHONE", "frac": 0.1} for i in range(10)]
        nav = shell.navigation(shell.downloads_page(ui_samples.STATUS, rows=rows, buttons=[("move", "Move")]))
        self.assertEqual(nav["row:5"][1], "row:5")  # paging, not the buttons (the scroll put the cursor back)
        self.assertEqual(nav["row:5"][3], "b:move")  # Right still reaches them
        nav = shell.navigation(shell.downloads_page(ui_samples.STATUS, rows=rows, offset=4, buttons=[("move", "Move")]))
        self.assertEqual(nav["row:5"][1], "b:move")  # the last page: Down goes to the buttons
        self.assertEqual(nav["row:0"][0], "row:0")  # and Up on the top row pages back


if __name__ == "__main__":
    unittest.main()
