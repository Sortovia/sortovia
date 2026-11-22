"""Tickets mujr (a paused torrent moved to the top did nothing; no queue moves while it waits for peers) and ip75
(season packs not in order on BiglyBT: its remote calls it "sequential")."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402,F401
import dlview  # noqa: E402
import torclients  # noqa: E402


def bt(**j):
    base = {"id": "b:1", "name": "Krapopolis S01", "kind": "Torrents", "state": "paused", "pct": 3.0}
    base.update(j)
    return ("bt", base)


class Menus(unittest.TestCase):
    def labels(self, e):
        return dict(dlview.actions(e))

    def test_paused_top_says_it_resumes(self):
        self.assertEqual(self.labels(bt())["queue_top"], "Resume, at the top of the queue")

    def test_in_order_toggle_on_bt(self):
        self.assertIn("off - turn on", self.labels(bt())["in_order"])
        self.assertIn("on - turn off", self.labels(bt(in_order=True))["in_order"])
        self.assertNotIn("in_order", self.labels(bt(state="complete", pct=100.0)))


class Sequential(unittest.TestCase):
    def test_add_sends_biglybts_name_too(self):
        sent = []
        real = torclients._add_transmission
        torclients._add_transmission = lambda c, uri, opener, extra: sent.append(extra) or "ok"
        try:
            torclients.add_transmission({"kind": "transmission"}, "magnet:?x", sequential=True)
        finally:
            torclients._add_transmission = real
        self.assertEqual(sent[0], {"sequential_download": True, "sequential": True})

    def test_toggle_sets_both(self):
        calls = []
        real = torclients._rpc_transmission
        torclients._rpc_transmission = lambda c, m, o, a: calls.append((m, a)) or {}
        try:
            torclients.act({"kind": "transmission", "id": "b"}, [4], "in_order_on")
        finally:
            torclients._rpc_transmission = real
        self.assertEqual(calls, [("torrent-set", {"ids": [4], "sequential": True, "sequential_download": True})])
