"""2.1.0: one control layer (torclients.act/details) for the phone helper and BiglyBT's Transmission remote."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import torclients  # noqa: E402

BT = {"kind": "transmission", "url": "http://phone:9091/transmission/rpc", "name": "BiglyBT"}
HELPER = {"kind": "helper", "name": "the phone"}


class Phone(object):
    def __init__(self, answer=None):
        self.calls, self.answer = [], answer or {"ok": 1}

    def call(self, path, body=None):
        self.calls.append((path, body))
        return self.answer


class Transmission(unittest.TestCase):
    def setUp(self):
        self.rpc = []
        p = mock.patch.object(torclients, "_rpc_transmission",
                              lambda c, m, opener=None, args=None: self.rpc.append((m, args)) or {"arguments": {}})
        p.start()
        self.addCleanup(p.stop)

    def test_queue_and_start_now(self):
        for what, method in (("start_now", "torrent-start-now"), ("queue_top", "queue-move-top"),
                             ("queue_up", "queue-move-up"), ("queue_down", "queue-move-down"),
                             ("queue_bottom", "queue-move-bottom"), ("recheck", "torrent-verify"),
                             ("reannounce", "torrent-reannounce")):
            del self.rpc[:]
            torclients.act(BT, [4], what)
            self.assertEqual(self.rpc, [(method, {"ids": [4]})])

    def test_remove_keep_or_delete(self):
        torclients.act(BT, [4], "remove_keep")
        torclients.act(BT, [4], "remove_delete")
        self.assertEqual([a["delete-local-data"] for _, a in self.rpc], [False, True])

    def test_limits(self):
        torclients.act(BT, [4], "limit_item", down=500, up=0)
        self.assertEqual(self.rpc[-1][1]["downloadLimit"], 500)
        self.assertTrue(self.rpc[-1][1]["downloadLimited"])
        self.assertFalse(self.rpc[-1][1]["uploadLimited"])
        torclients.act(BT, [], "limit_all", down=0)
        self.assertEqual(self.rpc[-1], ("session-set", {"speed-limit-down": 0, "speed-limit-down-enabled": False}))


class Helper(unittest.TestCase):
    def test_start_now_moves_to_the_top_and_resumes(self):
        ph = Phone()
        torclients.act(HELPER, ["g1"], "start_now", phone=ph)
        self.assertEqual(ph.calls, [("/tor/position", {"id": "g1", "to": "top"}), ("/tor/resume", {"id": "g1"})])

    def test_up_one_and_remove_keeping_the_files(self):
        ph = Phone()
        torclients.act(HELPER, ["g1"], "queue_up", phone=ph)
        torclients.act(HELPER, ["g1"], "remove_keep", phone=ph)
        self.assertEqual(ph.calls, [("/tor/position", {"id": "g1", "to": "up"}),
                                    ("/tor/remove", {"id": "g1", "keep": True})])

    def test_global_limit(self):
        ph = Phone()
        torclients.act(HELPER, [], "limit_all", phone=ph, up=250)
        self.assertEqual(ph.calls, [("/tor/global", {"up": 250})])

    def test_old_helper_says_so(self):
        with self.assertRaises(torclients.ClientError) as cm:
            torclients.act(HELPER, ["g1"], "limit_item", phone=Phone({"error": "not found"}), down=100)
        self.assertIn("kodi-share restart", str(cm.exception))

    def test_caps_cover_the_menus(self):
        import dlview
        self.assertLessEqual(dlview.TORRENT_CAPS["phone"] - {"peers"}, torclients.CAPS["helper"])
        self.assertLessEqual(dlview.TORRENT_CAPS["bt"], torclients.CAPS["transmission"])


if __name__ == "__main__":
    unittest.main()
