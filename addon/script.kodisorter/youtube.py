"""Download from YouTube - the Xbox side.

The phone does the downloading (tools/yt_helper.py, started by kodi-share on
port 8081, same password): Kodi on the Xbox can't run yt-dlp. This module is
the remote control: search, queue, progress, then sort the finished videos.
Videos land in the phone's Download/YouTube, which Sortovia sorts
(tutorials -> Tutorials/<program>).
"""
import base64
import json
import re
import time

import xbmc
import xbmcgui

try:
    from urllib.request import Request, urlopen
    from urllib.parse import quote
except ImportError:  # Kodi 18 and older
    from urllib2 import Request, urlopen
    from urllib import quote

PORT = 8081
APP_PORT = 8082  # 2.3.1: the Sortovia Helper app (Real-Debrid / direct downloads), next to the Termux helper
_APP_SEEN = {}  # ip -> (checked at, answered, what it does)
HEADING = "Download from YouTube"

COOKIE_HELP = """YouTube only lets the phone download when it sends the cookies of a browser that is signed in to YouTube ("Sign in to confirm you're not a bot"). Android doesn't let other apps read a browser's cookies, so you export them once as a file.

[B]1. Get Firefox and the cookie extension[/B]
- Install Firefox from the Play Store.
- In Firefox open akaguyver.github.io/kodi-repo/phone. Press and hold the file link and choose Download link. (This is the extension called cookies.txt, version 1.0, which is marked for Firefox on Android.)
- Firefox menu > Settings > About Firefox, and tap the Firefox logo 5 times until it says the debug menu is on.
- Go back to Settings, choose "Install extension from file" near the bottom, and pick cookies-txt.xpi from your Download folder. It is 87 KB.

[B]2. Let it work in private tabs[/B]
Firefox menu > Extensions > the cookie extension > Settings > turn on "Run in private browsing".

[B]3. Export the cookies[/B]
- Firefox menu > New private tab, go to youtube.com and sign in.
- Firefox menu > Extensions > the cookie extension > export the cookies for this site. Choose the "Netscape" format if it asks. The file (cookies.txt or youtube.com_cookies.txt) lands in your Download folder.
- Close the private tab - don't sign out, or the cookies stop working. (Cookies from a normal tab get replaced by YouTube within a day or so; private-tab cookies last much longer.)

[B]4. That's all[/B]
Start Kodi Share in Termux by typing kodi-share (if it's already running, type kodi-share stop first). It finds the file, moves it out of the shared Download folder so the share can't see your sign-in, and uses it for every download. This menu then says "cookies from today".

When downloads start failing with "export a new cookies.txt", repeat step 3.

The cookies are your YouTube account's sign-in: don't send the file to anyone."""


