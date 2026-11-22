"""Tickets fixed since 2.0 that had no test: Home's downloads, the queue held through a missed answer, moved names,
auto-move note, damaged archives, extras folders that aren't shows, Move now with encoded names, the ticked-menu
batch, Remove all failed, the library rows, gone jobs, and the 2.1.0 core-window items on the page loop."""
import os
import shutil
import sys
import tempfile
import time
import unittest
from urllib.parse import quote

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
import dlview  # noqa: E402
from test_library_folders import load_default  # noqa: E402


class Dlg(object):
    def __init__(self, picks=(), yes=True):
        self.picks, self.yes, self.log = list(picks), yes, []

    def select(self, title, labels, *a, **k):
        self.log.append(("select", title, list(labels)))
        return self.picks.pop(0) if self.picks else -1

    def yesno(self, *a, **k):
        self.log.append(("yesno", a))
        return self.yes

    def ok(self, *a, **k):
        self.log.append(("ok", a))
        return True


class Home(object):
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
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.d = load_default(os.path.join(self.tmp, "data"))
        self.store = {}
        self.d.load_cache = lambda p: dict(self.store.get(p, {}))
        self.d.save_cache = lambda p, c, verify=True: self.store.__setitem__(p, dict(c)) or True
        self.home = Home()
        self.d.home = lambda: self.home


class HomeAndQueue(Base):
    def test_home_shows_downloading_then_waiting_only(self):
        es = [("phone", {"state": "complete", "name": "d"}), ("phone", {"state": "waiting", "name": "w"}),
              ("phone", {"state": "error", "name": "f"}), ("phone", {"state": "active", "name": "a", "speed": 1, "peers": 2}),
              ("yt", {"state": "done"})]
        got = dlview.home_entries(es)
        self.assertEqual([e[1]["name"] for e in got], ["a", "w"])
        many = [("phone", {"state": "waiting", "name": str(i)}) for i in range(9)]
        self.assertEqual(len(dlview.home_entries(many, 4)), 4)

    def test_a_missed_answer_keeps_the_last_list_for_three_minutes(self):
        d = self.d
        d.UI_LAST.clear()
        self.assertEqual(d._ui_last("tor", [1]), [1])
        self.assertEqual(d._ui_last("tor", None), [1])  # one miss: still the last list
        d.UI_LAST["tor"] = (time.time() - d.UI_GRACE - 1, [1])
        self.assertIsNone(d._ui_last("tor", None))  # a long silence: gone
        self.assertEqual(d._ui_last("tor", []), [])  # an empty answer is an answer
        self.assertEqual(d._ui_last("tor", None), [])

    def test_never_heard_from_gives_none(self):
        self.d.UI_LAST.clear()
        self.assertIsNone(self.d._ui_last("yt", None))


