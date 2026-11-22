"""Torrent search across several indexes at once, grouped into categories you choose.

Each index is a small reader for one site's search. Built in: Knaben (it searches many trackers at once),
The Pirate Bay, Nyaa, Torrents-CSV and YTS. You can add your own: a Torznab address (Jackett or Prowlarr, which
reach almost any tracker, private ones too) or any search page that gives RSS with {q} where the words go.
Each index can be turned off, and categories (Music, Videos ...) say which indexes are searched for what.
Nothing here downloads: a result's magnet link goes to Real-Debrid.
"""
import json
import re
import threading
import xml.etree.ElementTree as ET

try:
    from urllib.parse import quote
    from urllib.request import Request, urlopen
except ImportError:  # Kodi 18 and older
    from urllib import quote
    from urllib2 import Request, urlopen

TRACKERS = ["udp://tracker.opentrackr.org:1337/announce", "udp://open.stealth.si:80/announce",
            "udp://tracker.torrent.eu.org:451/announce"]

BUILT_IN = [
    {"id": "knaben", "name": "Knaben (searches many trackers at once)", "kind": "knaben"},
    {"id": "tpb", "name": "The Pirate Bay", "kind": "apibay"},
    {"id": "nyaa", "name": "Nyaa (anime and Japanese music)", "kind": "nyaa"},
    {"id": "tcsv", "name": "Torrents-CSV", "kind": "tcsv"},
    {"id": "yts", "name": "YTS (movies)", "kind": "yts"},
]
GROUPS = {  # the categories to start with; each can be changed
    "Everything": ["knaben", "tpb", "nyaa", "tcsv", "yts"],
    "Music": ["knaben", "tpb", "nyaa", "tcsv"],
    "Music videos": ["knaben", "tpb", "tcsv"],
    "Movies": ["knaben", "tpb", "yts", "tcsv"],
    "TV": ["knaben", "tpb", "tcsv"],
    "Anime": ["nyaa", "knaben"],
}
# The Pirate Bay's own category numbers, so a Music search there only finds audio
TPB_CATS = {"Music": "100", "Music videos": "200", "Movies": "200", "TV": "200"}


def _get(url, data=None, headers=None, timeout=20):
    h = {"User-Agent": "Mozilla/5.0 (Sortovia for Kodi)"}
    h.update(headers or {})
    resp = urlopen(Request(url, data=data, headers=h), timeout=timeout)
    try:
        return resp.read()
    finally:
        resp.close()


def magnet(info_hash, name):
    return "magnet:?xt=urn:btih:%s&dn=%s%s" % (info_hash.lower(), quote(name or ""),
                                               "".join("&tr=" + quote(t, "") for t in TRACKERS))


def size_text(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%.0f %s" if unit in ("B", "KB") else "%.1f %s") % (n, unit)
        n /= 1024


def _num(v):
    try:
        return int(float(v or 0))
    except (TypeError, ValueError):
        return 0


def when(value):
    """A date as seconds since 1970: from a number of seconds, "2024-05-01T10:00:00Z", or an RSS date
    ("Wed, 01 May 2024 10:00:00 +0000"). 0 when there's none."""
    import calendar
    import email.utils
    if value in (None, ""):
        return 0
    if isinstance(value, (int, float)) or str(value).strip().isdigit():
        return int(float(value))
    text = str(value).strip()
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d))?)?", text)
    if m:
        parts = [int(x or 0) for x in m.groups()]
        return calendar.timegm((parts[0], parts[1], parts[2], parts[3], parts[4], parts[5], 0, 0, 0))
    try:
        t = email.utils.parsedate_tz(text)
        return int(email.utils.mktime_tz(t)) if t else 0
    except Exception:
        return 0


def _hit(name, info_hash, size, seeders, source, link="", added=0, leechers=0):
    info_hash = (info_hash or "").strip()
    if not name or not (re.match(r"^[0-9a-fA-F]{40}$", info_hash) or link.startswith("magnet:")):
        return None
    return {"title": name, "hash": info_hash.lower(), "size": _num(size), "seeders": _num(seeders),
            "leechers": _num(leechers), "added": when(added),
            "source": source, "magnet": link if link.startswith("magnet:") else magnet(info_hash, name)}


# ---------- one reader per kind of index ----------
PAGE = 100  # results shown at a time


def search_knaben(q, group, get=_get, page=0):
    body = json.dumps({"search_type": "100%", "search_field": "title", "query": q, "size": 100, "from": page * 100,
                       "order_by": "seeders", "order_direction": "desc", "hide_unsafe": True, "hide_xxx": True}).encode()
    data = json.loads(get("https://api.knaben.org/v1", body, {"Content-Type": "application/json"}).decode("utf-8"))
    return [_hit(h.get("title"), h.get("hash"), h.get("bytes"), h.get("seeders"),
                 "Knaben: %s" % (h.get("cachedOrigin") or h.get("tracker") or "?"), h.get("magnetUrl") or "",
                 h.get("date"), h.get("peers"))
            for h in data.get("hits") or []]


