"""2.2.2 tickets: caught-up shows wait for their next episode, 0-seed results hidden, the green Downloading
label, Searching... over the results, the D-pad hint pictures, buttons under a dialog can't take the cursor."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402
import shell  # noqa: E402


def show(title, **kw):
    s = {"title": title, "status": "Running", "missing": [], "seasons_not_in_library": [], "checked": "2026-11-10",
         "next_air": "", "have_n": 10}
    s.update(kw)
    return s


class Tickets222(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.store = {}
        self.d.load_cache = lambda p: dict(self.store.get(p, {}))
        self.d.save_cache = lambda p, c, verify=True: self.store.__setitem__(p, dict(c)) or True
        self.sets = {}
        self.d.setting_on = lambda k, d=True: self.sets.get(k, d)

    def test_caught_up_shows_wait_for_the_next_episode(self):
        data = {"shows": [show("Soon", next_air="2026-11-25"), show("Aired", next_air="2026-11-17"),
                          show("NoDate", checked="2026-11-15"), show("OldNoDate", checked="2026-11-01"), show("Gap", missing=[{}]),
                          show("Ended", status="Ended"), show("Seasons", seasons_not_in_library=[3])]}
        self.assertEqual(sorted(self.d.caught_up_shows(data, today="2026-11-18")), ["NoDate", "Soon"])

    def test_a_skipped_show_is_looked_up_when_its_episodes_change(self):
        import missing
        for name in ("library_shows", "owned_episodes", "tvmaze_show", "aired_episodes"):
            self.addCleanup(setattr, missing, name, getattr(missing, name))
        missing.library_shows = lambda: [{"title": "A", "tvshowid": 1}]
        missing.owned_episodes = lambda i: set([(1, 1), (1, 2)])
        looked = []
        missing.tvmaze_show = lambda s: looked.append(1) or {"id": 5, "status": "Running"}
        missing.aired_episodes = lambda i, t: {(1, 1): ("", "2020"), (1, 2): ("", "2020")}
        _, data = missing.find_missing(skip={"A": show("A", have_n=2)})
        self.assertEqual((looked, data["shows"][0].get("skipped")), ([], True))
        _, data = missing.find_missing(skip={"A": show("A", have_n=3)})  # one deleted: looked up again
        self.assertEqual(looked, [1])
        self.assertEqual(data["shows"][0]["have_n"], 2)

    def test_next_air_date_saved(self):
        import missing
        self.addCleanup(setattr, missing, "_get", missing._get)
        missing._get = lambda url: [{"season": 1, "number": 1, "airdate": "2020-01-01"},
                                    {"season": 1, "number": 2, "airdate": "2099-02-01"},
                                    {"season": 1, "number": 3, "airdate": "2099-01-01"}]
        self.assertEqual(list(missing.aired_episodes(7, "2026-11-18")), [(1, 1)])
        self.assertEqual(missing.NEXT[7], "2099-01-01")

    def results_ui(self):
        res = [{"kind": "tor", "key": "a", "title": "Live", "meta": "", "seeders": 4, "size": 1, "added": 0},
               {"kind": "tor", "key": "b", "title": "Dead", "meta": "", "seeders": 0, "size": 1, "added": 0},
               {"kind": "yt", "key": "c", "title": "Video", "meta": "", "seeders": 0, "size": 0, "added": 0}]
        return {"search": {"results": res, "offset": 0, "sort": "best", "ticked": {}, "query": "x", "cats": ["tv"],
                           "missing": None}, "entries": [], "focus": {}}

    def test_zero_seed_results_hidden_unless_switched_off(self):
        ui = self.results_ui()
        self.d.ui_search_page(ui, {})
        self.assertEqual([r["title"] for r in ui["search"]["shown"]], ["Live", "Video"])
        self.sets["hide_dead"] = False
        self.d.ui_search_page(ui, {})
        self.assertEqual(len(ui["search"]["shown"]), 3)

    def test_searching_goes_above_the_results(self):
        rows = [{"title": "Show S01E02", "meta": "For Show S01E02", "tag": "TORRENT"}]
        page = shell.search_page({}, results=rows, busy="Searching for 3 episodes...")
        keys = dict((w["key"], w) for w in page.widgets)
        self.assertNotIn("empty", keys)
        self.assertIn("Searching", keys["summary"]["s"])

    def test_downloading_is_a_green_label(self):
        page = shell.search_page({}, missing=[{"q": "Show S01E01", "meta": "Pilot", "downloading": True}])
        keys = dict((w["key"], w) for w in page.widgets)
        self.assertIn("DOWNLOADING", keys["miss:0:dl:s"]["s"])
        self.assertGreater(keys["miss:0:meta"]["x"], keys["miss:0:dl:box"]["x"] + keys["miss:0:dl:box"]["w"])

    def test_dpad_hints_are_bigger(self):
        out = dict((w["key"], w) for w in shell.hints([("a", "Open"), ("b", "Back")]))
        self.assertEqual(out["hint:a"]["w"], 22)
        self.assertEqual(out["hint:ls"]["w"], 30)

    def test_rd_toast_says_how_many(self):
        src = open(os.path.join(HERE, "..", "addon", "script.kodisorter", "default.py")).read()
        self.assertIn('"Sent %d to Real-Debrid', src)


class FakeControl(object):
    def __init__(self):
        self.enabled = True

    def setEnabled(self, on):
        self.enabled = on


class LayerDisables(unittest.TestCase):
    def test_buttons_under_a_dialog_are_switched_off_and_back_on(self):
        w = shell.Window.__new__(shell.Window)
        page = shell.home_page({}, banner=[("update", "Sortovia 9 is ready")])
        w.page = page
        w.controls = dict((k, FakeControl()) for k in page.keys())
        w.ids, w.nav, w.below, w.events = {}, {}, [], []
        w.focused = lambda: "banner:update"
        w.shown = False
        under = w.controls
        w.push()
        self.assertFalse(any(c.enabled for c in under.values()))
        w.pop()
        self.assertTrue(all(c.enabled for c in under.values()))


if __name__ == "__main__":
    unittest.main()
