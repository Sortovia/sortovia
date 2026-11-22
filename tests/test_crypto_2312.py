"""2.3.12: crypto and trading lessons get their own Tutorials/Crypto Trading folder, ahead of Claude, ChatGPT or
Python in the title, and Tidy YouTube folders re-files the ones already sorted into other Tutorials folders."""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))
sys.path.insert(0, HERE)
import sortlib  # noqa: E402
from test_library_folders import load_default  # noqa: E402

T = "D:/Tutorials/"
A = "Claude Crypto Trading Bot Review - How AI Trading Works.mp4"
B = "Crypto Trading Bot in Python For Coinbase.mp4"
C = "AI Trading Bot Guide - Build a Crypto Trading Bot in 10 Minutes.mp4"
TREE = {
    T: (["Claude", "Python", "Other", "Claude Code"], []),
    T + "Claude/": ([], [A, "Claude Projects explained.mp4"]),
    T + "Claude Code/": ([], ["Claude Code hooks tutorial.mp4"]),
    T + "Python/": (["Course"], [B, "Python lists for beginners.mp4"]),
    T + "Python/Course/": ([], ["1 crypto intro.mp4"]),
    T + "Other/": ([], [C, "Knitting basics tutorial.mp4"]),
}


def yt(name):
    return sortlib.plan_youtube(name, name.rsplit(".", 1)[0])[:-1]


class Rules(unittest.TestCase):
    def test_crypto_wins_over_claude_python_chatgpt(self):
        for n in (A, B, C, "I Gave AI $10,000 to Trade Crypto.mp4", "How To Use TradingView For Beginners.mp4",
                  "My Day Trading Strategy with ChatGPT Astra and AI Automation.mp4",
                  "I Set Up a Crypto Trading Bot with Claude Code (Crypto Live Trading Strategy).mp4"):
            self.assertEqual(yt(n), ("Tutorials", "Crypto Trading"), n)

    def test_not_crypto(self):
        self.assertEqual(yt("Claude Code tips and tricks.mp4"), ("Tutorials", "Claude Code"))
        self.assertNotEqual(yt("Pokemon card trading tips for beginners.mp4")[1:], ("Crypto Trading",))
        self.assertNotEqual(yt("Trading Places (1983) trailer.mp4")[1:], ("Crypto Trading",))


class Tidy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.d = load_default(os.path.join(tmp, "data"))
        self.d.load_cache = lambda p: {}

    def plan(self):
        def listdir(f):
            f = f.replace("\\\\", "/")
            if f not in TREE:
                raise OSError(f)
            return TREE[f]
        return dict((a.replace("\\\\", "/"), b.replace("\\\\", "/")) for a, b in self.d.yt_tidy_plan(T.rstrip("/"), "", "", listdir))

    def test_crypto_lessons_move_from_every_folder(self):
        p = self.plan()
        self.assertEqual(p[T + "Claude/" + A], T + "Crypto Trading/" + A)
        self.assertEqual(p[T + "Python/" + B], T + "Crypto Trading/" + B)
        self.assertEqual(p[T + "Other/" + C], T + "Crypto Trading/" + C)

    def test_everything_else_stays(self):
        p = self.plan()
        for kept in ("Claude/Claude Projects explained.mp4", "Python/Python lists for beginners.mp4",
                     "Python/Course/1 crypto intro.mp4", "Other/Knitting basics tutorial.mp4"):
            self.assertNotIn(T + kept, p, kept)
        self.assertNotEqual(p.get(T + "Claude Code/Claude Code hooks tutorial.mp4", "").rsplit("/", 2)[-2:-1], ["Claude Code"])


if __name__ == "__main__":
    unittest.main()
