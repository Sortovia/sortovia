"""Back up Kodi's video library, and notice when it suddenly shrinks.

A backup holds:
  videodb.xml       Kodi's own export (shows, episodes, movies, watched marks,
                    resume points). Kodi can put it back by itself:
                    Settings > Media > Library > Import library.
  library.json      2.3.5: every movie, show and episode with its watched mark and resume point (the weekly
                    full backup; Kodi's export is only made when picked, since Kodi shows its own window for it).
  MyVideosNNN.db    a copy of Kodi's database file, as a second safety net.
  (A copy made by the drive letter tool can also hold MyMusicNN.db.)
  backup-info.json  when it was made and how much was in the library.

It's saved on the library drive (_Kodi library backups) and on the phone when
kodi-share runs, never on the Xbox's own small storage (older versions saved
there too; those are cleared). The newest KEEP are kept on the drive; the phone
keeps them all. To restore, one backup is copied to Kodi's home folder first,
because Kodi's import browser can't see the external drive.
"""
import json
import re
import time

import xbmc
import xbmcvfs

HOME_DIR = "special://home/Kodi library backups/"
DRIVE_DIR = "_Kodi library backups"
KEEP = 5
EVERY = 24 * 3600          # automatic backup at most once a day
STAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{4}$")
VIDEO_DB, MUSIC_DB = "MyVideos", "MyMusic"
DB_MAX = 300 * 1024 * 1024  # a bigger database isn't copied (the XML still is)

RESTORE_HELP = (
    "How to put a library backup back\n\n"
    "1. Sortovia > Kodi library > Restore a backup: pick the date. Sortovia gets it ready in "
    "Kodi's Home folder (Kodi's own import can't see the external drive).\n"
    "2. In Kodi: Settings > Media > Library, and in the Videos part choose Import library.\n"
    "3. Choose Home folder > Kodi library restore > the date > OK.\n\n"
    "Kodi adds back every show, episode and movie whose video file is still there, with its "
    "information, watched marks and resume points. Artwork comes from Kodi's own cache where it can.\n\n"
    "The backups are on your library drive (folder _Kodi library backups) and on the phone "
    "(Download/SortoviaBackups) - not on this device's own storage.\n\n"
    "Tip: a source that covers the whole drive with a content type set (Movies or TV shows) "
    "overrides the TV and Movies folders inside it. Changing it can remove those from the "
    "library. Add only the folders themselves as sources.")


def _rpc(method, params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})))
    if "error" in reply:
        raise IOError("Kodi library: %s" % reply["error"].get("message"))
    return reply.get("result") or {}


def counts(rpc=_rpc):
    """{'movies': n, 'shows': n, 'episodes': n} from Kodi's library."""
    out = {}
    for key, method in (("movies", "VideoLibrary.GetMovies"), ("shows", "VideoLibrary.GetTVShows"),
                        ("episodes", "VideoLibrary.GetEpisodes")):
        r = rpc(method, {"limits": {"start": 0, "end": 1}})
        out[key] = int((r.get("limits") or {}).get("total", 0))
    return out


def counts_line(c):
    return "%d shows (%d episodes), %d movies" % (c.get("shows", 0), c.get("episodes", 0), c.get("movies", 0))


def shrunk(now, before):
    """A plain sentence if the library lost at least half its episodes or movies
    since the last backup, else ''."""
    lost = []
    for key, name in (("episodes", "TV episodes"), ("movies", "movies")):
        b, n = before.get(key, 0), now.get(key, 0)
        if b >= 10 and n * 2 <= b:
            lost.append("%s: %d then, %d now" % (name, b, n))
    return "; ".join(lost)


def _read(path):
    f = xbmcvfs.File(path)
    try:
        chunks = []
        while True:
            b = f.readBytes(1024 * 1024)
            if not b:
                break
            chunks.append(bytes(b))
        return b"".join(chunks)
    finally:
        f.close()


def _write(path, data):
    f = xbmcvfs.File(path, "w")
    try:
        ok = f.write(bytearray(data))
    finally:
        f.close()
    return ok is not False and xbmcvfs.exists(path)


def _find(folder, name, depth=3):
    """Path of a file called name in folder or its subfolders."""
    try:
        dirs, files = xbmcvfs.listdir(folder)
    except Exception:
        return None
    if name in files:
        return folder + name
    if depth:
        for d in dirs:
            hit = _find(folder + d + "/", name, depth - 1)
            if hit:
                return hit
    return None


def export_xml(rpc=_rpc, wait=600, sleep=time.sleep, work="special://temp/", tick=None):
    """Kodi's single-file library export, as bytes. Kodi also writes every poster
    and fan art into the export folder, so work should be on the big library
    drive, not the Xbox's own small storage. tick(seconds) is called while it waits."""
    tmp = "%skodisorter-export-%d/" % (work, int(time.time()))
    xbmcvfs.mkdirs(tmp)
    try:
        rpc("VideoLibrary.Export", {"options": {"path": tmp}})
        start = time.time()
        end = start + wait
        while time.time() < end:  # the export can finish after the call returns
            if tick:
                tick(int(time.time() - start))
            path = _find(tmp, "videodb.xml")
            if path:
                data = _read(path)
                if data.rstrip().endswith(b"</videodb>"):
                    return data
            sleep(1)
        raise IOError("Kodi's library export didn't finish within %d seconds" % wait)
    finally:
        try:
            xbmcvfs.rmdir(tmp, True)
        except Exception:
            pass