class Moved(Base):
    def test_was_moved_matches_name_folder_file_and_encoding(self):
        d = self.d
        moved = set(d.dlqueue_keys(["Euphoria S02", "Some Show #1"]))
        self.assertTrue(d._was_moved(("phone", {"name": "x", "folder": "Euphoria S02"}), moved))
        self.assertTrue(d._was_moved(("phone", {"name": "Some Show #1"}), moved))
        self.assertTrue(d._was_moved(("yt", {"file": "C:\\a\\Some Show #1"}), moved))
        self.assertFalse(d._was_moved(("phone", {"name": "Other"}), moved))

    def test_moved_names_are_decoded(self):
        self.store[self.d.data_file(self.d.MOVED)] = {"names": {quote("Some Show #1"): 1}}
        self.assertEqual(self.d.moved_names(), ["Some Show #1"])

    def test_library_rows_hide_listed_hidden_and_old(self):
        d = self.d
        now = 1000000.0
        self.store[d.data_file(d.RECENT)] = {"items": [
            {"name": "Old", "kind": "TV", "t": now - 48 * 3600}, {"name": "Fresh", "kind": "TV", "t": now - 60},
            {"name": "Listed", "kind": "TV", "t": now - 60}, {"name": "Hid", "kind": "TV", "t": now - 60}]}
        self.store[d.data_file(d.UI_FILE)] = {"lib_hidden": {"Hid": now}}
        listed = [("phone", {"name": "Listed", "state": "waiting"})]
        out = d.ui_moved_entries(listed, now=now)
        self.assertEqual([j["name"] for _, j in out], ["Fresh"])
        self.assertEqual(dlview.filter_of(out[0]), "done")

    def test_clear_finished_hides_what_was_listed_so_far(self):
        d = self.d
        now = time.time()
        self.store[d.data_file(d.RECENT)] = {"items": [{"name": "Fresh", "kind": "TV", "t": now - 60}]}
        d.ui_hide_moved()
        self.assertEqual(d.ui_moved_entries([]), [])

    def test_take_it_off_this_list(self):
        d = self.d
        now = time.time()
        self.store[d.data_file(d.RECENT)] = {"items": [{"name": "Fresh", "kind": "TV", "t": now - 60}]}
        e = d.ui_moved_entries([])[0]
        self.assertTrue(d.dl_do(Dlg(), None, e, "remove_keep"))
        self.assertEqual(d.ui_moved_entries([]), [])

    def test_in_library_rows_only_offer_taking_them_off(self):
        self.assertEqual([a for a, _ in dlview.actions(("lib", {"name": "x"}))], ["details", "remove_keep"])
        self.assertEqual(dlview.filter_of(("lib", {})), "done")


class AutoNote(Base):
    def test_off_says_nothing(self):
        self.store[self.d.data_file(self.d.AUTOSORT)] = {"off": True}
        self.assertEqual(self.d.auto_note(), "")

    def test_nothing_moved_yet_and_next_look(self):
        d = self.d
        self.assertEqual(d.auto_note(), "Auto move: nothing moved yet")
        self.home.setProperty(d.PROP_AUTO_NEXT, str(int(time.time()) + 600))
        self.assertIn("next look", d.auto_note())

    def test_moved_n_at_time(self):
        d = self.d
        self.home.setProperty(d.PROP_AUTO_LAST, "%d|3" % int(time.time()))
        self.assertIn("moved 3 at ", d.auto_note())


class DamagedArchives(Base):
    def test_a_finished_download_with_a_bad_archive_is_failed(self):
        d = self.d
        jobs = [{"state": "complete", "kind": "Torrents", "folder": "Zeds", "name": "Zeds"},
                {"state": "complete", "kind": "Torrents", "folder": "Fine", "name": "Fine"}]
        out = d.mark_bad_archives(jobs, {"Torrents/Zeds": "bad rar"})
        self.assertEqual(dlview.filter_of(("phone", out[0])), "failed")
        self.assertTrue(out[0]["damaged"])
        self.assertEqual(dlview.filter_of(("phone", out[1])), "done")
        self.assertEqual(jobs[0]["state"], "complete")  # the phone's own list untouched

    def test_damaged_has_no_retry_but_both_removes(self):
        d = self.d
        j = d.mark_bad_archives([{"state": "complete", "kind": "Torrents", "folder": "Z", "name": "Z"}],
                                {"Torrents/Z": "x"})[0]
        k = [a for a, _ in dlview.actions(("phone", j))]
        self.assertNotIn("retry", k)
        self.assertEqual(k[-2:], ["remove_keep", "remove_delete"])
        self.assertIn("error", k)

    def test_nothing_bad_changes_nothing(self):
        jobs = [{"state": "complete"}]
        self.assertIs(self.d.mark_bad_archives(jobs, {}), jobs)


