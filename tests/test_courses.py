"""Courses (Lynda, Udemy, '... in Ableton Live (Level I)') go to Tutorials whole; an archive with videos isn't an album."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import dlqueue  # noqa: E402
import sortlib  # noqa: E402


class CourseTests(unittest.TestCase):
    def test_lynda_folder(self):
        self.assertEqual(sortlib.course_of("/Download/Real-Debrid/Lynda - Programming Beats in Ableton Live 9/Exercise Files/Audio Loops"),
                         ("Ableton Live", "Programming Beats in Ableton Live 9", ["Exercise Files", "Audio Loops"]))

    def test_level_course_and_repeated_name(self):
        self.assertEqual(sortlib.course_of("/Real-Debrid/Electronic Music Production in Ableton Live (Level I)/"
                                           "Electronic Music Production in Ableton Live (Level I)/"),
                         ("Ableton Live", "Electronic Music Production in Ableton Live (Level I)", []))

    def test_release_name_cleaned(self):
        self.assertEqual(sortlib.course_of("/x/Lynda.com.Songwriting.in.Ableton.Live-QUASAR/")[1], "Songwriting in Ableton Live")

    def test_music_and_tv_are_not_courses(self):
        for f in ("/Download/Torrents/Skrillex - Recess [2014]", "/Download/Torrents/Excision",
                  "/BiglyBT/Its.Always.Sunny.in.Philadelphia.S09.WEBRip.x264-ION10",
                  "/Real-Debrid/Pretty Lights - A Color Map Of The Sun 2013 Electronic 320kbps", "/Tutorials/AutoCAD"):
            self.assertIsNone(sortlib.course_of(f), f)

    def test_tracker_notes(self):
        self.assertTrue(sortlib.course_junk("Torrent Downloaded from FirstUploads.net.txt"))
        self.assertTrue(sortlib.course_junk("quasar.nfo"))
        self.assertFalse(sortlib.course_junk("Read Me.txt"))
        self.assertFalse(sortlib.course_junk("Programming Beats.als"))

    def test_archive_with_videos_is_not_an_album(self):
        urls = ["a/Exercise Files/Dubstep.wav", "a/01_01_intro.mov"]
        self.assertEqual(dlqueue.unpack_plan(urls, "stage/", tuple(sortlib.MUSIC), tuple(sortlib.VIDEO)), [])
        self.assertTrue(dlqueue.unpack_plan(["a/1.mp3", "a/2.mp3"], "stage/", tuple(sortlib.MUSIC), tuple(sortlib.VIDEO)))


if __name__ == "__main__":
    unittest.main()
