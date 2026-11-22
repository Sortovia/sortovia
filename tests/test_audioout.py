"""Save the sound: a video's sound copied out as it is, with no ffmpeg (Kodi has none). The test videos are made
with ffmpeg when it's installed; the sound packets must come out byte for byte the same, and take tags."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import audioout  # noqa: E402
import musictags  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


def packets(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-c", "copy", "-f", "framemd5", "-"],
                       capture_output=True, text=True).stdout
    return [line.split(",")[4].strip() for line in r.splitlines() if line and not line.startswith("#")]


class Names(unittest.TestCase):
    def test_guess(self):
        self.assertEqual(audioout.guess("Skrillex - Bangarang (Official Audio) [YJVmu6yttiw].mp4"),
                         ("Skrillex", "Bangarang"))
        self.assertEqual(audioout.guess("lesson one.mkv"), ("", "lesson one"))


@unittest.skipUnless(FFMPEG, "needs ffmpeg to make the test videos")
class Copy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, True)

    def make(self, name, audio, video="mpeg4"):
        path = os.path.join(self.dir, name)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x48:rate=5",
                        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "2",
                        "-c:v", video, "-c:a", audio, path], check=True)
        return path

    def copy(self, src):
        with open(src, "rb") as f:
            def read_at(pos, n):
                f.seek(pos)
                return f.read(n)
            size = os.path.getsize(src)
            info = audioout.probe(read_at, size)
            if not info["ext"]:
                return info, None
            out = src + ".out" + info["ext"]
            with open(out, "wb") as o:
                audioout.extract(read_at, size, o)
            return info, out

    def check(self, name, audio, ext):
        src = self.make(name, audio)
        info, out = self.copy(src)
        self.assertEqual(info["ext"], ext)
        self.assertTrue(packets(src))
        self.assertEqual(packets(out), packets(src))
        musictags.write_fields(out, {"artist": "A", "title": "T", "genre": "Dubstep"}, os.path.join(self.dir, "u"))
        self.assertEqual(musictags.read_all(out).get("genre"), "Dubstep")

    def test_mp4_aac(self):
        self.check("a.mp4", "aac", ".m4a")

    def test_mp4_mp3(self):
        self.check("b.mp4", "libmp3lame", ".mp3")

    def test_mp4_alac(self):
        self.check("c.mp4", "alac", ".m4a")

    def test_mkv_aac(self):
        self.check("d.mkv", "aac", ".m4a")

    def test_mkv_mp3(self):
        self.check("e.mkv", "libmp3lame", ".mp3")

    def test_mkv_flac(self):
        self.check("f.mkv", "flac", ".flac")

    def test_opus_needs_the_app(self):
        info, out = self.copy(self.make("g.mkv", "libopus"))
        self.assertEqual((info["codec"], out), ("opus", None))
        with self.assertRaises(audioout.Unsupported):
            audioout.extract(lambda p, n: open(os.path.join(self.dir, "g.mkv"), "rb").read()[p:p + n],
                             os.path.getsize(os.path.join(self.dir, "g.mkv")), None)


if __name__ == "__main__":
    unittest.main()