class NotAShow(Base):
    def test_extras_folders_are_wrong_shows(self):
        d = self.d
        shows = [{"tvshowid": 1, "label": "AFV", "file": "D:\\TV\\Videos\\", "episode": 5},
                 {"tvshowid": 2, "label": "Real", "file": "D:\\TV\\Real Show\\", "episode": 5}]
        out = d.wrong_shows(shows, d._lib_key("D:\\TV\\"))
        self.assertEqual([(s["tvshowid"], why) for s, why in out], [(1, d.GENERIC_SHOW)])

    def test_regex(self):
        for n in ("Videos", "extras", "NCOP", "Bonus Features"):
            self.assertTrue(self.d.NOT_A_SHOW_RE.match(n), n)
        for n in ("Videos of Cats", "Extras Show"):
            self.assertFalse(self.d.NOT_A_SHOW_RE.match(n), n)


class MoveNow(Base):
    def run_move(self, name, listing):
        d = self.d
        d._phone_dav = lambda: "dav://phone/"
        d.xbmcvfs.listdir = lambda p: ([], listing)
        got = []
        d.move_picked = lambda dlg, items: got.append(items)
        dlg = Dlg()
        d.ui_move_now(dlg, ("phone", {"kind": "Torrents", "folder": name, "name": name, "state": "complete"}))
        return got, dlg

    def test_percent_encoded_listing_matches(self):
        got, dlg = self.run_move("Show #1 [x]", [quote("Show #1 [x]")])
        self.assertEqual(got, [[("Torrents", quote("Show #1 [x]"))]])

    def test_look_alike_characters_match(self):
        got, _ = self.run_move("A | B", ["A \uff5c B"])
        self.assertEqual(got, [[("Torrents", "A \uff5c B")]])

    def test_missing_says_so(self):
        got, dlg = self.run_move("Nope", ["Other"])
        self.assertEqual(got, [])
        self.assertEqual(dlg.log[0][0], "ok")


class Batches(Base):
    def test_ticked_menu_offers_what_fits_and_untick(self):
        d = self.d
        d.moved_names = lambda: []
        dlg = Dlg(picks=[-1])
        d.ui_ticked_menu(dlg, None, [("yt", {"state": "paused", "id": 1}), ("yt", {"state": "done", "id": 2})])
        labels = dlg.log[0][2]
        self.assertEqual(labels[0], dlview.LABELS["move"])
        self.assertEqual(labels[-1], "Untick them all")
        self.assertIn(dlview.LABELS["remove_delete"], labels)
        self.assertNotIn(dlview.LABELS["pause"], labels)

    def test_untick_returns_true_so_ticks_clear(self):
        d = self.d
        d.moved_names = lambda: []
        dlg = Dlg(picks=[3])  # move, resume, remove_keep... pick last (untick)
        n = len(dlview.common_actions([("yt", {"state": "paused", "id": 1})]))
        dlg.picks = [n]
        self.assertTrue(d.ui_ticked_menu(dlg, None, [("yt", {"state": "paused", "id": 1})]))

    def test_delete_asks_once_for_the_batch(self):
        d = self.d
        calls = []
        d.dl_do = lambda dlg, phone, e, act, ask=True: calls.append((act, ask)) or True
        d.toast = lambda *a, **k: None
        dlg = Dlg()
        es = [("yt", {"state": "paused", "id": i}) for i in range(3)]
        d.dl_do_many(dlg, None, es, "remove_delete", set())
        self.assertEqual([c[0] for c in dlg.log], ["yesno"])
        self.assertEqual(calls, [("remove_delete", False)] * 3)

    def test_delete_cancelled_does_nothing(self):
        d = self.d
        calls = []
        d.dl_do = lambda *a, **k: calls.append(a)
        dlg = Dlg(yes=False)
        self.assertFalse(d.dl_do_many(dlg, None, [("yt", {"state": "paused", "id": 1})], "remove_delete", set()))
        self.assertEqual(calls, [])

    def test_an_action_that_doesnt_fit_is_skipped(self):
        d = self.d
        calls = []
        d.dl_do = lambda dlg, phone, e, act, ask=True: calls.append(e[1]["id"]) or True
        d.toast = lambda *a, **k: None
        es = [("yt", {"state": "paused", "id": 1}), ("yt", {"state": "done", "id": 2})]
        d.dl_do_many(Dlg(), None, es, "resume", set())
        self.assertEqual(calls, [1])

    def test_remove_all_failed_keep_goes_through_every_one(self):
        d = self.d
        calls = []
        d.dl_do = lambda dlg, phone, e, act, ask=True: calls.append((e[1]["id"], act, ask)) or True
        d.toast = lambda *a, **k: None
        bad = [("phone", {"state": "error", "id": "a", "name": "a"}), ("yt", {"state": "failed", "id": "b"})]
        d.dl_do_many(Dlg(), None, bad, "remove_keep")
        self.assertEqual(calls, [("a", "remove_keep", False), ("b", "remove_keep", False)])

    def test_problems_are_one_message_at_the_end(self):
        d = self.d
        d.toast = lambda *a, **k: None

        def fails(dlg, phone, e, act, ask=True):
            dlg.ok("Sortovia", "The phone couldn't try again: busy")
            return False
        d.dl_do = fails
        dlg = Dlg()
        es = [("yt", {"state": "paused", "id": 1}), ("yt", {"state": "paused", "id": 2})]
        d.dl_do_many(dlg, None, es, "resume", set())
        oks = [x for x in dlg.log if x[0] == "ok"]
        self.assertEqual(len(oks), 1)
        self.assertIn("0 of 2", oks[0][1][1])
        self.assertEqual(oks[0][1][1].count("busy"), 1)