class Phone(object):
    def __init__(self, ip, user, pw):
        self.ip = ip
        self.base = "http://%s:%d" % (ip, PORT)
        self.app_base = "http://%s:%d" % (ip, APP_PORT)
        self.auth = base64.b64encode(("%s:%s" % (user, pw)).encode()).decode()

    def put(self, path, to, data, timeout=300):
        """2.3.2: to the Sortovia Helper app when it runs (an older app: the Termux helper)."""
        if self.app_up():
            try:
                r = self._put(self.app_base, path, to, data, timeout)
                if not r.get("old"):
                    return r
            except RuntimeError as e:
                if "password" in str(e):
                    raise
        return self._put(self.base, path, to, data, timeout)

    def _put(self, base, path, to, data, timeout=300):
        """Send a file's bytes to the phone helper, saved as `to` (for example Music's Artist/Album/file).
        An older helper with no PUT answers 501: {"error", "old": True}."""
        req = Request(base + path + "?to=" + quote(to.encode("utf-8")), data=data,
                      headers={"Authorization": "Basic " + self.auth, "Content-Type": "application/octet-stream"})
        req.get_method = lambda: "PUT"
        try:
            resp = urlopen(req, timeout=timeout)
            try:
                return json.loads(resp.read().decode("utf-8"))
            finally:
                resp.close()
        except Exception as e:
            code = getattr(e, "code", None)
            if code == 401:
                raise RuntimeError("the phone refused the password")
            if code in (404, 501):
                return {"error": "an older phone helper", "old": True}
            if code:
                try:
                    return json.loads(e.read().decode("utf-8"))
                except Exception:
                    return {"error": "phone answered %s" % code}
            raise RuntimeError("can't reach the phone (%s)" % (getattr(e, "reason", None) or e))

    def app_up(self):
        """The Sortovia Helper app answers on this phone (checked at most once a minute)."""
        seen = _APP_SEEN.get(self.ip)
        if seen and time.time() - seen[0] < 60:
            return seen[1]
        does = []
        try:
            r = self._call(self.app_base, "/helper/ping", {}, timeout=3)
            up = r.get("app") == "Sortovia Helper"
            does = r.get("does") if isinstance(r.get("does"), list) else []
        except Exception:
            up = False
        _APP_SEEN[self.ip] = (time.time(), up, does)
        return up

    def app_does(self, what):
        """The app runs and says it does `what` ("youtube": its own yt-dlp, no Termux needed)."""
        if not self.app_up():
            return False
        seen = _APP_SEEN.get(self.ip) or ()
        return what in (seen[2] if len(seen) > 2 else [])

    def call(self, path, body=None, timeout=20):
        """2.3.1: downloads (/tor/*) go to the Sortovia Helper app when it runs; its ids start with "app-".
        The Termux helper keeps YouTube and the downloads it already had, so both lists are shown together."""
        if (path.startswith("/files/") or path == "/phone/music") and self.app_up():
            # 2.3.2: moving, deleting, unpacking and Music copies on the app. A .rar ("no-tool": the app has
            # no unrar yet) or an older app ("not found") goes to the Termux helper while it still runs.
            r = self._call(self.app_base, path, body, timeout)
            if r.get("error") in ("no-tool", "not found"):
                try:
                    return self._call(self.base, path, body, timeout)
                except RuntimeError as e:
                    if "password" in str(e):
                        raise
            return r
        if path.startswith("/yt/") and self.app_does("youtube"):
            # YouTube on the app (Sortovia Helper with its own yt-dlp): no Termux needed. While its YouTube part
            # is still starting ({"starting": true}) or can't be reached, the Termux helper takes it if it runs.
            try:
                r = self._call(self.app_base, path, body, timeout)
            except RuntimeError as e:
                if "password" in str(e):
                    raise
                return self._call(self.base, path, body, timeout)
            if r.get("starting"):
                try:
                    return self._call(self.base, path, body, timeout)
                except RuntimeError:
                    pass
            return r
        if path.startswith("/yt/"):
            # 2.3.15 (ticket 612m): the app may have been starting a moment ago (its "down" is remembered for a
            # minute), so when Termux refuses, ask the app again before saying YouTube can't be reached
            try:
                return self._call(self.base, path, body, timeout)
            except RuntimeError as e:
                if "password" in str(e):
                    raise
                _APP_SEEN.pop(self.ip, None)
                if not self.app_does("youtube"):
                    raise
                return self._call(self.app_base, path, body, timeout)
        if not path.startswith("/tor/") or not self.app_up():
            return self._call(self.base, path, body, timeout)
        b = body or {}
        if path == "/tor/add":
            return self._call(self.app_base, path, body, timeout)
        if str(b.get("id") or "").startswith("app-"):
            return self._call(self.app_base, path, body, timeout)
        if b.get("id") and not b.get("all"):
            return self._call(self.base, path, body, timeout)  # one of the Termux helper's own
        # every download / settings: both, Termux may be off
        try:
            old = self._call(self.base, path, body, timeout)
        except RuntimeError as e:
            if "password" in str(e):
                raise
            old = None
        try:
            new = self._call(self.app_base, path, body, timeout)
        except RuntimeError:
            if old is None:
                raise
            return old
        if old is None or old.get("error"):
            return new
        if path == "/tor/jobs":
            merged = dict(old)
            merged["jobs"] = (new.get("jobs") or []) + (old.get("jobs") or [])
            merged["installed"] = True
            return merged
        if path == "/tor/mode":
            return old  # the Termux helper's switch; the app never does torrents
        if isinstance(old.get("ok"), int) and isinstance(new.get("ok"), int):
            return dict(old, ok=old["ok"] + new["ok"])
        return old

    def _call(self, base, path, body=None, timeout=20):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(base + path, data=data,
                      headers={"Authorization": "Basic " + self.auth, "Content-Type": "application/json"})
        try:
            resp = urlopen(req, timeout=timeout)
            try:
                return json.loads(resp.read().decode("utf-8"))
            finally:
                resp.close()
        except Exception as e:
            code = getattr(e, "code", None)
            if code == 401:
                raise RuntimeError("the phone refused the password")
            if code:
                try:
                    return json.loads(e.read().decode("utf-8"))
                except Exception:
                    raise RuntimeError("phone answered %s" % code)
            raise RuntimeError("can't reach the phone's YouTube service (%s)" % (getattr(e, "reason", None) or e))


