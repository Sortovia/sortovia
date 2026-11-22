"""2.2.0 (ticket wwhe): Discover on the search page: popular, top rated and new shows and movies from TMDb,
by genre, each ready to search for."""
import os
import shutil
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402
import discover  # noqa: E402

TV = [{"id": 1, "name": "Severance", "first_air_date": "2022-02-18", "genre_ids": [18, 10765], "vote_average": 8.4,
       "overview": "Office workers."}, {"id": 2, "name": "Shogun", "first_air_date": "2024-02-27", "genre_ids": [18]}]
MOVIES = [{"id": 9, "title": "Dune: Part Two", "release_date": "2024-02-27", "genre_ids": [878], "vote_average": 8.2}]


class FakeTMDb(object):
    def __init__(self):
        self.asked = []

    def get(self, path, **p):
        self.asked.append((path, p))
        return {"results": TV if path.endswith("/tv") else MOVIES}


class Lists(unittest.TestCase):
    def test_kinds_follow_the_ticked_categories_and_the_genre(self):
        self.assertEqual(discover.kinds_for(["tv"]), ["tv"])
        self.assertEqual(discover.kinds_for(["movies"]), ["movie"])
        self.assertEqual(discover.kinds_for(["music"]), ["tv", "movie"])  # neither: both
        self.assertEqual(discover.kinds_for([], "Horror"), ["movie"])  # TMDb has no Horror for TV
        self.assertEqual(discover.kinds_for(["tv"], "Horror"), [])

    def test_queries(self):
        path, p = discover.params("movie", "top", "Science Fiction")
        self.assertEqual((path, p["with_genres"], p["sort_by"], p["vote_count.gte"]),
                         ("/discover/movie", 878, "vote_average.desc", 1000))
        path, p = discover.params("tv", "new", "Science Fiction", today=1794950000)
        self.assertEqual((path, p["with_genres"], p["sort_by"]), ("/discover/tv", 10765, "popularity.desc"))
        self.assertIn("first_air_date.gte", p)
        self.assertEqual(p["first_air_date.lte"], "2026-11-17")

    def test_rows_alternate_and_mark_the_library(self):
        rows = discover.fetch(FakeTMDb(), [], "popular", have={"severance"})
        self.assertEqual([r["q"] for r in rows], ["Severance", "Dune: Part Two 2024", "Shogun"])
        self.assertTrue(rows[0]["have"])
        self.assertTrue(rows[0]["meta"].startswith("In your library"))
        self.assertIn("Sci-Fi & Fantasy", rows[0]["meta"])
        self.assertIn("8.4/10", rows[0]["meta"])
        self.assertEqual(len(discover.merge(rows, rows[:1] + [dict(rows[0], id=77)])), 4)


class Page(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.store = {}
        self.d.load_cache = lambda p: dict(self.store.get(p, {}))
        self.d.save_cache = lambda p, c, verify=True: self.store.__setitem__(p, dict(c)) or True
        self.d.library_title_keys = lambda: set()
        self.tm = FakeTMDb()
        import whereto
        self.addCleanup(setattr, whereto, "TMDb", whereto.TMDb)
        whereto.TMDb = lambda key: self.tm
        self.ui = {"search": {"missing": None, "offset": 0, "sort": "best", "ticked": {}, "query": "",
                              "cats": ["tv", "movies"]}, "entries": [], "focus": {}}
        real = threading.Thread
        self.addCleanup(setattr, threading, "Thread", real)

        class Now(object):
            def __init__(self, target=None, args=()):
                self.t, self.a, self.daemon = target, args, False

            def start(self):
                self.t(*self.a)
        threading.Thread = Now

    def open(self):
        st = self.ui["search"]
        st["discover"] = {"list": "popular", "genre": "", "rows": [], "key": "k"}
        self.d.discover_load(self.ui, st)
        return st

    def test_lists_rows_with_search_buttons(self):
        st = self.open()
        self.assertEqual(len(st["discover"]["rows"]), 3)  # two pages asked, the same rows merged once
        self.assertEqual(len(self.tm.asked), 4)
        page = self.d.ui_search_page(self.ui, {})
        keys = [w.get("key") for w in page.widgets]
        for k in ("disc:0", "disc:0:go", "dt:search", "dt:more", "dl:popular", "dl:top", "dl:new", "dgenre",
                  "discover", "missing"):
            self.assertIn(k, keys)
        self.assertIn("Popular shows and movies", self.d.discover_summary(st))

    def test_a_row_searches_its_kind_and_back_returns(self):
        st = self.open()
        started = []
        self.d.ui_search_start = lambda ui, more=False: started.append(ui["search"]["query"])
        self.d.ui_search_event(self.ui, None, ("click", "disc:1:go"))
        self.assertEqual(started, ["Dune: Part Two 2024"])
        self.assertEqual(st["cats"], ["movies"])
        self.assertIsNone(st["discover"])
        self.assertIsNotNone(st["disc_saved"])

    def test_ticks_search_each_with_its_own_category(self):
        st = self.open()
        self.d.ui_search_event(self.ui, None, ("y", "disc:0"))
        self.d.ui_search_event(self.ui, None, ("y", "disc:1"))
        asked = []
        self.d.ui_phone = lambda ui: None

        def run(s, phone, more):
            asked.append((s["query"], s["cats"]))
            s["results"] = [{"key": s["query"], "title": s["query"]}]
        self.d._ui_search_run = run
        self.d.ui_search_event(self.ui, None, ("click", "dt:search"))
        self.assertEqual(asked, [("Severance", ["tv"]), ("Dune: Part Two 2024", ["movies"])])
        self.assertEqual(len(st["results"]), 2)

    def test_list_and_category_reload(self):
        st = self.open()
        self.tm.asked[:] = []
        self.d.ui_search_event(self.ui, None, ("click", "dl:top"))
        self.assertEqual(st["discover"]["list"], "top")
        self.assertTrue(all(p["sort_by"] == "vote_average.desc" for _, p in self.tm.asked))
        self.tm.asked[:] = []
        self.d.ui_search_event(self.ui, None, ("click", "cat:movies"))  # unticked: shows only
        self.assertTrue(all(path == "/discover/tv" for path, _ in self.tm.asked))

    def test_long_list_scrolls(self):
        st = self.open()
        st["discover"]["rows"] = [dict(TV[0], q="T%d" % i, meta="", kind="tv", id=i) for i in range(30)]
        st["offset"] = 12
        page = self.d.ui_search_page(self.ui, {})
        self.assertEqual(st["offset"], 12)
        self.assertTrue(page.scroll["more_down"])


if __name__ == "__main__":
    unittest.main()
