"""2.3.22: a Real-Debrid torrent sent to the phone is never sent again (Prairie Kings S02 downloaded twice), the
Downloads filter picked stays picked, and the auto move says what it waits for."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


class Props(object):
    def __init__(self):
        self.p = {}

    def getProperty(self, k):
        return self.p.get(k, "")

    def setProperty(self, k, v):
        self.p[k] = v

    def clearProperty(self, k):
        self.p.pop(k, None)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = load_default(os.path.join(tempfile.mkdtemp(), "data"))
        self.props = Props()
        self.d.home = lambda: self.props
        self.d.remember_links = lambda items: None
        store = {}
        self.d.load_cache = lambda path: dict(store.get(path) or {})
        self.d.save_cache = lambda path, cache, verify=True: store.__setitem__(path, dict(cache)) or True
        self.logs = []
        self.d.log = self.logs.append
        self.d.toast = lambda *a, **k: self.logs.append("toast: %s" % a[0])


class WaitingList(Base):
    def test_an_old_copy_of_the_list_never_brings_a_sent_torrent_back(self):
        d = self.d
        d.rd_queue_save([{"id": "LAND", "name": "Prairie Kings S02", "folder": "F", "added": 1}])
        mine = []  # what a slow send collected while the background check handed it on
        d.rd_queue_save([i for i in d.rd_queue() if i["id"] != "LAND"])
        d.rd_sent(add="LAND")
        mine.append({"id": "NEW", "name": "Other", "folder": "F"})
        d.rd_queue_add(mine)
        self.assertEqual([i["id"] for i in d.rd_queue()], ["NEW"])

    def test_adding_twice_keeps_one(self):
        d = self.d
        d.rd_queue_add([{"id": "A", "name": "a", "folder": "F"}])
        d.rd_queue_add([{"id": "A", "name": "a", "folder": "F"}])
        self.assertEqual(len(d.rd_queue()), 1)
        self.assertTrue(d.rd_queue()[0]["added"] > 0)

    def test_sent_before_it_was_listed_again_is_not_sent_twice(self):
        d = self.d
        d.rd_sent(add="LAND")
        self.assertTrue(d.rd_already_sent({"id": "LAND", "added": 1}))  # an old entry written back
        self.assertTrue(d.rd_already_sent({"id": "LAND"}))  # one from before 2.3.22 (no time)
        self.assertFalse(d.rd_already_sent({"id": "LAND", "added": d.rd_sent()["LAND"] + 5}))  # asked again later
        self.assertFalse(d.rd_already_sent({"id": "OTHER", "added": 1}))


class PhoneSaysAlready(Base):
    def test_files_the_phone_has_already_are_not_counted_or_failed(self):
        d = self.d

        class Phone(object):
            def call(self, path, body):
                return {"id": "app-1", "already": True, "done": True}

        d._phone_quiet = lambda dlg: Phone()
        d.rd_phone_sizes = lambda add=None, keep=None: self.fail("an 'already' answer isn't a new download")
        self.assertIsNone(d.rd_download_on_phone(None, [("http://x/1", "E01.mkv", 5), ("http://x/2", "E02.mkv", 5)],
                                                 "Prairie Kings", auto=True))
        self.assertTrue(any("those 2 files" in x for x in self.logs), self.logs)


class HeldNote(Base):
    def test_a_folder_held_back_is_said_once_and_shown(self):
        d = self.d
        tor = [{"kind": "Real-Debrid", "state": "waiting", "folder": "Prairie.Kings.S02"} for _ in range(8)]
        todo = [("Real-Debrid", ["Prairie.Kings.S02", "Movie.2020"])]
        kept = d._rd_hold_back(todo, tor)
        self.assertEqual(kept, [("Real-Debrid", ["Movie.2020"])])
        d._note_held(todo, kept, tor)
        d._note_held(todo, kept, tor)
        self.assertEqual(self.props.getProperty(d.PROP_AUTO_HELD), "Prairie.Kings.S02 waits for 8 still downloading")
        self.assertEqual(len([x for x in self.logs if "waits for" in x]), 1)
        d._note_held(todo, todo, [])
        self.assertEqual(self.props.getProperty(d.PROP_AUTO_HELD), "")


class FilterStays(Base):
    def page(self, ui):
        import shell
        d = self.d
        d.set_badge = lambda *a, **k: None
        d.phone_space_note = lambda: ""
        d.auto_note = lambda: ""
        d.autosort_on = lambda: False
        d.moved_names = lambda: []
        return d.ui_downloads_page(ui, {}), shell

    def test_waiting_stays_picked_with_nothing_waiting(self):
        done = [("phone", {"id": "a%d" % i, "state": "complete", "name": "Done%d.mkv" % i, "size": 1}) for i in range(3)]
        ui = {"dl": {"shown": "all", "offset": 0}, "entries": done, "phone_ok": True, "fetched": 1, "focus": {}}
        self.d.ui_downloads_event(ui, None, ("click", "f:waiting"))
        page, _ = self.page(ui)
        self.assertEqual(ui["dl"]["shown"], "waiting")
        texts = [w.get("s") for w in page.widgets if w["key"] == "empty"]
        self.assertEqual(texts, ["Nothing waiting right now."])

    def test_finished_then_waiting_lists_the_waiting_ones(self):
        e = [("phone", {"id": "a%d" % i, "state": "complete", "name": "Done%d.mkv" % i, "size": 1}) for i in range(3)] + \
            [("phone", {"id": "w%d" % i, "state": "waiting", "name": "Wait%d.mkv" % i, "size": 1}) for i in range(2)]
        ui = {"dl": {"shown": "all", "offset": 0}, "entries": e, "phone_ok": True, "fetched": 1, "focus": {}}
        for key, want in (("f:done", ["Done0.mkv", "Done1.mkv", "Done2.mkv"]), ("f:waiting", ["Wait0.mkv", "Wait1.mkv"])):
            self.d.ui_downloads_event(ui, None, ("click", key))
            self.page(ui)
            import dlview
            self.assertEqual([dlview.name_of(x) for x in ui["dl"]["listed"]], want)


if __name__ == "__main__":
    unittest.main()