def _mins(sec):
    sec = int(sec or 0)
    return "%d:%02d:%02d" % (sec // 3600, sec // 60 % 60, sec % 60) if sec >= 3600 else "%d:%02d" % (sec // 60, sec % 60)


def cookie_line(st):
    c = st.get("cookies") or {}
    if not c.get("present"):
        return "NO cookies yet - downloads will fail (see How to set up)"
    age = c.get("age_days", 0)
    when = "today" if age < 1 else "%d day%s ago" % (age, "" if int(age) == 1 else "s")
    return "cookies from %s%s" % (when, "" if c.get("signed_in") else " - NOT signed in, export again")


def _plain(text):
    try:
        from sortlib import plain_title
        return plain_title(text)
    except Exception:
        return text


def job_label(j):
    t = _plain(j.get("title") or j.get("url") or "")
    s = j.get("state")
    if s == "downloading":
        part = " (sound)" if (j.get("part") or 1) > 1 else ""
        extra = ", ".join(x for x in ("%.0f MB" % j["mb"] if j.get("mb") else "", j.get("speed"),
                                      j.get("eta") and "%s left" % j["eta"]) if x)
        pct = ("%3d%%" % j["pct"]) if j.get("pct") else ("%.0f MB" % j["mb"] if j.get("mb") else "  0%")
        return "%s%s  %s%s" % (pct, part, t, ("   [%s]" % extra) if extra else "")
    if s == "copying":
        return "100%%  %s   [saving into Download/YouTube]" % t
    if s == "done":
        return "DONE    %s" % _plain(j.get("file") or t)
    if s == "failed":
        return "FAILED  %s - %s" % (t, j.get("error"))
    if s == "cancelled":
        return "STOPPED %s" % t
    return "waiting %s" % t


SHORT = 52  # characters that fit across Kodi's list without scrolling


def _short(t, n=SHORT):
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n - 1].rstrip(" -,.:|") + "\u2026"


def job_lines(j):
    """(title line, status line) for a download, both short enough not to scroll."""
    t = _plain(j.get("title") or j.get("url") or "")
    s = j.get("state")
    if s == "downloading":
        part = " (sound)" if (j.get("part") or 1) > 1 else ""
        pct = ("%d%%" % j["pct"]) if j.get("pct") else "0%"
        bits = [pct + part] + [x for x in ("%.0f MB" % j["mb"] if j.get("mb") else "", j.get("speed"),
                                           j.get("eta") and "%s left" % j["eta"]) if x]
        status = "Downloading: " + ", ".join(bits)
    elif s == "copying":
        status = "100% - saving into Download/YouTube"
    elif s == "done":
        t, status = _plain(j.get("file") or t), "Done"
    elif s == "failed":
        status = "FAILED: %s" % (j.get("error") or "?")
    elif s == "cancelled":
        status = "Stopped"
    elif s == "paused":
        status = "Paused%s - select to resume" % ((" at %d%%" % j["pct"]) if j.get("pct") else "")
    else:
        status = "Queued - starts when the one ahead of it finishes"
    return _short(t), _short(status, 70)


def while_waiting(prog, fn):
    """Run fn (a slow call to the phone) in the background while prog shows, so its Cancel works.
    Returns fn's result, or None when Cancel was pressed. fn's error is raised here."""
    import threading
    box = {}

    def work():
        try:
            box["r"] = fn()
        except Exception as e:  # handed to the caller
            box["e"] = e
    t = threading.Thread(target=work)
    t.daemon = True
    t.start()
    while t.is_alive():
        t.join(0.2)
        if prog.iscanceled():
            return None
    if "e" in box:
        raise box["e"]
    return box.get("r")


def select2(dlg, heading, rows, multi=False, **kw):
    """select/multiselect with two short lines per row ([(line1, line2)]); plain one-line
    rows on a Kodi that can't do that."""
    try:
        items = [xbmcgui.ListItem(a, b) for a, b in rows]
        fn = dlg.multiselect if multi else dlg.select
        return fn(heading, items, useDetails=True, **kw)
    except (TypeError, AttributeError):
        labels = ["%s  [%s]" % (a, b) if b else a for a, b in rows]
        return (dlg.multiselect if multi else dlg.select)(heading, labels, **kw)


