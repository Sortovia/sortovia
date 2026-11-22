"""Downloads: which group each one is listed under, downloads that carry on from the part already on the drive
(the network is faked), trying failed ones again, short Real-Debrid files and packed albums."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
sys.path.insert(0, os.path.dirname(__file__))
import dlqueue as q  # noqa: E402
from test_library_folders import load_default  # noqa: E402


class Groups(unittest.TestCase):
    def test_torrents_on_the_phone(self):
        g = q.tor_group
        self.assertEqual(g({"state": "waiting"}), q.QUEUED)  # aria2's "waiting" is a place in the queue
        self.assertEqual(g({"state": "active", "name": "A", "peers": 0}), q.PEERS)
        self.assertEqual(g({"state": "active", "name": "A", "peers": 3, "speed": 0, "seeds": 0}), q.PEERS)
        self.assertEqual(g({"state": "active", "name": "[METADATA]A", "peers": 4, "speed": 9}), q.PEERS)
        self.assertEqual(g({"state": "active", "name": "A", "peers": 3, "speed": 500}), q.ACTIVE)
        self.assertEqual(g({"state": "active", "name": "a.mkv", "kind": "Real-Debrid", "peers": 0}), q.ACTIVE)
        self.assertEqual(g({"state": "paused"}), q.PAUSED)
        self.assertEqual(g({"state": "error"}), q.FAILED)
        self.assertEqual(g({"state": "complete"}), q.DONE)
        self.assertEqual(g({"state": "removed"}), q.OTHER)

    def test_youtube_and_this_device(self):
        self.assertEqual([q.yt_group({"state": s}) for s in ("queued", "downloading", "copying", "paused", "failed",
                                                             "done", "cancelled")],
                         [q.QUEUED, q.ACTIVE, q.ACTIVE, q.PAUSED, q.FAILED, q.DONE, q.OTHER])
        self.assertEqual([q.box_group({"state": s}) for s in ("queued", "downloading", "paused", "failed", "done")],
                         [q.QUEUED, q.ACTIVE, q.PAUSED, q.FAILED, q.DONE])

    def test_buttons_have_counts_and_skip_empty_groups(self):
        jobs = [{"state": "waiting"}] * 3 + [{"state": "error"}, {"state": "active", "name": "A", "peers": 0}]
        b = q.buttons(jobs, q.tor_group, q.FAILED)
        self.assertEqual([(k, a) for k, a, _ in b], [
            (q.ALL, "Show: All (5)"), (q.PEERS, "Show: Waiting for peers (1)"), (q.QUEUED, "Show: Queued (3)"),
            (q.FAILED, "Showing: Failed (1)")])
        self.assertEqual(len(q.only(jobs, q.tor_group, q.QUEUED)), 3)
        self.assertEqual(q.shown_group(jobs, q.tor_group, q.DONE), q.ALL)  # an emptied group falls back to All
        self.assertEqual(q.shown_group(jobs, q.tor_group, q.QUEUED), q.QUEUED)

    def test_lines_say_queued_and_waiting_for_peers(self):
        import torclients
        self.assertTrue(torclients.job_lines({"name": "A", "state": "waiting", "size": 10, "pct": 0})[1].startswith("Queued"))
        self.assertEqual(torclients.job_lines({"name": "A", "state": "active", "size": 10, "pct": 5, "peers": 0})[1],
                         "Waiting for peers - 5%")
        self.assertEqual(q.box_lines({"name": "a.mkv", "state": "failed", "size": 100, "got": 40, "error": "boom"}),
                         ("a.mkv", "On this device - Failed at 40% - boom"))
        self.assertEqual(q.box_lines({"name": "a.mkv", "state": "queued", "size": 100, "got": 40})[1],
                         "On this device - Queued - carries on from 40%")


class SavedList(unittest.TestCase):
    def setUp(self):
        self.store = {}
        self.jobs = q.Jobs(lambda: dict(self.store), lambda st: (self.store.clear(), self.store.update(st)))

    def test_survives_a_restart_and_queues_what_was_cut_off(self):
        a = self.jobs.add("http://x/a", "a.mkv", 100, "E:/RD/")
        b = self.jobs.add("http://x/b", "b.mkv", 100, "E:/RD/")
        self.jobs.set(a["id"], state="downloading", got=40)
        self.jobs.set(b["id"], state="failed", error="boom")
        again = q.Jobs(lambda: dict(self.store), lambda st: self.store.update(st))  # Kodi opened again
        self.assertEqual(again.interrupted(), 1)
        self.assertEqual([(j["name"], j["state"], j["got"]) for j in again.all()],
                         [("a.mkv", "queued", 40), ("b.mkv", "failed", 0)])
        self.assertEqual(again.next()["name"], "a.mkv")

    def test_retry_one_and_all(self):
        ids = [self.jobs.add("http://x/%d" % i, "%d.mkv" % i, 9, "E:/RD/")["id"] for i in range(3)]
        for i in ids:
            self.jobs.set(i, state="failed", error="boom")
        self.assertEqual(self.jobs.retry(ids[1]), 1)
        self.assertEqual([j["state"] for j in self.jobs.all()], ["failed", "queued", "failed"])
        self.assertEqual(self.jobs.retry(), 2)
        self.assertEqual([(j["state"], j["error"]) for j in self.jobs.all()], [("queued", "")] * 3)

    def test_same_file_again_takes_the_new_address(self):
        a = self.jobs.add("http://x/old", "a.mkv", 100, "E:/RD/")
        self.jobs.set(a["id"], state="failed", got=40, error="the link has run out")
        self.jobs.add("http://x/new", "a.mkv", 100, "E:/RD/")
        self.assertEqual([(j["url"], j["state"], j["got"]) for j in self.jobs.all()], [("http://x/new", "queued", 40)])


class HttpError(IOError):
    def __init__(self, code):
        IOError.__init__(self, "HTTP %d" % code)
        self.code = code


class Reply(object):
    def __init__(self, data, code, headers, cut=None):
        self.data, self.code, self.headers, self.cut, self.sent = data, code, headers, cut, 0

    def getcode(self):
        return self.code

    def read(self, n):
        if self.cut is not None and self.sent >= self.cut:
            raise IOError("connection reset")
        n = min(n, 1000) if self.cut is None else min(n, 1000, self.cut - self.sent)
        chunk = self.data[self.sent:self.sent + n]
        self.sent += len(chunk)
        return chunk

    def close(self):
        pass


class Server(object):
    """A file server that can drop the line part way, be down, or not know about Range."""

    def __init__(self, data):
        self.data, self.cuts, self.starts, self.ranges, self.code = data, [], [], True, None

    def __call__(self, url, start):
        self.starts.append(start)
        if self.cuts and self.cuts[0] == "down":
            self.cuts.pop(0)
            raise IOError("no route to host")
        if self.code:
            raise HttpError(self.code)
        cut = self.cuts.pop(0) if self.cuts else None
        if start and self.ranges:
            return Reply(self.data[start:], 206, {"Content-Range": "bytes %d-%d/%d" % (start, len(self.data) - 1, len(self.data))}, cut)
        return Reply(self.data, 200, {"Content-Length": str(len(self.data))}, cut)


class Disk(object):
    """Real files in a temp folder. can_append / can_rename = False is the Xbox's drives."""

    def __init__(self, can_append=True, can_rename=True):
        self.can_append, self.can_rename = can_append, can_rename

    exists = staticmethod(os.path.exists)
    delete = staticmethod(os.remove)
    size = staticmethod(lambda p: os.path.getsize(p) if os.path.exists(p) else -1)
    writer = staticmethod(lambda p: open(p, "wb"))
    reader = staticmethod(lambda p: open(p, "rb"))

    def appender(self, p):
        return open(p, "ab") if self.can_append else None

    def rename(self, a, b):
        if self.can_rename:
            os.rename(a, b)
        return self.can_rename


