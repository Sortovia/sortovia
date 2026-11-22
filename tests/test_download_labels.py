import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import dlqueue  # noqa: E402
import torclients  # noqa: E402


class Labels(unittest.TestCase):
    def test_destination_names(self):
        self.assertEqual(dlqueue.dest_short("G:/"), "G:\\")
        self.assertEqual(dlqueue.dest_short("G:"), "G:\\")
        self.assertEqual(dlqueue.dest_short("G:/Music/"), "Music")
        self.assertEqual(dlqueue.move_label(""), "Move")
        self.assertEqual(dlqueue.move_label("G:/"), "Move to G:\\")

    def test_downloading_says_percent(self):
        j = {"state": "active", "name": "A", "size": 0, "pct": 42, "speed": 1e6, "peers": 3, "seeds": 1}
        self.assertIn("42%", torclients.job_lines(j)[1])

    def test_gave_up_says_when_and_how_often(self):
        j = {"state": "gaveup", "name": "A", "when": 1763132700, "times": 2}
        s = torclients.job_lines(j)[1]
        self.assertIn("tried 3x", s)
        self.assertIn("put aside 2 times", s)
        self.assertRegex(s, r"last try [A-Z][a-z]{2} \d+, \d+:\d\d [AP]M")

    def test_old_record_defaults(self):
        s = dlqueue.gaveup_note({"state": "gaveup"})
        self.assertIn("put aside 1 time", s)
        self.assertIn("not known", s)

    def test_done_marked_and_moved(self):
        keys = {dlqueue._key("Album One")}
        n, s = dlqueue.mark_done("Album One", "Done - in Download/Torrents", keys)
        self.assertTrue(n.startswith(dlqueue.DONE_TAG))
        self.assertTrue(s.endswith("moved to the library"))
        n, s = dlqueue.mark_done("Other", "Done", keys)
        self.assertTrue(s.endswith("not moved yet"))
        n, s = dlqueue.mark_done("Vid", "Done", (), moves=False)
        self.assertEqual(s, "Done")


if __name__ == "__main__":
    unittest.main()


class Nov15Labels(unittest.TestCase):
    def test_xbox_drive(self):
        self.assertEqual(dlqueue.move_label("win-lib://removable/D:\\"), "Move to D:\\")

    def test_short_status(self):
        self.assertEqual(dlqueue.short_status("On this device - Failed at 40% - dropped"), "Failed at 40%")
        self.assertEqual(dlqueue.short_status("Downloading - 42% - 1.2 MB/s"), "Downloading 42%")
        self.assertEqual(dlqueue.short_status("Queued - starts when one ahead of it finishes"), "Queued")
        self.assertEqual(dlqueue.short_status("Done - in Download/Torrents - not moved yet"), "Downloaded, not moved yet")