def newest_db(prefix=VIDEO_DB):
    """(name, bytes) of Kodi's video or music database file, or (None, None)."""
    db_re = re.compile(r"^%s(\d+)\.db$" % prefix, re.I)
    try:
        files = xbmcvfs.listdir("special://database/")[1]
    except Exception:
        return None, None
    dbs = sorted((int(m.group(1)), f) for f in files for m in [db_re.match(f)] if m)
    if not dbs:
        return None, None
    name = dbs[-1][1]
    path = "special://database/" + name
    try:
        if xbmcvfs.Stat(path).st_size() > DB_MAX:
            return None, None
        return name, _read(path)
    except Exception:
        return None, None


def fingerprint():
    """A checksum of Kodi's video database, which changes with anything in the library, including
    watched marks. "" if it can't be read or is too big to copy, so the backup goes ahead."""
    import hashlib
    data = newest_db()[1]
    return hashlib.md5(data).hexdigest() if data else ""


def is_full(base, stamp):
    """A full backup holds Kodi's own export (videodb.xml) or the whole list (library.json); a changes-only one doesn't."""
    try:
        return xbmcvfs.exists(base + stamp + "/videodb.xml") or xbmcvfs.exists(base + stamp + "/library.json")
    except Exception:
        return True


def _prune(base, keep=KEEP):
    """The newest `keep` full backups and the newest `keep` changes-only ones stay."""
    try:
        dirs = sorted(d for d in xbmcvfs.listdir(base)[0] if STAMP_RE.match(d))
    except Exception:
        return
    full = [d for d in dirs if is_full(base, d)]
    part = [d for d in dirs if d not in full]
    for d in (full[:-keep] + part[:-keep]) if keep else dirs:
        try:
            xbmcvfs.rmdir(base + d + "/", True)
        except Exception:
            pass


def drive_dir(dest):
    """'_Kodi library backups' at the root of the destination's drive (or in dest)."""
    if not dest:
        return None
    m = re.match(r"^(.*?(?<![A-Za-z])[A-Za-z]:[\\/]+)", dest)  # the drive letter, not "win-lib:"
    root = m.group(1) if m else (dest if dest.endswith(("/", "\\")) else dest + "/")
    return root + DRIVE_DIR + "/"


ITEM_KINDS = (("movie", "VideoLibrary.GetMovies", "movies", ["title", "file", "year", "playcount", "lastplayed", "resume", "dateadded"]),
              ("show", "VideoLibrary.GetTVShows", "tvshows", ["title", "file", "year", "playcount", "dateadded"]),
              ("episode", "VideoLibrary.GetEpisodes", "episodes", ["title", "file", "showtitle", "season", "episode",
                                                                   "playcount", "lastplayed", "resume", "dateadded"]))


def snapshot(rpc=_rpc):
    """Every movie, show and episode in the library: {"movie:<file>": {its details}}. Quick: no export."""
    out = {}
    for kind, method, key, props in ITEM_KINDS:
        for it in rpc(method, {"properties": props}).get(key) or []:
            it = dict((k, v) for k, v in it.items() if not k.endswith("id") and k != "label")
            r = it.get("resume")
            if isinstance(r, dict):
                it["resume"] = int(r.get("position") or 0)
            out["%s:%s" % (kind, it.get("file") or it.get("title"))] = it
    return out


def changes(before, now):
    """What happened to each item between two snapshots."""
    return {"added": dict((k, v) for k, v in now.items() if k not in before),
            "changed": dict((k, v) for k, v in now.items() if k in before and before[k] != v),
            "was": dict((k, before[k]) for k, v in now.items() if k in before and before[k] != v),
            "removed": dict((k, v) for k, v in before.items() if k not in now)}


def changes_line(ch):
    n = dict((k, len(ch.get(k) or {})) for k in ("added", "changed", "removed"))
    bits = ["%d %s" % (n[k], k) for k in ("added", "changed", "removed") if n[k]]
    return ", ".join(bits) or "nothing changed"


