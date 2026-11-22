"""2.2.5: a one-file BiglyBT torrent saved under another name is found; a failed move waits 10 minutes."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
from test_library_folders import load_default  # noqa: E402
import torclients  # noqa: E402


class BtCollect(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.d.BT_COLLECT_WAIT.clear()
        self.real = "BiglyBT/Show.S12E02.The.Water.Park.720p.mkv"
        had = torclients.tr_files
        self.addCleanup(setattr, torclients, "tr_files", had)
        torclients.tr_files = lambda c, tid: [{"name": "Show.S12E02.The.Water.Park.720p.mkv"}]

    def test_real_name_found(self):
        there = lambda p: p == self.real
        self.assertEqual(self.d.bt_real_name({}, {"tid": 1}, "BiglyBT", "Show.S12E02.720p", there),
                         "Show.S12E02.The.Water.Park.720p.mkv")

    def test_name_kept_when_there_or_unknown(self):
        self.assertEqual(self.d.bt_real_name({}, {"tid": 1}, "BiglyBT", "A", lambda p: True), "A")
        self.assertEqual(self.d.bt_real_name({}, {"tid": 1}, "BiglyBT", "A", lambda p: False), "A")

    def test_failed_move_waits(self):
        calls = []
        self.d._bt_collect = lambda c, j: calls.append(1) or False
        c, j = {"name": "BiglyBT"}, {"tid": 7}
        self.assertFalse(self.d._bt_collect_listed(c, j))
        self.assertFalse(self.d._bt_collect_listed(c, j))
        self.assertEqual(len(calls), 1)
        self.d.BT_COLLECT_WAIT.clear()
        self.d._bt_collect = lambda c, j: True
        self.assertTrue(self.d._bt_collect_listed(c, j))


if __name__ == "__main__":
    unittest.main()
