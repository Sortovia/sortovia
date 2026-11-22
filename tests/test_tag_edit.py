"""Tag Studio > Edit tags: a typed change is written into the song (through a temp copy) and Undo puts it back."""
import os
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402


def mp3(frames):
    body = b""
    for name, text in frames:
        raw = b"\x03" + text.encode("utf-8")
        body += name.encode() + struct.pack(">I", len(raw)) + b"\x00\x00" + raw
    n = len(body)
    return b"ID3\x03\x00\x00" + bytes([(n >> 21) & 127, (n >> 14) & 127, (n >> 7) & 127, n & 127]) + body + \
        b"\xff\xfb\x90\x00" + b"\x55" * 4000


class Dlg:
    def __init__(self, picks, typed):
        self.picks, self.typed, self.said = list(picks), list(typed), []

    def browseMultiple(self, *a):
        return self.files

    def select(self, heading, rows, **kw):
        return self.picks.pop(0) if self.picks else -1

    def input(self, label, start=""):
        return self.typed.pop(0)

    def yesno(self, *a, **kw):
        return True

    def ok(self, *a):
        self.said.append(a[-1])


class EditTags(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        d = self.d = load_default(os.path.join(self.tmp, "data"))
        os.makedirs(os.path.join(self.tmp, "data"), exist_ok=True)

        def read(p):
            with open(p, "rb") as f:
                return f.read()

        def write(p, data):
            with open(p, "wb") as f:
                f.write(data)
            return True
        d.backup._read, d.backup._write = read, write
        store = {}
        d.load_cache = lambda path: dict(store.get(os.path.basename(path), {}))
        d.save_cache = lambda path, v, verify=True: store.__setitem__(os.path.basename(path), dict(v)) or True
        real = d.xbmcvfs.translatePath
        d.xbmcvfs.translatePath = lambda p: os.path.join(self.tmp, "temp-" + p.rsplit("/", 1)[-1]) \
            if p.startswith("special://temp") else real(p)
        d.xbmcvfs.delete = lambda p: os.path.exists(p) and os.remove(p)

        class Bar:
            def create(self, *a):
                pass

            def update(self, *a):
                pass

            def close(self):
                pass
        d.xbmcgui.DialogProgress = Bar
        self.song = os.path.join(self.tmp, "song.mp3")
        with open(self.song, "wb") as f:
            f.write(mp3([("TIT2", "Old Title"), ("TPE1", "Someone")]))

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def test_change_title_and_genre_then_undo(self):
        import musictags
        labels = [f for f, _ in self.d.TAG_LABELS]
        dlg = Dlg([labels.index("title"), labels.index("genre"), len(labels)], ["New Title", "Dubstep"])
        dlg.files = [self.song]
        self.d.tag_editor(dlg)
        t = musictags.read_all(self.song)
        self.assertEqual((t["title"], t["genre"], t["artist"]), ("New Title", "Dubstep", "Someone"))
        self.assertIn("Saved 1 of 1", dlg.said[-1])
        self.d.tag_undo(dlg)
        t = musictags.read_all(self.song)
        self.assertEqual((t["title"], t["genre"]), ("Old Title", ""))
        self.assertIn("1 song", dlg.said[-1])


if __name__ == "__main__":
    unittest.main()
