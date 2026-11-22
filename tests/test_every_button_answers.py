"""2.3.22: every button on every page answers a press. A press that changes nothing, opens nothing and says
nothing looks broken on the Xbox ("clicking Waiting does nothing"), so this presses them all:
  - Home, Downloads and Search, with downloads in every state and with search results, ticked and not
  - every card on every group page (with every optional card on): it must open a page or an action that exists.
The only presses allowed to do nothing are the side bar's own page and the filter already chosen."""
import copy
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
from test_library_folders import load_default  # noqa: E402
from test_no_double_rd_2322 import Props  # noqa: E402

ADD = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))


class Rec(object):
    calls = []

    def __init__(self, *a, **k):
        pass

    def __getattr__(self, n):
        def f(*a, **k):
            Rec.calls.append(n)
            return {"select": -1, "contextmenu": -1, "multiselect": None, "input": "", "browse": ""}.get(n, False)
        return f


class Win(object):
    def __init__(self):
        self.hidden = 0

    def hide(self):
        self.hidden += 1

    def __getattr__(self, n):
        return lambda *a, **k: None


def job(i, state, name):
    return {"id": "app-%d" % i, "state": state, "name": name, "size": 100, "kind": "Real-Debrid", "folder": "G"}


class EveryButton(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = cls.d = load_default(os.path.join(tempfile.mkdtemp(), "data"))
        props = Props()
        d.home = lambda: props
        store = {}
        d.load_cache = lambda p: copy.deepcopy(store.get(p) or {})

        def save(p, c, verify=True):
            Rec.calls.append("save")
            store[p] = copy.deepcopy(c)
            return True
        d.save_cache = save
        d.set_badge = lambda *a, **k: None
        d.phone_space_note = lambda: ""
        d.moved_names = lambda: []
        import xbmc
        import xbmcgui
        xbmc.executebuiltin = lambda s: Rec.calls.append("builtin")
        xbmcgui.Dialog = xbmcgui.DialogProgress = Rec
        xbmcgui.DLG_YESNO_YES_BTN = 11
        d.ui_phone = lambda ui: None
        d.ui_run = lambda win, action, **a: Rec.calls.append("ui_run")
        d.do_action = lambda name: Rec.calls.append("do_action")
        d.toast = lambda *a, **k: Rec.calls.append("toast")
        d.ui_search_type = lambda ui, win: Rec.calls.append("type")
        d.ui_search_start = lambda ui, more=False: Rec.calls.append("search")

    def fresh_ui(self, shown="all", results=False, ticked=False, more=False):
        d = self.d
        entries = [("phone", job(1, "complete", "Done.mkv")), ("phone", job(2, "waiting", "Wait.mkv")),
                   ("phone", job(3, "active", "Act.mkv")), ("phone", job(4, "error", "Bad.mkv"))]
        st = d.ui_search_state()
        if results:
            rows = [{"key": "r%d" % i, "kind": "tor", "title": "Result %d" % i, "raw": {"title": "Result %d" % i}}
                    for i in range(3)]
            st.update(query="something", results=rows, shown=rows, more=more)
            if ticked:
                st["ticked"] = {"r0": rows[0]}
        ui = {"page": "home", "stack": [], "focus": {}, "phone": None, "phone_at": 0,
              "dl": {"shown": shown, "offset": 0}, "search": st, "open": True, "entries": entries, "phone_ok": True,
              "problem": "", "fetched": 1}
        d.UI_STATE["ui"] = ui
        return ui

    def press(self, ui, page_name, key):
        d = self.d
        ui["page"] = page_name
        page = d.ui_build(ui)
        keys = ("page", "stack", "dl", "search", "focus", "quit")
        before = copy.deepcopy(dict((k, ui.get(k)) for k in keys))
        Rec.calls[:] = []
        win = Win()
        if key.startswith("nav:"):
            d.ui_go(ui, key[4:], top=True)
        else:
            d.ui_event(ui, win, page, ("click", key))
        changed = dict((k, ui.get(k)) for k in keys) != before
        return changed or win.hidden or Rec.calls

    def buttons(self, ui, page_name):
        ui["page"] = page_name
        return [w["key"] for w in self.d.ui_build(ui).widgets if w["t"] == "btn"]

    def check_page(self, page_name, **state):
        dead = []
        for key in self.buttons(self.fresh_ui(**state), page_name):
            ui = self.fresh_ui(**state)
            if key == "nav:" + page_name or key == "f:" + ui["dl"]["shown"]:
                continue  # already there
            try:
                if not self.press(ui, page_name, key):
                    dead.append(key)
            except Exception as e:
                dead.append("%s (%s: %s)" % (key, type(e).__name__, e))
        self.assertEqual(dead, [], "%s %s: these do nothing when pressed" % (page_name, state))

    def test_home(self):
        self.check_page("home")

    def test_downloads_every_filter(self):
        for shown in ("all", "active", "waiting", "done", "failed"):
            self.check_page("downloads", shown=shown)

    def test_search_empty_with_results_and_ticked(self):
        self.check_page("search")
        self.check_page("search", results=True)
        self.check_page("search", results=True, ticked=True, more=True)

    def test_every_card_opens_something_that_exists(self):
        import ui_pages
        d = self.d
        with open(os.path.join(ADD, "ui_pages.py"), encoding="utf-8") as f:
            pages = sorted(set(re.findall(r'name == "(\w+)"', f.read())))

        class All(dict):  # every optional card on
            def get(self, k, default=None):
                return dict.get(self, k, "x")

        bad = []
        for ctx in (d.ui_ctx(), All(d.ui_ctx())):
            for p in pages:
                got = ui_pages.cards(p, ctx)
                for k, tg in (got[3] if got else {}).items():
                    what, _, arg = tg.partition(":")
                    ok = (what == "page" and (arg in ("home", "downloads", "search") or ui_pages.menu(arg, ctx))) or \
                         (what == "act" and (arg in d.ACTIONS or arg in ("dev_menu", "ui_look", "missing"))) or \
                         what == "toggle"
                    if not ok:
                        bad.append("%s/%s -> %s" % (p, k, tg))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