def search_apibay(q, group, get=_get, page=0):
    if page:
        return []  # The Pirate Bay gives its 100 best in one go, with no more pages
    url = "https://apibay.org/q.php?q=%s&cat=%s" % (quote(q), TPB_CATS.get(group, "0"))
    rows = json.loads(get(url).decode("utf-8"))
    return [_hit(r.get("name"), r.get("info_hash"), r.get("size"), r.get("seeders"), "The Pirate Bay", "",
                 r.get("added"), r.get("leechers"))
            for r in rows if r.get("info_hash") and r.get("info_hash") != "0" * 40]


def search_tcsv(q, group, get=_get, page=0):
    data = json.loads(get("https://torrents-csv.com/service/search?q=%s&size=100&page=%d" % (quote(q), page + 1))
                      .decode("utf-8"))
    return [_hit(t.get("name"), t.get("infohash"), t.get("size_bytes"), t.get("seeders"), "Torrents-CSV", "",
                 t.get("created_unix"), t.get("leechers"))
            for t in data.get("torrents") or []]


def search_yts(q, group, get=_get, page=0):
    data = json.loads(get("https://yts.mx/api/v2/list_movies.json?limit=20&page=%d&query_term=%s" % (page + 1, quote(q)))
                      .decode("utf-8"))
    out = []
    for m in (data.get("data") or {}).get("movies") or []:
        for t in m.get("torrents") or []:
            out.append(_hit("%s (%s) %s %s" % (m.get("title"), m.get("year"), t.get("quality"), t.get("type", "")),
                            t.get("hash"), t.get("size_bytes"), t.get("seeds"), "YTS", "",
                            t.get("date_uploaded_unix"), t.get("peers")))
    return out


def _rss(xml_bytes, source):
    """Results from RSS: Nyaa's, a Torznab one, or any tracker's search feed."""
    root = ET.fromstring(xml_bytes)
    out = []
    for item in root.iter("item"):
        attrs = {}
        for el in item:
            tag = el.tag.split("}")[-1]
            if tag == "attr":
                attrs[el.get("name")] = el.get("value")
            else:
                attrs.setdefault(tag, (el.text or "").strip())
            if tag == "enclosure" and el.get("url"):
                attrs.setdefault("enclosure", el.get("url"))
        link = next((v for v in (attrs.get("magneturl"), attrs.get("link"), attrs.get("enclosure"), attrs.get("guid"))
                     if v and v.startswith("magnet:")), "")
        info_hash = attrs.get("infoHash") or attrs.get("infohash") or ""
        if not info_hash and link:
            m = re.search(r"btih:([0-9a-fA-F]{40})", link)
            info_hash = m.group(1) if m else ""
        size = attrs.get("size") or attrs.get("contentLength") or 0
        if not str(size).isdigit():
            size = 0
        seeders = _num(attrs.get("seeders") or attrs.get("seeds"))
        leechers = _num(attrs.get("leechers")) or max(0, _num(attrs.get("peers")) - seeders)  # Torznab: peers = all
        hit = _hit(attrs.get("title"), info_hash, size, seeders, source, link, attrs.get("pubDate"), leechers)
        page = attrs.get("link") if (attrs.get("link") or "").startswith("http") else ""
        torrent = attrs.get("enclosure") or (page if re.search(r"\.torrent(\?|$)", page or "") else "")
        if hit is None and attrs.get("title") and torrent.startswith("http"):
            hit = {"title": attrs["title"], "hash": "", "size": int(size or 0), "seeders": seeders,
                   "leechers": leechers, "added": when(attrs.get("pubDate")),
                   "source": source, "torrent_url": torrent}  # a .torrent file, which Real-Debrid takes too
        elif hit is None and attrs.get("title") and page:
            # a download site's post: its file-host links are in the text, or on the page it links to
            hit = {"title": attrs["title"], "hash": "", "size": int(size or 0), "seeders": 0, "leechers": 0,
                   "added": when(attrs.get("pubDate")), "source": source,
                   "page": page, "text": " ".join(v for k, v in attrs.items() if k in ("description", "encoded", "content"))}
        out.append(hit)
    return out


def search_nyaa(q, group, get=_get, page=0):
    return _rss(get("https://nyaa.si/?page=rss&q=%s%s" % (quote(q), "&p=%d" % (page + 1) if page else "")), "Nyaa")


def search_torznab(ix, q, group, get=_get, page=0):
    url = ix["url"].rstrip("/")
    if "/api" not in url:
        url += "/api"
    url += ("&" if "?" in url else "?") + "t=search&q=%s&limit=100%s" % (quote(q), "&offset=%d" % (page * 100) if page else "")
    if ix.get("key"):
        url += "&apikey=%s" % quote(ix["key"])
    return _rss(get(url), ix.get("name") or "Torznab")


def matches(title, q):
    """Every search word is in the title (any order, any case; dots and underscores count as spaces)."""
    t = re.sub(r"[._\-]+", " ", (title or "").lower())
    return all(w in t for w in re.findall(r"\w+", (q or "").lower()))