class BoxJobs(Base):
    """Real-Debrid downloads on this Xbox are in the list too; a batch (Remove all failed, ticked) must work on
    them as it does on the phone's."""
    def test_remove_keep_takes_a_box_job_off_its_own_list(self):
        d = self.d
        removed, helper = [], []

        class Jobs(object):
            def remove(self, jid=None, states=None):
                removed.append(jid)

            def retry(self, jid=None):
                return 1
        d.rd_jobs = lambda: Jobs()

        class Phone(object):
            def call(self, path, body=None):
                helper.append(path)
                return {}
        d.xbmc.executebuiltin = lambda *a: None
        job = {"id": "j1", "name": "f.mkv", "folder": "D:/x/", "state": "failed", "error": "e"}
        d.dl_do(Dlg(), Phone(), ("box", job), "remove_keep", ask=False)
        self.assertEqual(removed, ["j1"])
        self.assertEqual(helper, [])  # never asked the phone about an Xbox download


class DlDo(Base):
    def setUp(self):
        Base.setUp(self)
        import torclients
        self.acts = []
        self.d.toast = lambda *a, **k: None
        real = torclients.act
        torclients.act = lambda c, ids, what, phone=None, **kw: self.acts.append((c["kind"], ids, what, kw))
        self.addCleanup(setattr, torclients, "act", real)

    def test_phone_queue_actions_go_to_the_helper(self):
        e = ("phone", {"state": "waiting", "id": "g1", "name": "x"})
        for act in ("start_now", "queue_top", "queue_up", "queue_down", "queue_bottom", "resume"):
            self.assertTrue(self.d.dl_do(Dlg(), object(), e, act))
        self.assertEqual([a[2] for a in self.acts], ["start_now", "queue_top", "queue_up", "queue_down",
                                                      "queue_bottom", "resume"])
        self.assertEqual(self.acts[0][:2], ("helper", ["g1"]))

    def test_bt_goes_to_its_own_client_with_its_own_id(self):
        self.d._bt_client = lambda name: {"kind": "transmission", "name": name}
        e = ("bt", {"state": "active", "client": "BiglyBT", "tid": 7, "name": "x", "peers": 1, "speed": 1})
        self.d.dl_do(Dlg(), object(), e, "recheck")
        self.assertEqual(self.acts, [("transmission", [7], "recheck", {})])

    def test_remove_delete_asks_first_and_no_leaves_it(self):
        e = ("phone", {"state": "waiting", "id": "g1", "name": "x"})
        self.assertFalse(self.d.dl_do(Dlg(yes=False), object(), e, "remove_delete"))
        self.assertEqual(self.acts, [])
        self.assertTrue(self.d.dl_do(Dlg(yes=True), object(), e, "remove_delete"))
        self.assertEqual(self.acts[0][2], "remove_delete")

    def test_remove_keep_never_asks(self):
        e = ("phone", {"state": "waiting", "id": "g1", "name": "x"})
        dlg = Dlg()
        self.d.dl_do(dlg, object(), e, "remove_keep")
        self.assertEqual(dlg.log, [])
        self.assertEqual(self.acts[0][2], "remove_keep")

    def test_a_failure_is_told_not_raised(self):
        import torclients
        def boom(*a, **k):
            raise RuntimeError("phone said no")
        torclients.act = boom
        dlg = Dlg()
        self.assertFalse(self.d.dl_do(dlg, None, ("phone", {"state": "waiting", "id": "g", "name": "x"}), "pause"))
        self.assertEqual(dlg.log[0][0], "ok")