class CarryOn(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dst = os.path.join(self.tmp, "a.mkv")
        self.data = bytes(bytearray(i % 251 for i in range(10000)))
        self.srv = Server(self.data)
        self.naps = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fetch(self, disk=None, size=None, **kw):
        return q.fetch("http://x/a", self.dst, len(self.data) if size is None else size, disk or Disk(), self.srv,
                       sleep=self.naps.append, **kw)

    def read(self, path=None):
        with open(path or self.dst, "rb") as f:
            return f.read()

    def test_whole_file(self):
        self.assertEqual(self.fetch(), 10000)
        self.assertEqual(self.read(), self.data)
        self.assertEqual(os.listdir(self.tmp), ["a.mkv"])

    def test_a_dropped_connection_carries_on_by_itself(self):
        self.srv.cuts = [3000, "down", 2500]
        self.assertEqual(self.fetch(), 10000)
        self.assertEqual(self.srv.starts, [0, 3000, 3000, 5500])  # asked for the rest only, never from the start
        self.assertEqual(self.read(), self.data)
        self.assertEqual(len(self.naps), 3)

    def test_gives_up_but_keeps_the_part_then_a_retry_finishes_it(self):
        self.srv.cuts = [4000] + ["down"] * 9
        with self.assertRaises(q.DownloadError) as e:
            self.fetch()
        self.assertIn("connection dropped", str(e.exception))
        self.assertEqual(os.listdir(self.tmp), ["a.mkv.part"])
        self.assertEqual(q.have_bytes(self.dst, Disk), 4000)
        self.srv.cuts, self.srv.starts = [], []
        self.assertEqual(self.fetch(), 10000)  # Try again
        self.assertEqual(self.srv.starts, [4000])
        self.assertEqual(self.read(), self.data)

    def test_xbox_drives_carry_on_in_a_new_piece_and_join(self):
        xbox = Disk(can_append=False, can_rename=False)
        for cut in (2000, 3000):  # cut off twice, e.g. Kodi closed
            self.srv.cuts = [cut] + ["down"] * 9
            self.assertRaises(q.DownloadError, self.fetch, xbox)
        self.assertEqual(sorted(os.listdir(self.tmp)), ["a.mkv.part", "a.mkv.part2"])
        self.srv.cuts, self.srv.starts = [], []
        joined = []
        self.assertEqual(self.fetch(xbox, joining=lambda done, total: joined.append(done)), 10000)
        self.assertEqual(self.srv.starts, [5000])
        self.assertEqual(self.read(), self.data)
        self.assertEqual(os.listdir(self.tmp), ["a.mkv"])
        self.assertEqual(joined[-1], 10000)

    def test_server_without_range_starts_again(self):
        self.srv.cuts = [4000] + ["down"] * 9
        self.assertRaises(q.DownloadError, self.fetch)
        self.srv.cuts, self.srv.ranges = [], False
        self.assertEqual(self.fetch(), 10000)
        self.assertEqual(self.read(), self.data)

    def test_a_link_that_has_run_out_fails_at_once_and_keeps_the_part(self):
        self.srv.cuts = [4000] + ["down"] * 9
        self.assertRaises(q.DownloadError, self.fetch)
        self.srv.cuts, self.srv.code, self.naps = [], 404, []
        with self.assertRaises(q.DownloadError) as e:
            self.fetch()
        self.assertIn("link has run out", str(e.exception))
        self.assertEqual(self.naps, [])
        self.assertEqual(q.have_bytes(self.dst, Disk), 4000)

    def test_final_size_is_checked(self):
        with self.assertRaises(q.DownloadError):  # Real-Debrid said 12000, the server only has 10000
            self.fetch(size=12000)
        self.assertFalse(os.path.exists(self.dst))

    def test_unknown_size_is_learnt_from_the_server(self):
        self.srv.cuts = [3000]
        self.assertEqual(self.fetch(size=0), 10000)
        self.assertEqual(self.read(), self.data)

    def test_pause_asks_for_the_rest_again(self):
        ticks = []

        def tick(got, total):
            ticks.append(got)
            return len(ticks) == 2  # "paused for a while" after the second chunk
        self.assertEqual(self.fetch(tick=tick), 10000)
        self.assertEqual(self.srv.starts, [0, 2000])
        self.assertEqual(self.read(), self.data)

    def test_stopping_leaves_the_part_for_the_caller(self):
        class Stop(Exception):
            pass

        def tick(got, total):
            raise Stop()
        self.assertRaises(Stop, self.fetch, tick=tick)
        self.assertEqual(q.have_bytes(self.dst, Disk), 1000)
        q.drop_pieces(self.dst, Disk)
        self.assertEqual(os.listdir(self.tmp), [])


class OnThePhone(unittest.TestCase):
    def test_short_real_debrid_file_counts_as_failed(self):
        jobs = [{"id": "a", "state": "complete", "size": 400}, {"id": "b", "state": "complete", "size": 900},
                {"id": "c", "state": "active", "size": 100, "kind": "Real-Debrid"}, {"id": "d", "state": "complete", "size": 5}]
        out = q.mark_short(jobs, {"a": {"size": 900}, "b": {"size": 900}, "c": {"size": 900}})
        self.assertEqual([q.tor_group(j) for j in out], [q.FAILED, q.DONE, q.ACTIVE, q.DONE])
        self.assertTrue(out[0]["short"])
        self.assertIn("short", out[0]["error"])
        self.assertEqual(jobs[0]["state"], "complete")  # the phone's own list isn't changed

    def test_packed_album_plan(self):
        base = "archive://dav%3A%2F%2Fphone%2FAlbum.rar/"
        plan = q.unpack_plan([base + "Album/01 One.mp3", base + "Album/CD2/02 Two.flac", base + "Album/cover.jpg"],
                             "dav://phone/Real-Debrid/Album/", (".mp3", ".flac"))
        self.assertEqual([d for _, d in plan], ["dav://phone/Real-Debrid/Album/01 One.mp3",
                                                "dav://phone/Real-Debrid/Album/CD2/02 Two.flac",
                                                "dav://phone/Real-Debrid/Album/cover.jpg"])
        self.assertEqual(q.unpack_plan([base + "Film/film.mkv"], "x/", (".mp3",)), [])  # videos: the sorter's job
        self.assertEqual(q.unpack_plan([base + "a.mp3", base + "../../evil.mp3"], "x/", (".mp3",))[1][1], "x/evil.mp3")

    def test_packed_album_is_unpacked_and_checked(self):
        import zipfile
        tmp = tempfile.mkdtemp()
        try:
            d = load_default(os.path.join(tmp, "data"))
            vfs = sys.modules["xbmcvfs"]
            src = os.path.join(tmp, "Real-Debrid") + "/"
            os.makedirs(src + "Album")
            with zipfile.ZipFile(src + "Album/Album.zip", "w") as z:
                z.writestr("Album/01.mp3", b"one")
                z.writestr("Album/02.mp3", b"twotwo")
            with zipfile.ZipFile(src + "Album/film.zip", "w") as z:
                z.writestr("film.mkv", b"video")
            inside = {}

            def open_archive(path):
                with zipfile.ZipFile(path) as z:
                    for n in z.namelist():
                        inside["zip://x/" + path + "/" + n] = z.read(n)
                    return [("zip://x/" + path + "/" + n, n.split("/")[-1]) for n in z.namelist()]

            def copy(a, b):
                with open(b, "wb") as f:
                    f.write(inside[a])
                return True
            d.open_archive = open_archive
            d.size_of = lambda p: len(inside[p]) if p in inside else (os.path.getsize(p) if os.path.exists(p) else -1)
            d.in_archive = lambda p: False
            vfs.copy, vfs.delete = copy, os.remove
            vfs.rename = lambda a, b: os.rename(a, b) or True

            class Prog(object):
                def create(self, *a): pass
                def update(self, *a): pass
                def close(self): pass
                def iscanceled(self): return False
            sys.modules["xbmcgui"].DialogProgress = Prog
            work = os.path.join(tmp, "work") + "/"
            os.makedirs(work)
            d.work_dir = lambda near=None: work
            vfs.mkdirs = lambda p: os.makedirs(p, exist_ok=True) or True
            # unpacked into the staging folder on the Xbox, not on the phone; the local archive is parked
            self.assertEqual(d.unpack_phone_albums(None, src), (work + "Phone albums/", []))
            self.assertEqual(sorted(os.listdir(work + "Phone albums/Album")), ["01.mp3", "02.mp3"])
            self.assertEqual(sorted(os.listdir(src + "Album")), ["_Unpacked", "film.zip"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_phone_archive_is_copied_to_the_xbox_then_deleted(self):
        tmp = tempfile.mkdtemp()
        try:
            d = load_default(os.path.join(tmp, "data"))
            vfs = sys.modules["xbmcvfs"]
            phone = os.path.join(tmp, "phone") + "/"
            os.makedirs(phone)
            for n in ("a.part1.rar", "a.part2.rar", "other.rar"):
                with open(phone + n, "wb") as f:
                    f.write(b"x" * 5)
            work = os.path.join(tmp, "work") + "/"
            os.makedirs(work)
            d.work_dir = lambda near=None: work
            d.size_of = lambda p: os.path.getsize(p.replace("dav://", "/")) if os.path.exists(p.replace("dav://", "/")) else -1
            vfs.mkdirs = lambda p: os.makedirs(p.replace("dav://", "/"), exist_ok=True) or True
            vfs.copy = lambda a, b: shutil.copy(a.replace("dav://", "/"), b) and True
            d.copy_with_progress = lambda a, b, total: shutil.copy(a.replace("dav://", "/"), b) and os.path.getsize(b)
            sys.modules["xbmcgui"].DialogProgressBG = type("BG", (), {"create": lambda *a: None, "update": lambda *a, **k: None,
                                                                      "close": lambda *a: None})
            vfs.listdir = lambda p: ([], os.listdir(p.replace("dav://", "/")))
            vfs.delete = lambda p: os.remove(p.replace("dav://", "/")) or True
            vfs.rmdir = lambda p, force=False: shutil.rmtree(p, ignore_errors=True) or True
            remote = "dav://" + phone.lstrip("/")
            local = d.stage_archive(remote + "a.part1.rar")
            self.assertTrue(local.startswith(work) and local.endswith("a.part1.rar"))
            self.assertEqual(sorted(os.listdir(os.path.dirname(local))), ["a.part1.rar", "a.part2.rar"])
            self.assertTrue(d.finish_archive(remote + "a.part1.rar"))
            self.assertEqual(os.listdir(phone), ["other.rar"])  # both volumes gone from the phone
            d.clear_staged()
            self.assertEqual(os.listdir(work), [])
            self.assertEqual(d.stage_archive(work + "x.rar"), work + "x.rar")  # already local: opened in place
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class OnThisDevice(unittest.TestCase):
    """rd_run: a Real-Debrid download here that fails keeps its part and its place on the saved list; after
    "Kodi restarts" it carries on from there."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        store = self.store = {}
        d.load_cache = lambda path: dict(store.get(os.path.basename(path), {}))
        d.save_cache = lambda path, v, verify=True: store.__setitem__(os.path.basename(path), dict(v)) or True
        d.log = d.toast = lambda *a, **k: None
        props = self.props = {}

        class Home(object):
            getProperty = staticmethod(lambda k: props.get(k, ""))
            setProperty = staticmethod(props.__setitem__)
            clearProperty = staticmethod(lambda k: props.pop(k, None))
        d.home = lambda: Home

        class Bar(object):
            def create(self, *a): pass
            def update(self, *a): pass
            def close(self): pass

        class Monitor(object):
            def abortRequested(self): return False
            def waitForAbort(self, t): return False
        sys.modules["xbmcgui"].DialogProgressBG = Bar
        sys.modules["xbmc"].Monitor = Monitor
        vfs = sys.modules["xbmcvfs"]
        vfs.delete = os.remove
        vfs.rename = lambda a, b: os.rename(a, b) or True

        class File(object):
            def __init__(self, path, mode="r"):
                self.f = open(path, "wb" if mode == "w" else "rb")

            def write(self, b):
                self.f.write(b)
                return True

            def readBytes(self, n):
                return bytearray(self.f.read(n))

            def close(self):
                self.f.close()
        vfs.File = File
        self.data = bytes(bytearray(i % 251 for i in range(10000)))
        self.srv = d._rd_open = Server(self.data)
        self.folder = os.path.join(self.tmp, "RD") + "/"
        os.makedirs(self.folder)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_fails_keeps_the_part_then_carries_on_after_a_restart(self):
        d = self.d
        d.rd_jobs().add("http://x/a", "a.mkv", 10000, self.folder)
        self.srv.cuts = [4000] + ["down"] * 9
        d.rd_run(None, auto=True)
        job = d.rd_jobs().all()[0]
        self.assertEqual((job["state"], job["got"]), ("failed", 4000))
        self.assertIn("connection dropped", job["error"])
        self.assertEqual(os.listdir(self.folder), ["a.mkv.part"])
        self.assertEqual(self.props, {})  # nothing left saying a download is running
        self.srv.cuts, self.srv.starts = [], []
        self.assertEqual(d.rd_jobs().retry(), 1)
        d.rd_run(None, auto=True)
        self.assertEqual(self.srv.starts, [4000])
        self.assertEqual(d.rd_jobs().all()[0]["state"], "done")
        with open(self.folder + "a.mkv", "rb") as f:
            self.assertEqual(f.read(), self.data)

    def test_one_cut_off_by_kodi_closing_starts_again_by_itself(self):
        d = self.d
        with open(self.folder + "a.mkv.part", "wb") as f:
            f.write(self.data[:2500])
        self.store["rd_jobs.json"] = {"jobs": [{"id": "1", "url": "http://x/a", "name": "a.mkv", "size": 10000,
                                                "folder": self.folder, "group": "", "state": "downloading", "got": 0}]}
        d.rd_run(None, auto=True)  # what opening Sortovia does when the list has unfinished ones
        self.assertEqual(self.srv.starts, [2500])
        self.assertEqual(d.rd_jobs().all()[0]["state"], "done")
        self.assertEqual(os.listdir(self.folder), ["a.mkv"])

    def test_stop_removes_the_half_download_and_the_queue(self):
        d = self.d
        d.rd_jobs().add("http://x/a", "a.mkv", 10000, self.folder)
        d.rd_jobs().add("http://x/b", "b.mkv", 10000, self.folder)
        real = self.srv.__call__

        def open_then_stop(url, start):
            self.props[d.PROP_RD_STOP] = "1"
            return real(url, start)
        d._rd_open = open_then_stop
        self.assertEqual(d.rd_run(None, auto=True), "stopped")
        self.assertEqual(d.rd_jobs().all(), [])
        self.assertEqual(os.listdir(self.folder), [])


class FakeAria(object):
    """aria2's answers, for the phone helper."""

    def __init__(self, active=(), waiting=(), stopped=()):
        self.active, self.waiting, self.stopped, self.calls = list(active), list(waiting), list(stopped), []

    def __call__(self, method, *params):
        self.calls.append((method,) + params)
        if method == "aria2.tellActive":
            return self.active
        if method == "aria2.tellWaiting":
            return self.waiting
        if method == "aria2.tellStopped":
            return self.stopped
        if method == "aria2.tellStatus":
            return next(d for d in self.stopped + self.active if d["gid"] == params[0])
        if method == "aria2.getOption":
            return {"out": "a.mkv"}
        if method == "aria2.addUri":
            return "new%d" % len(self.calls)
        return "OK"


class PhoneHelper(unittest.TestCase):
    def setUp(self):
        import yt_helper as h
        self.h, self.old = h, (h.aria, h.log)
        h.log = lambda m: None
        h.STALL.clear()
        h.AUTO.update(tries={}, last=0.0)
        self.gave_up = h.GAVE_UP
        h.GAVE_UP = os.path.join(tempfile.mkdtemp(), "gave-up.json")

    def tearDown(self):
        self.h.aria, self.h.log = self.old
        self.h.GAVE_UP = self.gave_up

    def test_dead_torrent_is_put_aside_after_three_more_tries(self):
        h = self.h
        dead = {"gid": "dead", "downloadSpeed": "0", "infoHash": "x", "dir": "/w/Torrents",
                "bittorrent": {"info": {"name": "Album"}}}
        h.aria = a = FakeAria(active=[dead], waiting=[{"gid": "next", "status": "waiting"}])
        now = 0
        for n in range(1, 5):
            h.tor_rotate(now=now)
            self.assertEqual(h.tor_rotate(now=now + 301), ["dead"])
            now += 1000
            put_aside = ("aria2.forceRemove", "dead") in a.calls
            self.assertEqual(put_aside, n == 4)  # back of the queue three times, then put aside
        st = h._gave_up()
        self.assertEqual(list(st["items"]), ["x"])
        self.assertEqual(st["items"]["x"]["name"], "Album")
        self.assertEqual(st["tries"], {})
        self.assertTrue(h.tor_try_gave_up("x"))
        self.assertIn(("aria2.addUri", ["magnet:?xt=urn:btih:x&dn=Album"], {"dir": "/w/Torrents"}), a.calls)
        self.assertEqual(h._gave_up()["items"], {})
        self.assertIsNone(h.tor_try_gave_up("x"))

    def test_dead_tries_count_even_with_nothing_queued(self):
        h = self.h
        h.aria = FakeAria(active=[{"gid": "dead", "downloadSpeed": "0", "infoHash": "x"}])
        h.tor_rotate(now=0)
        h.tor_rotate(now=301)
        self.assertEqual(h._gave_up()["tries"], {"x": 1})

    def test_retry_address(self):
        h = self.h
        self.assertEqual(h.retry_uri({"files": [{"uris": [{"uri": "https://dl/a.mkv"}]}]}), "https://dl/a.mkv")
        self.assertEqual(h.retry_uri({"infoHash": "ab12", "bittorrent": {"info": {"name": "My Album"},
                                                                       "announceList": [["udp://t:1/a"]]}}),
                         "magnet:?xt=urn:btih:ab12&dn=My%20Album&tr=udp%3A%2F%2Ft%3A1%2Fa")
        self.assertEqual(h.retry_uri({"files": []}), "")

    def test_retry_goes_into_the_same_folder(self):
        h = self.h
        h.aria = a = FakeAria(stopped=[
            {"gid": "g1", "status": "error", "dir": "/w/Real-Debrid/Show", "files": [{"path": "/w/Real-Debrid/Show/a.mkv",
                                                                                  "uris": [{"uri": "https://dl/a.mkv"}]}]},
            {"gid": "g2", "status": "complete", "dir": "/w", "files": []}])
        self.assertTrue(h.tor_retry("g1"))
        self.assertIn(("aria2.addUri", ["https://dl/a.mkv"], {"dir": "/w/Real-Debrid/Show", "out": "a.mkv"}), a.calls)
        self.assertIn(("aria2.removeDownloadResult", "g1"), a.calls)
        self.assertIsNone(h.tor_retry("g2"))  # not a failed one
        self.assertEqual(h.tor_retry_all(), 1)

    def test_a_torrent_with_no_peers_gives_up_its_place(self):
        h = self.h
        h.aria = a = FakeAria(active=[{"gid": "dead", "downloadSpeed": "0", "infoHash": "x"},
                                      {"gid": "busy", "downloadSpeed": "900", "infoHash": "y"},
                                      {"gid": "file", "downloadSpeed": "0"}],
                              waiting=[{"gid": "next", "status": "waiting"}])
        self.assertEqual(h.tor_rotate(now=1000), [])       # first seen with nothing coming in
        self.assertEqual(h.tor_rotate(now=1200), [])       # not five minutes yet
        self.assertEqual(h.tor_rotate(now=1301), ["dead"])
        self.assertEqual([c for c in a.calls if c[0] in ("aria2.forcePause", "aria2.changePosition", "aria2.unpause")],
                         [("aria2.forcePause", "dead"), ("aria2.changePosition", "dead", 0, "POS_END"),
                          ("aria2.unpause", "dead")])

    def test_nothing_moves_when_nothing_is_queued(self):
        h = self.h
        h.aria = FakeAria(active=[{"gid": "dead", "downloadSpeed": "0", "infoHash": "x"}],
                          waiting=[{"gid": "p", "status": "paused"}])
        h.tor_rotate(now=0)
        self.assertEqual(h.tor_rotate(now=9999), [])

    def test_dropped_connection_is_tried_again_three_times(self):
        h = self.h
        d = {"gid": "g1", "status": "error", "errorCode": "6", "dir": "/w", "files": [{"path": "/w/a.mkv", "uris": [{"uri": "https://dl/a"}]}]}
        gone = {"gid": "g9", "status": "error", "errorCode": "3", "dir": "/w", "files": [{"path": "/w/b.mkv", "uris": [{"uri": "https://dl/b"}]}]}
        h.aria = a = FakeAria(stopped=[d, gone])
        now = 1000
        for n in range(1, 5):
            got = h.tor_auto_retry(now=now)
            self.assertEqual(got, 1 if n <= 3 else 0)
            self.assertEqual(h.tor_auto_retry(now=now + 10), 0)  # not again within five minutes
            if got:
                d["gid"] = [c for c in a.calls if c[0] == "aria2.addUri"][-1] and "new%d" % (max(
                    i for i, c in enumerate(a.calls) if c[0] == "aria2.addUri") + 1)
            now += 400
        self.assertEqual(len([c for c in a.calls if c[0] == "aria2.addUri"]), 3)  # the "not found" one never


class Screen(unittest.TestCase):
    """The 2.0 Downloads page: failed and cut-short downloads, Retry all."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        store = self.store = {}
        d.load_cache = lambda path: dict(store.get(os.path.basename(path), {}))
        d.save_cache = lambda path, v, verify=True: store.__setitem__(os.path.basename(path), dict(v)) or True
        test = self
        self.calls, self.screens, self.picks, self.ran = [], [], [], []

        class Phone(object):
            def call(self, path, body=None):
                test.calls.append((path, body))
                if path == "/tor/jobs":
                    return {"installed": True, "jobs": [
                        {"id": "q1", "name": "Queued one", "state": "waiting", "size": 10, "pct": 0},
                        {"id": "q2", "name": "Queued two", "state": "waiting", "size": 10, "pct": 0},
                        {"id": "p1", "name": "Lonely", "state": "active", "size": 10, "pct": 0, "peers": 0},
                        {"id": "f1", "name": "Broken", "state": "error", "error": "timed out"},
                        {"id": "s1", "name": "short.rar", "kind": "Real-Debrid", "state": "complete", "size": 50}]}
                return {"ok": 1, "id": "again"}
        d._phone_quiet = lambda dlg=None: Phone()
        sys.modules["xbmc"].executebuiltin = self.ran.append
        sys.modules["xbmc"].sleep = lambda ms: None
        sys.modules["xbmcvfs"].exists = lambda p: False
        store["rd_phone.json"] = {"files": {"s1": {"url": "https://dl/short", "name": "short.rar", "size": 80, "group": "G"}}}
        store["rd_jobs.json"] = {"jobs": [{"id": "b1", "url": "u", "name": "here.mkv", "size": 100, "got": 40,
                                           "folder": "E:/RD/", "state": "failed", "error": "the connection dropped"}]}

        class Dlg(object):
            def select(self, heading, rows, **kw):
                test.screens.append((heading, rows))
                want = test.picks.pop(0) if test.picks else None
                return next((i for i, r in enumerate(rows) if want and r.startswith(want)), -1)

            def ok(self, *a):
                test.screens.append(("ok", a))
        self.dlg = Dlg()

        from unittest import mock
        for p_ in (mock.patch.object(sys.modules["xbmcgui"], "Dialog", create=True, new=lambda: None),
                   mock.patch.object(d.screens, "Friendly", new=lambda dlg: self.dlg)):
            p_.start()
            self.addCleanup(p_.stop)
        d.bt_jobs = lambda phone=None: []
        d._bt_clients = lambda: []
        self.ui = {"phone": Phone(), "phone_at": 1e18, "dl": {}}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_short_file_and_failed_ones_are_failed(self):
        entries, ok, _ = self.d.ui_entries(self.ui["phone"])
        self.assertTrue(ok)
        by = dict((j["id"], j) for s, j in entries if s == "phone")
        self.assertTrue(by["s1"]["short"])
        self.assertEqual(by["s1"]["state"], "error")
        self.assertEqual(by["f1"]["state"], "error")

    def test_retry_all_failed(self):
        self.picks = ["Try them all again"]  # 2.1.0: Failed... asks try again / remove
        self.d.ui_downloads_button(self.ui, "retry")
        self.assertIn(("/tor/retry", {"all": True}), self.calls)            # the phone's failed torrent
        self.assertIn(("/tor/add", {"uri": "https://dl/short", "kind": "Real-Debrid", "group": "G", "out": "short.rar"}),
                      self.calls)                                              # the short Real-Debrid file, again
        self.assertEqual(self.store["rd_jobs.json"]["jobs"][0]["state"], "queued")  # the one on this device
        self.assertTrue(any("action=rd_resume" in r for r in self.ran))


if __name__ == "__main__":
    unittest.main()


class MovePicked(unittest.TestCase):
    """Moving single finished downloads: a list row finds its file or folder, and only picked items are sorted."""

    def test_entry_for_job_and_top_entry(self):
        d = load_default(os.path.join(tempfile.mkdtemp(), "data"))
        entries = [("Torrents", "Show.S01E01.mkv"), ("Torrents", "Film (2020)"), ("Torrents", "Film (2020) (2)"),
                   ("Real-Debrid", "Album")]
        self.assertEqual(d.entry_for_job(entries, {"name": "show.s01e01.mkv", "kind": "Torrents"}), entries[0])
        self.assertEqual(d.entry_for_job(entries, {"name": "Album", "kind": "Real-Debrid"}), entries[3])
        self.assertIsNone(d.entry_for_job(entries, {"name": "Album", "kind": "Torrents"}))
        self.assertEqual(d.entry_for_job(entries, {"name": "Film (2020)", "kind": "Torrents"}), entries[1])
        self.assertEqual(d._top_entry("dav://p/Torrents/Film (2020)/a/b.mkv", "dav://p/Torrents"), "film (2020)")
        self.assertEqual(d._top_entry("dav://p/Other/x.mkv", "dav://p/Torrents/"), "")


class RdStatus(unittest.TestCase):
    def test_each_place(self):
        s = q.rd_status
        self.assertEqual(s("Album (2025)", phone=[("Album (2025)", {"state": "active", "pct": 40.5})]),
                         "Downloading to the phone - 40%")
        self.assertEqual(s("Album", phone=[("album", {"state": "waiting"})]), "Queued on the phone")
        self.assertEqual(s("Film.2020.mkv", on_phone=["Film.2020.mkv"]), "On the phone - not moved yet")
        self.assertEqual(s("Film.2020.mkv", moved=["Film.2020.mkv"]), "In your library")
        self.assertEqual(s("X", box=[{"group": "X", "state": "done"}]), "Downloaded to the Xbox")
        self.assertEqual(s("X", queued=["X"]), "Waiting for Real-Debrid, then downloads by itself")
        self.assertEqual(s("Never seen"), "")


class ListControlArgs(unittest.TestCase):
    def test_controllist_uses_kodis_underscored_names(self):
        # Kodi's ControlList raises on itemTextXOffset/alignmentY, which forced the plain list (1.65.0-1.65.3)
        import inspect, re as _re
        src = open(os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter", "screens.py")).read()
        self.assertFalse(_re.search(r"[^_](itemTextXOffset|alignmentY)=", src))