def quality_info(phone):
    """(current key, [[key, label], ...]) from the phone, or (None, []) with an older helper."""
    r = phone.call("/yt/settings", {})
    if not r.get("settings"):
        return None, []
    return r["settings"].get("quality"), r.get("qualities") or []


def quality_label(cur, qualities):
    return dict((k, v) for k, v in qualities).get(cur) or cur or "?"


def choose_quality(dlg, phone):
    cur, qs = quality_info(phone)
    if not qs:
        dlg.ok(HEADING, "The phone's YouTube service is older than this option. On the phone: stop kodi-share "
                        "(Ctrl+C) and start it again, then try again.")
        return
    labels = [("%s  (now)" % v) if k == cur else v for k, v in qs]
    pick = dlg.select("Download quality - the best YouTube has, up to this", labels)
    if pick >= 0:
        phone.call("/yt/settings", {"quality": qs[pick][0]})
        xbmcgui.Dialog().notification(HEADING, "Download quality: %s" % qs[pick][1], xbmcgui.NOTIFICATION_INFO, 4000)


def import_cookies(dlg, phone):
    """Look for a cookies file in the phone's Download now and say plainly what happened."""
    c = phone.call("/yt/cookies", {}).get("cookies") or {}
    if c.get("refused") and not c.get("imported"):
        msg = ("The cookies in %s aren't signed in to YouTube, so the phone kept the ones that work and removed that "
               "file.\nTo replace them: in a private tab, sign in to youtube.com first, then export again." % c["refused"])
    elif c.get("imported"):
        msg = "Cookies imported from %s." % c["imported"]
        msg += ("\nThey're signed in to YouTube - downloads should work now." if c.get("signed_in") else
                "\nBut they aren't signed in to YouTube: sign in to youtube.com in the private tab first, then export again.")
    elif c.get("present"):
        msg = ("No new cookies file in Download, so the phone keeps the ones it has (%s)." % cookie_line({"cookies": c}) +
               "\nTo replace them: export cookies.txt into Download again, then choose this again.")
    else:
        msg = ("No cookies file found in the phone's Download folder.\nExport it with the Firefox extension first "
               "(see How to set up cookies). The file is usually called cookies.txt or youtube.com_cookies.txt.")
    dlg.ok(HEADING, msg)


def queue_line(jobs):
    waiting = sum(1 for j in jobs if j["state"] == "queued")
    now = [j for j in jobs if j["state"] in ("downloading", "copying")]
    done = sum(1 for j in jobs if j["state"] == "done")
    failed = sum(1 for j in jobs if j["state"] == "failed")
    paused = sum(1 for j in jobs if j["state"] == "paused")
    bits = []
    if now:
        n = now[0]
        bits.append("%s %s" % (("%d%%" % n["pct"]) if n.get("pct") else ("%.0f MB" % n["mb"] if n.get("mb") else "starting"),
                               (n.get("title") or "")[:40]))
    if waiting:
        bits.append("%d queued" % waiting)
    if done:
        bits.append("%d done" % done)
    if failed:
        bits.append("%d failed" % failed)
    if paused:
        bits.append("%d paused" % paused)
    return ", ".join(bits) or "nothing queued"


def watch(phone):
    """Live progress until the queue is empty or Cancel (downloads carry on)."""
    prog = __import__("screens").Progress()
    prog.create(HEADING, "Asking the phone...")
    try:
        while not prog.iscanceled():
            jobs = phone.call("/yt/jobs")["jobs"]
            now = [j for j in jobs if j["state"] in ("downloading", "copying")]
            waiting = sum(1 for j in jobs if j["state"] == "queued")
            if not now and not waiting:
                done = [j for j in jobs if j["state"] == "done"]
                failed = [j for j in jobs if j["state"] == "failed"]
                prog.close()
                msg = "%d downloaded, %d failed." % (len(done), len(failed))
                if failed:
                    msg += "\nLast problem: %s" % failed[-1].get("error")
                __import__("screens").Friendly(xbmcgui.Dialog()).ok(HEADING, msg)
                return
            j = now[0] if now else None
            text = job_label(j) if j else "starting the next one..."
            prog.update(int(j.get("pct") or 0) if j else 0,
                        "%s\n%d more waiting\n(Cancel closes this window - downloads keep going on the phone)"
                        % (text, waiting))
            xbmc.sleep(2000)
    except RuntimeError as e:
        __import__("screens").Friendly(xbmcgui.Dialog()).ok(HEADING, str(e))
    finally:
        prog.close()


