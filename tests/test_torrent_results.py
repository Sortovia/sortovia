"""Torrent search results: sorted by seeders, leechers, date, name or size, 100 at a time with Next and
Previous, ticks kept across pages, and Search further asks the indexes for their next page."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
from test_library_folders import load_default  # noqa: E402
import torrents  # noqa: E402


def hit(i, **kw):
    h = {"title": "Show %03d" % i, "hash": "%040x" % i, "size": i * 10, "seeders": i % 7, "leechers": i % 5,
         "added": 1700000000 + i * 86400, "source": "Test", "magnet": "magnet:?xt=urn:btih:%040x" % i}
    h.update(kw)
    return h


class Sorting(unittest.TestCase):
    def test_orders(self):
        res = [hit(3), hit(1, added=0), hit(2, title="alpha")]
        t = lambda how: [h["title"] for h in torrents.sort_results(res, how)]
        self.assertEqual(t("name"), ["alpha", "Show 001", "Show 003"])
        self.assertEqual(t("date"), ["Show 003", "alpha", "Show 001"])
        self.assertEqual(t("old"), ["alpha", "Show 003", "Show 001"])  # no date: last
        self.assertEqual(t("big"), ["Show 003", "alpha", "Show 001"])
        self.assertEqual(t("seeders"), ["Show 003", "alpha", "Show 001"])

    def test_dates(self):
        for v in ("2024-05-01T10:00:00Z", "Wed, 01 May 2024 10:00:00 +0000", "1714557600", 1714557600):
            self.assertEqual(torrents.when(v), 1714557600)
        self.assertEqual(torrents.when(""), 0)
        self.assertIn("2024-05-01", torrents.result_lines(hit(1, added=1714557600))[1])

    def test_pages_asked_for(self):
        urls = []

        def get(url, body=None, headers=None):
            urls.append((url, json.loads(body.decode()) if body else None))
            return b'{"hits": [], "torrents": []}'
        torrents.search_knaben("x", "TV", get, page=2)
        torrents.search_tcsv("x", "TV", get, page=1)
        self.assertEqual(urls[0][1]["from"], 200)
        self.assertIn("page=2", urls[1][0])
        self.assertEqual(torrents.search_apibay("x", "TV", get, page=1), [])

    def test_further_keeps_what_was_found(self):
        prefs = {"off": [ix["id"] for ix in torrents.indexes({}) if ix["id"] != "knaben"]}
        page2 = json.dumps({"hits": [{"title": "New one", "hash": "%040x" % 999, "bytes": 5, "seeders": 1}]}).encode()
        res, _ = torrents.search(prefs, "Everything", "x", get=lambda *a, **k: page2, page=1, have=[hit(1)])
        self.assertEqual(sorted(h["title"] for h in res), ["New one", "Show 001"])


class Screen(unittest.TestCase):
    def setUp(self):
        self.d = load_default(tempfile.mkdtemp())
        store = {}
        self.d.load_cache = lambda path: dict(store.get(path, {}))
        self.d.save_cache = lambda path, c, verify=True: store.__setitem__(path, dict(c)) or True
        self.d.downloaded_keys = lambda: set()
        self.d.toast = lambda *a, **k: None

    def run_screen(self, answers, res):
        heads = []

        class Dlg:
            def select(self, heading, rows, **kw):
                heads.append((heading, [r.getLabel() if hasattr(r, "getLabel") else r for r in rows]))
                return answers.pop(0)

            def yesno(self, *a, **kw):
                return True

        import youtube
        self.addCleanup(setattr, youtube, "select2", youtube.select2)
        youtube.select2 = lambda dlg, heading, rows, multi=False, **kw: dlg.select(heading, [a for a, b in rows], **kw)
        return self.d._torrent_results(Dlg(), {}, "TV", "x", res), heads

    def test_pages_ticks_and_send(self):
        res = [hit(i, seeders=1000 - i) for i in range(250)]  # Show 000 has the most seeders
        # page 1: rows are Sort, 100 results, Next. Tick the first result (row 1); the Send row then comes first.
        # Then Next (row 102 with Send), tick the first one on page 2 (row 3: Send, Sort, Previous), then Send (row 0).
        picked, heads = self.run_screen([1, 102, 3, 0], res)
        self.assertEqual([h["title"] for h in picked], ["Show 000", "Show 100"])
        self.assertIn("page 1 of 3", heads[0][0])
        self.assertTrue(heads[1][1][2].startswith("[X] Show 000"))
        self.assertIn("page 2 of 3", heads[2][0])
        self.assertTrue(heads[2][1][2].startswith("< Previous"))

    def test_back_asks_to_send_ticked(self):
        picked, _ = self.run_screen([1, -1], [hit(1), hit(2)])
        self.assertEqual(len(picked), 1)


if __name__ == "__main__":
    unittest.main()
