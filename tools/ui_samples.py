"""Every page of the 2.0 window built with sample data: for the PNG renderer and for making the images."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "addon", "script.kodisorter"))

STATUS = {"downloads": 3, "drive": "D:\\", "free": "1.2 TB free", "used": 0.62, "version": "2.0"}
CTX = {"xbox": True, "last": "Phone Download  ->  D:\\", "resume": "", "rd_who": "demo-user (premium until 2027-01-04)",
       "rd_where": "the phone", "rd_auto": True, "comics_left": 0, "turn": "upright", "backup_line": "today 3:10 AM",
       "dev": False, "rd_failed": 2, "text_size": "normal"}

HOME = {"phone": True, "rd": "Real-Debrid premium", "active": 3, "speed": "4.1 MB/s", "rows": [
    {"name": "Prairie Kings S03 1080p", "tag": "REAL-DEBRID", "info": "3.1 MB/s  \u00b7  6 min left",
     "frac": 0.72},
    {"name": "Clay Modeling for Beginners", "tag": "YOUTUBE", "info": "0.8 MB/s  \u00b7  4 min left",
     "frac": 0.41},
    {"name": "The Lanterns - Night Ferry (2024) FLAC", "tag": "PHONE", "info": "0.2 MB/s  \u00b7  22 min left", "frac": 0.18},
    {"name": "Starfall Omnibus One (cbz)", "tag": "BIGLYBT", "info": "No peers yet", "frac": 0, "state": "Waiting"}],
    "finished": "2 finished today and moved to D:\\ by themselves",
    "new": [("Harbor Lights S04E03", "TV  \u00b7  20 min ago"), ("The Long Orbit (2024)", "Movies  \u00b7  2 h ago"),
            ("Home Studio: Mixing Basics", "Tutorials  \u00b7  today"), ("Velvet Static - Daybreak",
                                                                          "Music  \u00b7  yesterday")],
    "auto": True, "last": "Today 7:42 PM  \u00b7  14 files"}
DOWNLOADS = {"active": 3, "speed": "4.1 MB/s", "auto": True, "shown": "all",
             "filters": [("all", "All", 6), ("active", "Downloading", 3), ("waiting", "Waiting", 1),
                         ("done", "Finished", 1), ("failed", "Failed", 1)],
             "rows": [dict(HOME["rows"][0], info="4.3 GB  \u00b7  on this Xbox", right="3.1 MB/s  \u00b7  6 min"),
                      dict(HOME["rows"][1], info="1080p  \u00b7  on the phone", right="0.8 MB/s  \u00b7  4 min"),
                      dict(HOME["rows"][2], info="412 MB  \u00b7  phone torrent", right="0.2 MB/s  \u00b7  22 min"),
                      dict(HOME["rows"][3], info="1.9 GB  \u00b7  BiglyBT", right="No peers yet", state_color="FF93A3AF"),
                      {"name": "Harbor Lights S04E03 1080p", "tag": "REAL-DEBRID", "info": "1.4 GB  \u00b7  moved to D:\\TV",
                       "frac": 1, "state": "Done", "state_color": "FF4CD07D", "right": "In your library"},
                      {"name": "Glass Office S02 2160p HDR", "tag": "REAL-DEBRID", "info": "38 GB  \u00b7  Real-Debrid "
                       "could not fetch it", "frac": 0.04, "state": "Failed", "state_color": "FFE5534B",
                       "right": "Select to retry"}],
             "buttons": [("pause", "Pause all"), ("retry", "Retry failed"), ("move", "Move to D:\\"),
                         ("clear", "Clear finished"), ("at_once", "At once: 4"), ("rd", "Real-Debrid lists")]}
SEARCH = {"query": "clay modeling", "cats": ("tutorials",), "source": "both", "sort": "best",
          "summary": "38 results  \u00b7  12 YouTube  \u00b7  26 torrents", "more": True, "results": [
              {"ticked": True, "tag": "YOUTUBE", "title": "Clay Modeling for Complete Beginners",
               "meta": "Studio Ada  \u00b7  42:18  \u00b7  1.2M views  \u00b7  3 months ago"},
              {"ticked": True, "tag": "TORRENT", "title": "Open Course - Clay Modeling: The Complete Course 2025",
               "meta": "Tutorials  \u00b7  6.8 GB  \u00b7  214 seeders  \u00b7  TorrentGalaxy", "note": "Ready on Real-Debrid"},
              {"tag": "YOUTUBE", "title": "Sculpting Small Figures (full course)",
               "meta": "Maker Lane  \u00b7  1:58:04  \u00b7  410K views  \u00b7  1 year ago"},
              {"tag": "TORRENT", "title": "Free Workshop - Fundamentals of Clay",
               "meta": "Tutorials  \u00b7  3.1 GB  \u00b7  88 seeders  \u00b7  1337x"},
              {"tag": "YOUTUBE", "title": "5 Clay Tricks You Should Know",
               "meta": "Kiln Notes  \u00b7  12:40  \u00b7  96K views  \u00b7  2 weeks ago", "note": "In your library",
               "note_color": "FF4CD07D"},
              {"tag": "TORRENT", "title": "Community Upload - Clay Masterclass 1080p",
               "meta": "Tutorials  \u00b7  11.4 GB  \u00b7  37 seeders  \u00b7  Jackett"},
              {"tag": "TORRENT", "title": "one more", "meta": "x"}]}

GROUPS = ("transfer", "music", "music_art", "dj", "music_undo", "library", "comics", "maintenance", "settings",
          "rd_settings", "yt_settings", "help", "rd_lists", "general", "g_updates", "g_sorting", "g_phone", "g_data")


MISSING = [dict({"q": "Harbor Lights S03E%02d" % e, "meta": "Episode %d  \u00b7  aired 2024-06-26" % e},
                **({"downloading": True} if e == 2 else {})) for e in range(1, 9)]  # 2.2.2: the green label


def all_pages():
    """[(name, Page)]"""
    import shell
    import ui_pages
    out = []
    for g in GROUPS:
        title, sub, items, _ = ui_pages.cards(g, CTX)
        out.append((g, shell.cards_page(g, title, sub, items, STATUS, current=ui_pages.side_place(g))))
    for extra in ("home", "downloads", "search"):
        maker = getattr(shell, extra + "_page", None)
        sample = globals().get(extra.upper())
        if maker and sample:
            out.append((extra, maker(STATUS, **sample)))
    # 2.0.7: the search page showing missing episodes (and its chosen Missing episodes button)
    if globals().get("SEARCH"):
        out.append(("search-missing", shell.search_page(STATUS, **dict(SEARCH, missing=MISSING))))
        # 2.2.0: every search sort, missing sort and Discover list chosen, the hide switch both ways, every genre
        for key, _ in shell.SORTS:
            out.append(("search", shell.search_page(STATUS, **dict(SEARCH, sort=key))))
        for key, _ in shell.MISS_SORTS:
            for hide in (False, True):
                out.append(("search-missing", shell.search_page(STATUS, **dict(SEARCH, missing=MISSING, miss_sort=key,
                                                                                 miss_hide=hide))))
        import discover
        for key, _ in shell.DISC_LISTS:
            for genre in [""] + [g for g, _, _ in discover.GENRES]:
                out.append(("search-discover", shell.search_page(STATUS, **dict(
                    SEARCH, discover={"rows": MISSING, "list": key, "genre": genre}))))
    # every filter button at every count length (1-4 digits), chosen and not: a count's width sets the button's
    import dlview
    for digits in (1, 2, 3, 4):
        n = int("9" * digits)
        filters = [(k, label, n) for k, label in dlview.FILTERS]
        for shown, _ in dlview.FILTERS:
            out.append(("downloads", shell.downloads_page(STATUS, filters=filters, shown=shown)))
    # 2.0.10: the dialogs in the new look: messages of every height (1-10 lines), with one or two buttons,
    # and pick lists (one, several)
    for n in range(1, 11):
        msg = "\n".join("Line %d of a message." % i for i in range(n))
        out.append(("dialog-%d" % n, shell.message_page("Sortovia", msg, ["OK"])))
        out.append(("dialog-%d-yn" % n, shell.message_page("Sortovia", msg, ["No", "Yes"])))
    items = [("Pick %d" % i, "detail %d" % i) for i in range(20)]
    out.append(("pick", shell.pick_page("Pick one", items)))
    out.append(("pick-multi", shell.pick_page("Tick several", items, ticked={1, 3})))
    long_text = "\n".join("Line %d of the guide, with enough words to look like real text on the page." % i
                           for i in range(40))
    for buttons in (["Close"], ["No", "Yes"]):
        out.append(("text-%d" % len(buttons), shell.text_page("Guide", shell.text_lines(long_text), 16, buttons)))
    out.append(("welcome", shell.welcome_page(
        "Welcome to Sortovia", "Sortovia tidies your downloads into the folders Kodi understands:",
        ["TV\\Show\\Season 01", "Movies\\Title (Year)", "Comics\\Series", "Tutorials\\Program"],
        "New in this version: a welcome screen, a guide you can read on the TV, and a choice of what to sort.\n\n"
        "It always shows you the plan first, and nothing moves until you say so.\n\n"
        "Sortovia began as a tool for Kodi on an Xbox, with a phone as the hotspot. It's now capable of much more: "
        "it's built for Kodi on other devices too, and adds comic tools, library backups, Real-Debrid downloads "
        "and importing files from your phone.\n\nEvery step is in the guide, under Help.")))
    kinds = {"Funk": "both", "Trap": "discogs", "House": "lastfm"}
    names = ["Funk", "Trap", "House", "Hip Hop / Rap", "Drum and Bass", "Electro Swing"] + ["Genre %d" % i for i in range(50)]
    out.append(("genres", shell.genre_page("GRiZ", "6 tracks", names[:40], kinds, ["Funk", "House", "Genre 3"], 0, 2)))
    out.append(("genres-last", shell.genre_page("GRiZ", "6 tracks", names[40:], kinds, [], 1, 2, one_track=False)))
    out.append(("qr", shell.qr_page("Sign in to Real-Debrid", "Scan the code with your phone's camera. It opens "
                                   "Real-Debrid for this sign-in - tap Allow.\n\nOr open [B]real-debrid.com/device[/B] "
                                   "and type:\n\n[B]ABCD1234[/B]", shell.icon("logo"), "Waiting... 9 min left")))
    out.append(("progress", shell.progress_page("Moving files", "3 of 12\nTV/Show/Season 01/Show S01E03.mkv", 25)))
    return out