REMEMBER = None  # set by Sortovia: REMEMBER(items, search) keeps which search each video came from
HAVE = None  # set by Sortovia: HAVE() is the set of meta_key()s of videos already downloaded
PAGE = 20  # results per page: one page of YouTube's own results


def queue_videos(dlg, phone, items, query=None):
    if REMEMBER and query:
        try:
            REMEMBER(items, query)
        except Exception:
            pass
    added = 0
    for it in items:
        r = phone.call("/yt/add", {"url": it["url"], "title": it.get("title", "")})
        if r.get("job"):
            added += 1
        elif r.get("error"):
            dlg.ok(HEADING, r["error"])
    cur, qs = quality_info(phone)
    q = ("\nQuality: %s (change it in the YouTube menu)" % quality_label(cur, qs)) if qs else ""
    if added and dlg.yesno(HEADING, "%d video%s queued on the phone.%s\nWatch the download progress?"
                           % (added, "" if added == 1 else "s", q), nolabel="Later", yeslabel="Watch"):
        watch(phone)


def _views(n):
    if not n:
        return ""
    for div, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= div:
            return ("%.1f" % (n / div)).rstrip("0").rstrip(".") + unit + " views"
    return "%d views" % n


def result_lines(x):
    """(title, 'length - 4 years ago - 1.2M views - channel') for a search result."""
    bits = [_mins(x["duration"]) if x.get("duration") else "playlist/live",
            x.get("published") or "", _views(x.get("views")), x.get("channel") or ""]
    return _short(_plain(x["title"])), _short(" - ".join(b for b in bits if b), 70)


def order_info(phone):
    """(current order key, [[key, label], ...]); ('best', []) with an older helper."""
    r = phone.call("/yt/settings", {})
    return (r.get("settings") or {}).get("order", "best"), r.get("orders") or []


def choose_order(dlg, phone):
    cur, orders = order_info(phone)
    if not orders:
        dlg.ok(HEADING, "The phone's YouTube service is older than this option. On the phone: stop kodi-share "
                        "(Ctrl+C) and start it again, then try again.")
        return
    pick = dlg.select("Show search results", [("%s  (now)" % v) if k == cur else v for k, v in orders])
    if pick >= 0:
        phone.call("/yt/settings", {"order": orders[pick][0]})


def search(dlg, phone, last):
    q = dlg.input("Search YouTube", last.get("q", ""))
    if not q:
        return
    last["q"] = q
    order = last.get("order") or "best"
    try:
        have = HAVE() if HAVE else set()
    except Exception:
        have = set()
    n, res, more = PAGE, [], True
    while True:
        if len(res) < n:
            prog = __import__("screens").Progress()
            prog.create(HEADING, "Searching YouTube for \"%s\" on the phone..." % q)
            try:
                r = while_waiting(prog, lambda: phone.call("/yt/search?n=%d&order=%s&q=%s" % (n, order, quote(q)), timeout=200))
            finally:
                prog.close()
            if r is None:  # Cancel: the phone finishes its search by itself; nothing is shown
                return
            if r.get("error"):
                dlg.ok(HEADING, "Search failed: %s" % r["error"])
                if not res:
                    return
            else:
                got = r.get("results") or []
                more = len(got) >= n  # fewer than asked: that's everything (or an older helper)
                res = got if len(got) > len(res) else res
        if not res:
            dlg.ok(HEADING, "Nothing found for \"%s\"." % q)
            return
        rows = []
        for x in res:
            a, b = result_lines(x)
            if meta_key(x.get("title") or "") in have:
                b = _short("Already downloaded - " + b, 70)
            rows.append((a, b))
        if more:
            rows.append(("Show more results", "the next %d from YouTube" % PAGE))
        names = dict(r.get("orders") or []) if not r.get("error") else {}
        picks = select2(dlg, "Pick the videos (%s) - select several, then OK" % names.get(order, "best match").lower(),
                        rows, multi=True)
        if not picks:
            return
        if more and len(res) in picks:
            picks = [i for i in picks if i < len(res)]
            if picks:
                queue_videos(dlg, phone, [res[i] for i in picks], query=q)
            n += PAGE
            continue
        queue_videos(dlg, phone, [res[i] for i in picks], query=q)
        return