class GoneJobs(Base):
    def test_gone_done_jobs_are_not_listed(self):
        d = self.d
        d._phone_tor_jobs = lambda phone: ([{"id": "a", "state": "complete", "gone": True, "name": "a"},
                                            {"id": "b", "state": "complete", "name": "b"},
                                            {"id": "c", "state": "active", "gone": True, "name": "c"}], "")
        d.bt_jobs = lambda phone=None: []
        d.rd_phone_sizes = lambda keep=(): {}
        d.rd_jobs = lambda: type("J", (), {"all": lambda s: []})()
        d.saved_link = lambda n: ""
        d.remember_links = lambda jobs: None
        d.ui_moved_entries = lambda entries, now=None: []

        class Phone(object):
            def call(self, path, body=None):
                return {"jobs": [{"id": 1, "state": "done", "gone": True}, {"id": 2, "state": "done"}]}
        entries, ok, _ = d.ui_entries(Phone())
        self.assertEqual(sorted(str(j["id"]) for s, j in entries if s in ("phone", "yt")), ["2", "b", "c"])


class VideoStarts(unittest.TestCase):
    """C7: the window stays open now, so it quits when a video starts playing (not when one already was)."""
    def window(self, playing):
        import shell
        from test_shell import fake_kodi
        saved = dict((k, sys.modules.get(k)) for k in ("xbmcgui", "xbmc"))
        self.addCleanup(lambda: [sys.modules.__setitem__(k, v) if v else sys.modules.pop(k, None)
                                 for k, v in saved.items()])
        gui, xbmc = fake_kodi()
        xbmc.getCondVisibility = lambda c: playing[0]
        sys.modules["xbmcgui"], sys.modules["xbmc"] = gui, xbmc
        return shell.Window()

    def test_a_video_starting_quits(self):
        playing = [False]
        w = self.window(playing)
        self.assertEqual(w.wait(0.2), ("tick",))
        playing[0] = True
        self.assertEqual(w.wait(5), ("quit", "video"))  # so the video stays full screen

    def test_a_video_already_playing_doesnt(self):
        w = self.window([True])
        self.assertEqual(w.wait(1.2), ("tick",))


class PageLoop(Base):
    def test_addon_xml_script_extension_is_first(self):
        import xml.etree.ElementTree as ET
        root = ET.parse(os.path.join(HERE, "..", "addon", "script.kodisorter", "addon.xml")).getroot()
        points = [e.get("point") for e in root.findall("extension")]
        self.assertEqual(points[0], "xbmc.python.script")


if __name__ == "__main__":
    unittest.main()