def make_backup(places, to_phone=None, rpc=_rpc, log=lambda m: None, work="special://temp/", full=True,
                items=None, tick=None, export=False, whole=None):
    """Back up to each folder in places (each ending in a slash) and, with
    to_phone(stamp, files), to the phone. Returns (info, [where it was saved]).
    full=False with items=changes(...): only the items that changed and the database copy are saved,
    without Kodi's slow export. full=True saves whole (a snapshot()) as library.json; Kodi's own export
    (videodb.xml) only with export=True, as Kodi shows its own window while it works (2.3.5).
    An empty library is never backed up, so a good backup isn't pushed out."""
    tick = tick or (lambda what, sec=0: None)
    c = counts(rpc)
    if not (c["episodes"] or c["movies"]):
        raise IOError("Kodi's library is empty - nothing to back up (the older backups are kept)")
    xml = export_xml(rpc, work=work, tick=lambda sec: tick("Kodi's export", sec)) if export else None
    if full and whole is None and not xml:
        whole = snapshot(rpc)
    tick("copying the library database")
    db_name, db = newest_db()
    stamp = time.strftime("%Y-%m-%d %H%M")
    info = {"made": stamp, "counts": c, "kodi": xbmc.getInfoLabel("System.BuildVersion"),
            "xml_bytes": len(xml or b""), "db": db_name, "kind": "full" if (full or xml) else "changes"}
    if items is not None:
        info["changes"] = changes_line(items)
    tick("saving")
    files = [("backup-info.json", json.dumps(info, indent=1).encode())]
    if xml:
        files.insert(0, ("videodb.xml", xml))
    if full and whole is not None:
        files.append(("library.json", json.dumps(whole, indent=1, sort_keys=True).encode("utf-8")))
    if items is not None:
        files.append(("changes.json", json.dumps(items, indent=1, sort_keys=True).encode("utf-8")))
    if db is not None:
        files.append((db_name, db))
    saved = []
    for base in places:
        if not base:
            continue
        folder = base + stamp + "/"
        try:
            xbmcvfs.mkdirs(folder)
            if all(_write(folder + n, d) for n, d in files):
                saved.append(base)
                _prune(base)
            else:
                log("backup: couldn't write everything to %s" % folder)
        except Exception as e:
            log("backup: %s failed: %s" % (base, e))
    if to_phone:
        try:
            if to_phone(stamp, files):
                saved.append("phone")
        except Exception as e:
            log("backup: phone failed: %s" % e)
    if not saved:
        raise IOError("the backup couldn't be saved anywhere")
    log("library backup %s: %s -> %s" % (stamp, counts_line(c), ", ".join(saved)))
    return info, saved


def list_backups(base=HOME_DIR):
    """[(stamp, info)] in base, newest first."""
    out = []
    try:
        dirs = xbmcvfs.listdir(base)[0]
    except Exception:
        return out
    for d in sorted((d for d in dirs if STAMP_RE.match(d)), reverse=True):
        try:
            info = json.loads(_read(base + d + "/backup-info.json").decode("utf-8"))
        except Exception:
            info = {}
        out.append((d, info))
    return out


LETTER_DIR_RE = re.compile(r"^Drive [A-Z]$")


def letter_bases(base):
    """The per-letter folders in a backup folder, such as <base>Drive E/."""
    try:
        return [base + d + "/" for d in sorted(xbmcvfs.listdir(base)[0]) if LETTER_DIR_RE.match(d)]
    except Exception:
        return []


def save_letter_copy(base, letter, stamp, counts_now, xml, databases, extra=()):
    """Save a backup whose addresses all use one drive letter, in <base>Drive X/<stamp>/. These sit
    apart from the dated backups, so those coming and going never removes them. Returns the folder."""
    parent = "%sDrive %s/" % (base, letter)
    folder = parent + stamp + "/"
    info = {"made": stamp, "counts": counts_now, "drive": letter, "xml_bytes": len(xml or b""), "db": ", ".join(n for n, _ in databases),
            "kodi": xbmc.getInfoLabel("System.BuildVersion")}
    files = [("backup-info.json", json.dumps(info, indent=1).encode()), ] + list(databases) + list(extra)
    if xml:
        files.append(("videodb.xml", xml))
    xbmcvfs.mkdirs(folder)
    if not all(_write(folder + n, d) for n, d in files):
        raise IOError("couldn't save the backup to %s" % folder)
    _prune(parent)
    return folder


def existing_copy(base, letter, databases):
    """The date of the newest backup already holding exactly these [(name, bytes)] databases, in the
    letter's own folder or the dated backups, or "" if any of them hasn't been saved as it is now."""
    newest = ""
    for name, data in databases:
        found = ""
        for parent in ("%sDrive %s/" % (base, letter), base):
            for stamp, _ in list_backups(parent):
                path = parent + stamp + "/" + name
                try:
                    if xbmcvfs.exists(path) and _read(path) == data:
                        found = max(found, stamp)
                        break
                except Exception:
                    pass
        if not found:
            return ""
        newest = max(newest, found)
    return newest


RESTORE_DIR = "special://home/Kodi library restore/"


def stage_restore(base, stamp):
    """Copy one backup's videodb.xml to Kodi's home folder, where Kodi's Import library
    can find it (its file browser can't see the Xbox's external drive). Returns the folder."""
    folder = RESTORE_DIR + stamp + "/"
    try:
        xbmcvfs.rmdir(RESTORE_DIR, True)  # only the one being restored stays
    except Exception:
        pass
    xbmcvfs.mkdirs(folder)
    if not _write(folder + "videodb.xml", _read(base + stamp + "/videodb.xml")):
        raise IOError("couldn't copy the backup to Kodi's home folder")
    return folder