def type_link(dlg, phone, url=None):
    url = url or dlg.input("YouTube link or video ID (e.g. youtu.be/abc123 or a playlist link)")
    if not url:
        return
    url = url.strip()
    if not re.match(r"^https?://", url) and not re.match(r"^[\w-]{11}$", url):
        url = "https://" + url
    if "list=" in url:
        # a playlist: show its videos and let them pick
        prog = __import__("screens").Progress()
        prog.create(HEADING, "Reading the playlist on the phone...")
        try:
            r = phone.call("/yt/search?n=1&q=" + quote(url), timeout=200)
        finally:
            prog.close()
        res = r.get("results") or []
        if r.get("error") or not res:
            dlg.ok(HEADING, "Couldn't read that playlist: %s" % (r.get("error") or "empty"))
            return
        picks = select2(dlg, "Playlist - pick the videos (all are selected)",
                        [(_short(_plain(x["title"])), _mins(x["duration"])) for x in res], multi=True,
                        preselect=list(range(len(res))))
        if picks:
            queue_videos(dlg, phone, [res[i] for i in picks])
        return
    queue_videos(dlg, phone, [{"url": url}])


def retry_job(phone, j):
    """Queue a failed download again; yt-dlp carries on from the part it kept."""
    phone.call("/yt/cancel", {"id": j["id"]})
    phone.call("/yt/add", {"url": j["url"], "title": j.get("title", "")})


def menu(dlg, find_ip, creds, log, dest_line=None, only=None):
    """Returns "sort" (sort the finished downloads now), "dest" (choose where they're sorted) or None."""
    c = creds()
    if not c or not c.get("pass"):
        dlg.ok(HEADING, "First set up the phone: start kodi-share in Termux (the guide has the steps), then in Sortovia "
                        "choose Transfer / sort > Choose folders and choices > My phone over Wi-Fi and type the password it shows.")
        return None
    ip = find_ip()
    if not ip:
        dlg.ok(HEADING, "Can't find the phone. Start kodi-share in Termux on the phone and keep this "
                        "device on the phone's hotspot or the same Wi-Fi.")
        return None
    phone = Phone(ip, c.get("user", "kodi"), c["pass"])
    last = {}
    while True:
        try:
            st = phone.call("/yt/ping", timeout=15)
            jobs = phone.call("/yt/jobs")["jobs"]
        except RuntimeError as e:
            log("youtube helper: %s" % e)
            dlg.ok(HEADING, "%s.\nThe phone is sharing, but its YouTube service isn't answering. With the Sortovia "
                            "Helper app: update it (0.1.11 or newer downloads from YouTube itself), or tap Stop and "
                            "Start in it. With kodi-share in Termux: stop it (Ctrl+C) and start it again." % e)
            return None
        qcur, qlist = quality_info(phone)
        ocur, olist = order_info(phone)
        last["order"] = ocur
        c = st.get("cookies") or {}
        if c.get("imported"):
            xbmcgui.Dialog().notification(HEADING, "Cookies imported from %s" % c["imported"], xbmcgui.NOTIFICATION_INFO, 5000)
        elif c.get("refused"):
            xbmcgui.Dialog().notification(HEADING, "%s isn't signed in to YouTube - kept the cookies that work" % c["refused"],
                                          xbmcgui.NOTIFICATION_WARNING, 7000)
        opts = ["Search YouTube (pick videos from the results)...",
                "Type a YouTube link (video or playlist)...",
                "Downloads: %s" % queue_line(jobs),
                "Sort the finished downloads now (into %s)" % (dest_line() if dest_line else "your library"),
                "How to set up cookies (sign-in) - %s" % cookie_line(st),
                "Import cookies now (from the phone's Download folder)",
                "Download quality: %s" % (quality_label(qcur, qlist) if qlist
                                          else "restart kodi-share on the phone to choose"),
                "Search results order: %s" % (dict(olist).get(ocur, ocur) if olist
                                              else "restart kodi-share on the phone to choose"),
                "Where sorted videos go: %s (change)" % (dest_line() if dest_line else "?"),
                "Look up channel and upload date for videos already downloaded"]
        pick = dlg.select("%s - %s" % (HEADING, cookie_line(st)), opts) if only is None else only
        try:
            if pick < 0:
                return None
            if pick == 0:
                search(dlg, phone, last)
            elif pick == 1:
                type_link(dlg, phone)
            elif pick == 2:
                return "downloads"  # the 2.0 Downloads page
            elif pick == 3:
                busy = [j for j in jobs if j["state"] in ("queued", "downloading", "copying")]
                if busy and not dlg.yesno(HEADING, "%d download(s) aren't finished yet - only finished videos "
                                                   "are sorted. Go ahead?" % len(busy), nolabel="Wait", yeslabel="Sort now"):
                    if only is not None:
                        return None
                    continue
                return "sort"
            elif pick == 4:
                dlg.textviewer("%s - cookies" % HEADING, COOKIE_HELP)
            elif pick == 5:
                import_cookies(dlg, phone)
            elif pick == 6:
                choose_quality(dlg, phone)
            elif pick == 7:
                choose_order(dlg, phone)
            elif pick == 8:
                return "dest"
            elif pick == 9:
                return "details"
        except RuntimeError as e:
            dlg.ok(HEADING, str(e))
        if only is not None:
            return None


