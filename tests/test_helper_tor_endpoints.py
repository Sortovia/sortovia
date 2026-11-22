"""2.1.0 phone helper: /tor/option, /tor/global, /tor/files, /tor/details, /tor/position, /tor/remove keep,
and the 'gone' flag on /yt/jobs and /tor/jobs. aria2 is a stub."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import yt_helper  # noqa: E402


class FakeHandler(yt_helper.Handler):
    def __init__(self, path, body=None):  # no socket
        self.path = path
        self.sent = None
        self._b = body or {}

    def _authed(self):
        return True

    def _body(self):
        return self._b

    def _send(self, obj, code=200):
        self.sent = (code, obj)


class Base(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.answers = {}
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        y = yt_helper
        saved = (y.aria, y.aria_start, y.tor_drop_part, y.SHARE, y.TOR_WORK, y.save_jobs, y._gave_up,
                 list(y.JOBS), dict(y.TOR))

        def restore():
            (y.aria, y.aria_start, y.tor_drop_part, y.SHARE, y.TOR_WORK, y.save_jobs, y._gave_up) = saved[:7]
            y.JOBS[:] = saved[7]
            y.TOR.clear()
            y.TOR.update(saved[8])
        self.addCleanup(restore)

        def aria(method, *params):
            self.calls.append((method,) + params)
            a = self.answers.get(method, "OK")
            if isinstance(a, Exception):
                raise a
            return a
        y.aria = aria
        y.aria_start = lambda: True
        self.dropped = []
        y.tor_drop_part = lambda g: self.dropped.append(g)
        y.SHARE = os.path.join(self.tmp, "share")
        y.TOR_WORK = os.path.join(self.tmp, "work")
        os.makedirs(y.SHARE)
        y.save_jobs = lambda: None

    def post(self, path, body=None):
        h = FakeHandler(path, body)
        h.do_POST()
        return h.sent

    def get(self, path):
        h = FakeHandler(path)
        h.do_GET()
        return h.sent


class Options(Base):
    def test_option_sets_kb_limits(self):
        code, out = self.post("/tor/option", {"id": "g1", "down": 500, "up": 0})
        self.assertEqual(code, 200)
        self.assertEqual(self.calls, [("aria2.changeOption", "g1", {"max-download-limit": "500K",
                                                                  "max-upload-limit": "0K"})])

    def test_option_negative_is_no_limit(self):
        self.post("/tor/option", {"id": "g1", "down": -5})
        self.assertEqual(self.calls[0][2]["max-download-limit"], "0K")

    def test_global_only_what_was_given(self):
        self.post("/tor/global", {"down": 100})
        self.assertEqual(self.calls, [("aria2.changeGlobalOption", {"max-overall-download-limit": "100K"})])
        del self.calls[:]
        self.post("/tor/global", {"up": 7})
        self.assertEqual(self.calls, [("aria2.changeGlobalOption", {"max-overall-upload-limit": "7K"})])
        del self.calls[:]
        code, _ = self.post("/tor/global", {})
        self.assertEqual((code, self.calls), (200, []))

    def test_global_zero_clears(self):
        self.post("/tor/global", {"down": 0, "up": 0})
        self.assertEqual(self.calls[0][1], {"max-overall-download-limit": "0K", "max-overall-upload-limit": "0K"})

    def test_error_from_aria_is_502(self):
        self.answers["aria2.changeOption"] = RuntimeError("no")
        code, out = self.post("/tor/option", {"id": "g1"})
        self.assertEqual((code, out), (502, {"error": "no"}))


class Files(Base):
    FILES = [{"index": "1", "selected": "true"}, {"index": "2", "selected": "false"},
             {"index": "3", "selected": "true"}]

    def setUp(self):
        super(Files, self).setUp()
        self.answers["aria2.tellStatus"] = {"status": "paused"}

    def test_untick_one(self):
        self.answers["aria2.getFiles"] = self.FILES
        self.post("/tor/files", {"id": "g", "indices": [0], "wanted": False})
        self.assertEqual(self.calls[-1], ("aria2.changeOption", "g", {"select-file": "3"}))

    def test_tick_one_more(self):
        self.answers["aria2.getFiles"] = self.FILES
        self.post("/tor/files", {"id": "g", "indices": [1]})
        self.assertEqual(self.calls[-1][2], {"select-file": "1,2,3"})

    def test_a_running_one_is_paused_for_the_change(self):  # aria2 changes files only when not active
        self.answers["aria2.getFiles"] = self.FILES
        self.answers["aria2.tellStatus"] = {"status": "active"}
        self.post("/tor/files", {"id": "g", "indices": [1]})
        names = [c[0] for c in self.calls]
        self.assertLess(names.index("aria2.forcePause"), names.index("aria2.changeOption"))
        self.assertEqual(names[-1], "aria2.unpause")

    def test_cannot_drop_every_file(self):
        self.answers["aria2.getFiles"] = self.FILES
        code, out = self.post("/tor/files", {"id": "g", "indices": [0, 2], "wanted": False})
        self.assertEqual(code, 400)
        self.assertFalse([c for c in self.calls if c[0] == "aria2.changeOption"])

    def test_details(self):
        self.answers["aria2.tellStatus"] = {"status": "active", "files": [
            {"index": "1", "path": "/w/Torrents/Show/a.mkv", "length": "10", "completedLength": "4", "selected": "true"},
            {"index": "2", "path": "/w/Torrents/Show/sub/b.srt", "length": "1", "completedLength": "0", "selected": "false"}]}
        self.answers["aria2.getOption"] = {"max-download-limit": "5K"}
        self.answers["aria2.getPeers"] = [{"ip": "1.2.3.4", "seeder": "true", "downloadSpeed": "9"}]
        code, out = self.post("/tor/details", {"id": "g"})
        self.assertEqual(code, 200)
        self.assertEqual([f["name"] for f in out["files"]], ["a.mkv", os.path.join("sub", "b.srt")])
        self.assertEqual([f["wanted"] for f in out["files"]], [True, False])
        self.assertEqual(out["files"][0]["index"], 0)
        self.assertEqual(out["peers"], [{"ip": "1.2.3.4", "client": "seed", "down": 9}])
        self.assertEqual((out["down_limit"], out["up_limit"]), ("5K", "0"))

    def test_details_survive_option_and_peer_errors(self):
        self.answers["aria2.tellStatus"] = {"status": "waiting", "files": []}
        self.answers["aria2.getOption"] = RuntimeError("x")
        self.answers["aria2.getPeers"] = RuntimeError("x")
        code, out = self.post("/tor/details", {"id": "g"})
        self.assertEqual((code, out["files"], out["peers"]), (200, [], []))


class Position(Base):
    def test_moves(self):
        for to, want in (("top", (0, "POS_SET")), ("up", (-1, "POS_CUR")), ("down", (1, "POS_CUR")),
                         ("bottom", (0, "POS_END"))):
            del self.calls[:]
            self.post("/tor/position", {"id": "g", "to": to})
            self.assertEqual(self.calls, [("aria2.changePosition", "g", want[0], want[1])], to)


class Remove(Base):
    def test_keep_leaves_the_part_alone(self):
        self.post("/tor/remove", {"id": "g", "keep": True})
        self.assertEqual(self.dropped, [])
        self.assertEqual(self.calls, [("aria2.forceRemove", "g")])

    def test_default_drops_the_part(self):
        self.post("/tor/remove", {"id": "g"})
        self.assertEqual(self.dropped, ["g"])

    def test_finished_one_falls_back_to_result_removal(self):
        self.answers["aria2.forceRemove"] = RuntimeError("not active")
        code, out = self.post("/tor/remove", {"id": "g", "keep": True})
        self.assertEqual(out, {"ok": 1})
        self.assertIn(("aria2.removeDownloadResult", "g"), self.calls)


class Gone(Base):
    def test_yt_jobs_flag_done_with_missing_file(self):
        here = os.path.join(self.tmp, "here.mp4")
        open(here, "w").close()
        yt_helper.JOBS[:] = [
            {"id": 1, "state": "done", "file": os.path.join(self.tmp, "moved.mp4")},
            {"id": 2, "state": "done", "file": here},
            {"id": 3, "state": "queued", "file": os.path.join(self.tmp, "nope.mp4")},
            {"id": 4, "state": "done"}]
        code, out = self.get("/yt/jobs")
        self.assertEqual([j.get("gone") for j in out["jobs"]], [True, None, None, None])
        self.assertNotIn("gone", yt_helper.JOBS[0])  # stored jobs untouched

    def test_tor_jobs_flag_published_then_missing(self):
        def d(gid, path):
            return {"gid": gid, "status": "complete", "totalLength": "10", "completedLength": "10",
                    "downloadSpeed": "0", "files": [{"path": path}], "bittorrent": {"info": {"name": "Show"}},
                    "dir": os.path.dirname(path), "infoHash": ""}
        w = yt_helper.TOR_WORK
        gone = d("a", os.path.join(w, "Torrents", "Show", "e1.mkv"))
        there = d("b", os.path.join(w, "Torrents", "Other", "e1.mkv"))
        os.makedirs(os.path.join(yt_helper.SHARE, "Torrents", "Other"))
        yt_helper.TOR["moved"].update({"a", "b"})
        self.answers["aria2.tellActive"] = []
        self.answers["aria2.tellWaiting"] = []
        self.answers["aria2.tellStopped"] = [gone, there]
        yt_helper._gave_up = lambda: {"items": {}, "times": {}}
        jobs = {j["id"]: j for j in yt_helper.tor_jobs()}
        self.assertTrue(jobs["a"].get("gone"))
        self.assertFalse(jobs["b"].get("gone"))


if __name__ == "__main__":
    unittest.main()