def search_rss(ix, q, group, get=_get, page=0):
    """A search address with {q}, or a site's whole feed, whose items are kept when their title has the words."""
    if page:
        return []  # a feed has one page
    if "{q}" in ix["url"]:
        return _rss(get(ix["url"].replace("{q}", quote(q))), ix.get("name") or "RSS")
    return [h for h in _rss(get(ix["url"]), ix.get("name") or "RSS") if h and matches(h["title"], q)]


READERS = {"knaben": search_knaben, "apibay": search_apibay, "tcsv": search_tcsv, "yts": search_yts, "nyaa": search_nyaa}


# ---------- settings: which indexes, which categories ----------
def indexes(prefs):
    """Every index, built in and added, and the feeds added under Downloads > Real-Debrid lists, with "on" set."""
    off = set(prefs.get("off") or [])
    feeds = [{"id": "feed:" + f["name"], "name": "%s (your feed)" % f["name"], "kind": "rss", "url": f["url"]}
             for f in prefs.get("feeds") or [] if f.get("url")]
    return [dict(ix, on=ix["id"] not in off) for ix in BUILT_IN + list(prefs.get("custom") or []) + feeds]


def groups(prefs):
    g = dict((k, list(v)) for k, v in GROUPS.items())
    if prefs.get("feeds"):
        g["My feeds"] = [ix["id"] for ix in indexes(prefs) if ix["id"].startswith("feed:")]
    g.update(prefs.get("groups") or {})
    for name in prefs.get("removed_groups") or []:
        g.pop(name, None)
    return g


def in_group(prefs, group):
    """The indexes a category searches: those listed in it that are on. Added indexes are in Everything."""
    ids = groups(prefs).get(group)
    every = indexes(prefs)
    if group == "My feeds" and ids is None:
        ids = [ix["id"] for ix in every if ix["id"].startswith("feed:")]
    if group == "Everything" and ids is not None:
        ids = list(ids) + [ix["id"] for ix in every if ix.get("kind") in ("torznab", "rss") and ix["id"] not in ids]
    return [ix for ix in every if ix["on"] and (ids is None or ix["id"] in ids)]


def search(prefs, group, q, get=_get, timeout_each=25, page=0, have=()):
    """(results best first, {index name: problem}) from every index in the category, searched at the same time.
    page: 0 for the first page each index gives, 1 for its next one ...; have: results already found, kept."""
    found, problems, lock = [], {}, threading.Lock()

    def one(ix):
        try:
            if ix["kind"] == "torznab":
                hits = search_torznab(ix, q, group, get, page)
            elif ix["kind"] == "rss":
                hits = search_rss(ix, q, group, get, page)
            else:
                hits = READERS[ix["kind"]](q, group, get, page)
            with lock:
                found.extend(h for h in hits if h)
        except Exception as e:
            with lock:
                problems[ix["name"]] = str(getattr(e, "reason", None) or e)[:120]
    threads = [threading.Thread(target=one, args=(ix,)) for ix in in_group(prefs, group)]
    for t in threads:
        t.daemon = True
        t.start()
    for t in threads:
        t.join(timeout_each)
    best = {}
    for h in list(have) + found:  # the same torrent from two indexes once, with the most seeders
        key = h["hash"] or h.get("torrent_url") or h.get("page") or h["title"]
        if key not in best or h["seeders"] > best[key]["seeders"]:
            best[key] = h
    return sorted(best.values(), key=lambda h: -h["seeders"]), problems


SORTS = [("seeders", "Most seeders"), ("leechers", "Most leechers"), ("date", "Newest first"),
         ("old", "Oldest first"), ("name", "Name, A to Z"), ("big", "Biggest first"), ("small", "Smallest first")]


def sort_results(res, how):
    """The results in the order picked (one of SORTS); ties keep the most seeders first. Undated ones go last."""
    by_seeders = sorted(res, key=lambda h: -h.get("seeders", 0))
    keys = {"seeders": lambda h: -h.get("seeders", 0), "leechers": lambda h: -h.get("leechers", 0),
            "date": lambda h: -(h.get("added") or 0), "old": lambda h: (not h.get("added"), h.get("added") or 0),
            "name": lambda h: re.sub(r"[._]+", " ", h.get("title") or "").lower(),
            "big": lambda h: -h.get("size", 0), "small": lambda h: (not h.get("size"), h.get("size", 0))}
    return sorted(by_seeders, key=keys.get(how, keys["seeders"]))


def date_text(seconds):
    import time
    if not seconds:
        return ""
    t = time.gmtime(seconds)
    return "%04d-%02d-%02d" % (t.tm_year, t.tm_mon, t.tm_mday)  # not strftime: some tests stub it


def result_lines(h):
    if h.get("page") and not h.get("magnet") and not h.get("torrent_url"):
        return h["title"], "file-host links   %s" % h["source"]
    return h["title"], "%s seeders  %s leechers   %s   %s%s" % (
        h["seeders"], h.get("leechers", 0), size_text(h["size"]) if h["size"] else "size ?",
        (date_text(h.get("added")) + "   ") if h.get("added") else "", h["source"])
