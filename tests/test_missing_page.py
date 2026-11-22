"""2.1.0 missing episodes: own sorts that stay in missing (M2), the hide switch on the page (M1), Y ticks and
one search for all the ticked (M3)."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402

ROWS = [{"q": "Beta S01E02", "aired": "2024-05-01", "meta": ""}, {"q": "Alpha S02E01", "aired": "", "meta": ""},
        {"q": "Alpha S01E09", "aired": "2023-01-01", "meta": ""}]


class MissingPage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.store = {}
        self.d.load_cache = lambda p: dict(self.store.get(p, {}))
        self.d.save_cache = lambda p, c, verify=True: self.store.__setitem__(p, dict(c)) or True
        self.ui = {"search": {"missing": [dict(r) for r in ROWS], "offset": 0, "sort": "best", "ticked": {},
                              "query": "", "cats": ["tv"]}, "entries": [], "focus": {}}

    def test_whole_seasons_listed_last_by_default(self):
        rows = self.d.missing_rows({"shows": [{"title": "Alpha", "missing": [{"season": 2, "episode": 3}],
                                               "seasons_not_in_library": [0, 1, 4]}]})
        self.assertEqual([r["q"] for r in rows], ["Alpha S02E03", "Alpha S01", "Alpha S04"])  # no specials
        rows.insert(0, {"q": "Zed S01E01", "aired": "2020-01-01"})
        self.assertEqual([r["q"] for r in self.d.missing_sorted(rows, "singles")],
                         ["Alpha S02E03", "Zed S01E01", "Alpha S01", "Alpha S04"])
        self.assertEqual(self.d.missing_sorted(rows, "newest")[0]["q"], "Zed S01E01")
        page = self.d.ui_search_page(dict(self.ui, search=dict(self.ui["search"], missing=rows)), {})
        on = [w for w in page.widgets if w.get("key") == "sort:singles"][0]
        self.assertIn("[B]", on.get("label", "") + str(on))

    def test_sorts(self):
        q = lambda how: [r["q"] for r in self.d.missing_sorted(ROWS, how)]
        self.assertEqual(q("show"), ["Alpha S01E09", "Alpha S02E01", "Beta S01E02"])
        self.assertEqual(q("newest"), ["Beta S01E02", "Alpha S01E09", "Alpha S02E01"])
        self.assertEqual(q("oldest"), ["Alpha S01E09", "Beta S01E02", "Alpha S02E01"])

    def test_a_missing_sort_stays_in_missing(self):
        self.d.ui_search_event(self.ui, None, ("click", "sort:newest"))
        st = self.ui["search"]
        self.assertIsNotNone(st["missing"])
        self.assertEqual(st["miss_sort"], "newest")
        self.d.ui_search_event(self.ui, None, ("click", "sort:best"))  # a search sort still leaves it
        self.assertIsNone(st["missing"])

    def test_down_moves_through_a_long_list(self):
        """2.1.1: the page builder put the offset back to 0 (it measured the search results, none)."""
        st = self.ui["search"]
        st["missing"] = [{"q": "Show S01E%02d" % i, "aired": "", "meta": ""} for i in range(1, 21)]
        page = self.d.ui_search_page(self.ui, {})
        self.assertTrue(page.scroll["more_down"])
        for want in (1, 2, 3):
            self.d.ui_scroll(self.ui, page, ("scroll", "miss:5", 1))
            page = self.d.ui_search_page(self.ui, {})
            self.assertEqual(st["offset"], want)
        self.d.ui_scroll(self.ui, page, ("scroll", "miss:5", 100))
        page = self.d.ui_search_page(self.ui, {})
        self.assertEqual(st["offset"], 14)  # stops at the last six
        self.assertFalse(page.scroll["more_down"])

    def test_down_on_the_last_rows_search_button_pages_too(self):
        import shell
        st = self.ui["search"]
        st["missing"] = [{"q": "Show S01E%02d" % i, "aired": "", "meta": ""} for i in range(1, 21)]
        nav = shell.navigation(self.d.ui_search_page(self.ui, {}))
        self.assertEqual(nav["miss:5"][1], "miss:5")
        self.assertEqual(nav["miss:5:go"][1], "miss:5:go")

    def test_hints_clear_of_the_buttons(self):
        st = self.ui["search"]
        st["missing"] = [{"q": "Show S01E%02d" % i, "aired": "", "meta": ""} for i in range(1, 21)]
        page = self.d.ui_search_page(self.ui, {})
        btns = [w for w in page.widgets if w.get("t") == "btn" and w["y"] >= 640]
        hints = [w for w in page.widgets if w.get("key", "").startswith("hint:")]
        for h in hints:
            for b in btns:
                over = h["x"] < b["x"] + b["w"] and b["x"] < h["x"] + h["w"] and \
                    h["y"] < b["y"] + b["h"] and b["y"] < h["y"] + h["h"]
                self.assertFalse(over, (h["key"], b["key"]))
            self.assertLessEqual(h["x"] + h["w"], 1280)

    def test_hide_switch_on_the_page(self):
        self.d.ui_search_event(self.ui, None, ("click", "mhide"))
        self.assertTrue(self.store[self.d.data_file(self.d.UI_FILE)]["miss_hide_dl"])
        self.d.ui_search_event(self.ui, None, ("click", "mhide"))
        self.assertFalse(self.store[self.d.data_file(self.d.UI_FILE)]["miss_hide_dl"])

    def test_tick_two_and_search_them_all(self):
        st = self.ui["search"]
        st["missing_shown"] = self.d.missing_sorted(ROWS, "show")
        self.d.ui_search_event(self.ui, None, ("y", "miss:0"))
        self.d.ui_search_event(self.ui, None, ("y", "miss:2"))
        self.d.ui_search_event(self.ui, None, ("y", "miss:2"))  # again: unticked
        self.d.ui_search_event(self.ui, None, ("y", "miss:1"))
        self.assertEqual(st["miss_ticked"], ["Alpha S01E09", "Alpha S02E01"])
        asked = []
        self.d.ui_phone = lambda ui: None

        def run(s, phone, more):
            asked.append(s["query"])
            s["results"] = [{"key": s["query"], "title": s["query"]}]
        self.d._ui_search_run = run
        import threading
        real = threading.Thread

        class Now(object):  # run the background search at once
            def __init__(self, target=None, args=()):
                self.t, self.a, self.daemon = target, args, False

            def start(self):
                self.t(*self.a)
        threading.Thread = Now
        try:
            self.d.ui_search_event(self.ui, None, ("click", "mt:search"))
        finally:
            threading.Thread = real
        self.assertEqual(asked, ["Alpha S01E09", "Alpha S02E01"])
        self.assertEqual([r["key"] for r in st["results"]], asked)
        self.assertIsNone(st["missing"])
        self.assertEqual(st["busy"], "")



class DamagedArchive(unittest.TestCase):
    """2.1.0 (D8): an archive the phone can't open stops being tried and shows as Failed."""
    def test_marked_failed(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        d = load_default(os.path.join(tmp, "data"))
        jobs = [{"id": "z", "kind": "Torrents", "folder": "Zeds Dead", "name": "x.rar", "state": "complete"},
                {"id": "ok", "kind": "Torrents", "name": "Fine", "state": "complete"}]
        out = d.mark_bad_archives(jobs, {"Torrents/Zeds Dead": "bad header"})
        self.assertEqual([j["state"] for j in out], ["error", "complete"])
        self.assertIn("can't be opened", out[0]["error"])
        import dlview
        self.assertIn("remove_delete", [a for a, _ in dlview.actions(("phone", out[0]))])


class DefaultClient(unittest.TestCase):
    """2.1.0 (D9): the way torrents were sent from Search, said "Every time" once, is used without asking."""
    def test_asked_once_then_used(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        d = load_default(os.path.join(tmp, "data"))
        store = {}
        d.load_cache = lambda p: dict(store.get(p, {}))
        d.save_cache = lambda p, c, verify=True: store.__setitem__(p, dict(c)) or True
        d.toast = lambda *a, **k: None
        d.tor_targets = lambda: [("BiglyBT", {"id": "bt1", "name": "BiglyBT"})]
        d.rd_client = lambda: type("R", (), {"signed_in": lambda self: True})()
        sent = []
        d.rd_send = lambda dlg, t, where, fallback=None, fallback_name=None: sent.append((where, fallback))
        d.tor_send = lambda dlg, c, t: sent.append(("client", c["id"]))

        class Dlg(object):
            def __init__(self):
                self.asked = 0

            def select(self, h, opts):
                self.asked += 1
                return 1  # "Real-Debrid first, and what it can't get goes to BiglyBT"

            def yesno(self, *a, **k):
                return True
        dlg = Dlg()
        h = [{"magnet": "magnet:?x", "title": "t"}]
        d.send_search_results(dlg, h)
        d.send_search_results(dlg, h)
        self.assertEqual(dlg.asked, 1)
        self.assertEqual(sent, [("xbox", "bt1"), ("xbox", "bt1")])

if __name__ == "__main__":
    unittest.main()


class Tickets221(unittest.TestCase):
    """2.2.1: It's Always Sunny downloading shows as downloading, searches without "It's", several searches kept
    together, finished shows skipped."""
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.store = {}
        self.d.load_cache = lambda p: dict(self.store.get(p, {}))
        self.d.save_cache = lambda p, c, verify=True: self.store.__setitem__(p, dict(c)) or True

    def test_apostrophe_doesnt_hide_a_download(self):
        rows = [{"q": "It's Always Sunny in Philadelphia S10E01"}, {"q": "It's Always Sunny in Philadelphia S11"},
                {"q": "It's Always Sunny in Philadelphia S10E02"}]
        got = self.d.missing_downloading(rows, ["Its.Always.Sunny.in.Philadelphia.S10E01.720p.HDTV.x264",
                                               "Its Always Sunny in Philadelphia Season 11 Complete"])
        self.assertEqual(got, {"It's Always Sunny in Philadelphia S10E01", "It's Always Sunny in Philadelphia S11"})
        ui = {"search": {"missing": rows, "offset": 0, "sort": "best", "ticked": {}, "query": "", "cats": ["tv"]},
              "entries": [("phone", {"name": "Its.Always.Sunny.in.Philadelphia.S10E01.720p"})], "focus": {}}
        page = self.d.ui_search_page(ui, {})
        labels = [w.get("s") for w in page.widgets if w.get("key") == "miss:0:dl:s"]  # 2.2.2: a green label
        self.assertTrue(labels and "DOWNLOADING" in labels[0], labels)

    def test_search_words(self):
        import searchview
        self.assertEqual(searchview.search_words("It's Always Sunny in Philadelphia S10E01"),
                         "Always Sunny in Philadelphia S10E01")
        self.assertEqual(searchview.search_words("Grey's Anatomy S01E01"), "Greys Anatomy S01E01")
        self.assertEqual(searchview.search_words('"It\'s Always Sunny"'), "It's Always Sunny")

    def test_finished_shows_skipped_after_asking_once(self):
        self.store[self.d.data_file("missing_episodes.json")] = {"shows": [
            {"title": "Done Show", "status": "Ended", "missing": [], "seasons_not_in_library": []},
            {"title": "Running", "status": "Running", "missing": [], "seasons_not_in_library": []},
            {"title": "Gappy", "status": "Ended", "missing": [{"season": 1, "episode": 2}]}]}
        asked = []

        class Dlg(object):
            def yesno(self, *a, **k):
                asked.append(a)
                return False
        self.assertEqual(list(self.d.missing_skip_finished(Dlg())), ["Done Show"])
        self.assertEqual(list(self.d.missing_skip_finished(Dlg())), ["Done Show"])
        self.assertEqual(len(asked), 1)
        self.d.miss_finished_toggle(None)
        self.assertEqual(self.d.missing_skip_finished(Dlg()), {})

    def test_find_missing_keeps_a_skipped_show(self):
        import missing
        for name in ("library_shows", "owned_episodes"):
            self.addCleanup(setattr, missing, name, getattr(missing, name))
        missing.library_shows = lambda: [{"title": "Done Show", "tvshowid": 1}]
        missing.owned_episodes = lambda i: (_ for _ in ()).throw(AssertionError("looked up"))
        entry = {"title": "Done Show", "tvmaze": "", "seasons": [1], "status": "Ended", "year": 2000, "ids": {},
                 "missing": [], "seasons_not_in_library": []}
        text, data = missing.find_missing(skip={"Done Show": entry})
        self.assertEqual(data["shows"][0]["title"], "Done Show")