# ---------- what's known about each video: channel, upload date, series ----------
def meta_key(name):
    """The same key for a download and the file it was sorted into ('A： B (2).mp4' ~ 'A - B.mp4')."""
    stem = re.sub(r"\.(mp4|mkv|webm|m4a|mp3|avi)$", "", name or "", flags=re.I)
    stem = re.sub(r"^\d{4}-\d{2}-\d{2} - ", "", stem)  # 2.3.19: the upload date Sortovia puts in front
    stem = re.sub(r" \(\d+\)$", "", _plain(stem))
    return re.sub(r"[\W_]+", "", stem, flags=re.U).lower()


def merge_meta(index, meta):
    """Add the phone's {file name: details} to the saved {key: details}. Returns how many were new."""
    new = 0
    for name, m in (meta or {}).items():
        k = meta_key(name)
        if k and index.get(k) != m:
            new += k not in index
            index[k] = m
    return new


def look_up_meta(phone, names=(), everything=False, progress=None):
    """Ask the phone to find the details of videos that don't have them yet, and wait. Returns its {file: details}."""
    r = phone.call("/yt/meta", {"files": list(names), "all": everything})
    if "busy" not in r:
        raise RuntimeError("the phone's YouTube service is older than this - stop kodi-share and start it again")
    while r.get("busy"):
        if progress and progress(r) is False:
            break
        xbmc.sleep(2000)
        r = phone.call("/yt/meta")
    return r


def upload_date(m):
    d = (m or {}).get("upload_date") or ""
    return "%s-%s-%s" % (d[:4], d[4:6], d[6:8]) if re.match(r"^\d{8}$", d) else d


def channel_of(m):
    return (m or {}).get("channel") or (m or {}).get("uploader") or ""


def info_text(m, name=""):
    rows = [("Title", m.get("title") or name), ("Channel", channel_of(m)), ("Uploaded to YouTube", upload_date(m)),
            ("Length", _mins(m["duration"]) if m.get("duration") else ""),
            ("Series", "%s - video %s of %s" % (m.get("playlist_title"), m.get("playlist_index") or "?",
                                                m.get("playlist_count") or "?") if m.get("playlist_title") else ""),
            ("Category", ", ".join(m.get("categories") or [])), ("Link", m.get("webpage_url")),
            ("Channel link", m.get("uploader_url") or m.get("channel_url"))]
    return "\n".join("[B]%s:[/B] %s" % (k, v) for k, v in rows if v)


def nfo_xml(m, name=""):
    """A small .nfo, so Kodi shows the channel and upload date in a library set to local information."""
    from xml.sax.saxutils import escape
    plot = "Uploaded to YouTube by %s on %s.\n%s" % (channel_of(m) or "?", upload_date(m) or "?", m.get("webpage_url") or "")
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>\n<movie>\n  <title>%s</title>\n"
            "  <plot>%s</plot>\n  <studio>%s</studio>\n  <director>%s</director>\n  <premiered>%s</premiered>\n"
            "  <tag>YouTube</tag>\n</movie>\n") % tuple(escape(x or "") for x in (
                _plain(m.get("title") or name), plot, channel_of(m), channel_of(m), upload_date(m)))


SERIES_RE = re.compile(r"(?i)(?:part|pt\.?|episode|ep\.?|step|lesson|day|video|chapter|#|no\.?)\s*(\d{1,3})\b|"
                       r"\b(\d{1,3})\s*(?:of|/)\s*\d{1,3}\b|\b(\d{1,3})\b(?=\s*[-:|]\s)|(?<=[-:|] )(\d{1,3})(?= [A-Za-z])")


def series_base(title):
    """'Start a Closet Design - Step 1' -> 'start a closet design'; None when it doesn't look like part of a series."""
    t = _plain(title or "")
    m = SERIES_RE.search(t)
    if not m:
        return None
    norm = lambda x: re.sub(r"[\W_]+", " ", x, flags=re.U).strip().lower()
    before = t[:m.start()]
    if not t[m.end():].strip() and " - " in before:
        before = before.rsplit(" - ", 1)[1]  # "Phrases - TWO MINUTE MUSIC THEORY #35": the show is the last part
    base = norm(before)  # the words before the number name the series
    if len(base) < 4:
        base = norm(SERIES_RE.sub(" ", t))
    return base if len(base) >= 4 else None


def same_series(a, b):
    """Two titles from one series: the same words once the numbers are taken out."""
    x, y = series_base(a), series_base(b)
    return bool(x and y and (x == y or x.startswith(y) or y.startswith(x)))


def channel_videos(phone, m, n=40):
    url = (m.get("uploader_url") or m.get("channel_url") or "").rstrip("/")
    if not url:
        return []
    r = phone.call("/yt/search?n=%d&q=%s" % (n, quote(url + "/videos")), timeout=200)
    if r.get("error"):
        raise RuntimeError(r["error"])
    return [x for x in r.get("results") or [] if x.get("id") != m.get("id")]


def _busy(text):
    p = __import__("screens").Progress()
    p.create(HEADING, text)
    return p


def more_from_channel(dlg, phone, m):
    p = _busy("Reading %s's videos on the phone..." % (channel_of(m) or "the channel"))
    try:
        res = channel_videos(phone, m)
    finally:
        p.close()
    if not res:
        dlg.ok(HEADING, "Couldn't list that channel's videos.")
        return
    picks = select2(dlg, "%s - newest first. Pick the ones to download" % channel_of(m),
                    [(_short(_plain(x["title"])), _mins(x["duration"]) if x.get("duration") else "") for x in res], multi=True)
    if picks:
        queue_videos(dlg, phone, [res[i] for i in picks])


def rest_of_series(dlg, phone, m):
    """The other videos of a series: its playlist when YouTube says, else the channel's videos named the same way."""
    p = _busy("Looking for the rest of the series on the phone...")
    try:
        if m.get("playlist_id"):
            r = phone.call("/yt/search?n=1&q=" + quote("https://www.youtube.com/playlist?list=" + m["playlist_id"]), timeout=200)
            res = [x for x in r.get("results") or [] if x.get("id") != m.get("id")]
            ticked = list(range(len(res)))
        else:
            res = channel_videos(phone, m, 80)
            ticked = [i for i, x in enumerate(res) if same_series(x.get("title"), m.get("title"))]
            if ticked:  # the series first, then the rest of the channel
                res = [res[i] for i in ticked] + [x for i, x in enumerate(res) if i not in ticked]
                ticked = list(range(len(ticked)))
    finally:
        p.close()
    if not res:
        dlg.ok(HEADING, "Couldn't find other videos from this series or channel.")
        return
    head = ("%d more in this series (ticked) - untick any you don't want" % len(ticked) if ticked else
            "No other parts found by name - here are the channel's videos")
    picks = select2(dlg, head, [(_short(_plain(x["title"])), _mins(x["duration"]) if x.get("duration") else "")
                                for x in res], multi=True, preselect=ticked)
    if picks:
        queue_videos(dlg, phone, [res[i] for i in picks])


def video_menu(dlg, phone, m, name):
    """Hold down a sorted YouTube video: its details, the channel's other videos, the rest of its series."""
    while True:
        opts = ["About this video: %s, uploaded %s" % (channel_of(m) or "?", upload_date(m) or "?"),
                "More from %s (pick videos to download)" % (channel_of(m) or "this channel"),
                "Get the rest of this series" + (" (%s)" % m["playlist_title"] if m.get("playlist_title") else "")]
        pick = dlg.select(_short(_plain(m.get("title") or name), 60), opts)
        if pick < 0:
            return
        try:
            if pick == 0:
                dlg.textviewer("%s - %s" % (HEADING, _short(_plain(m.get("title") or name), 50)), info_text(m, name))
            elif pick == 1:
                more_from_channel(dlg, phone, m)
            else:
                rest_of_series(dlg, phone, m)
        except RuntimeError as e:
            dlg.ok(HEADING, str(e))
