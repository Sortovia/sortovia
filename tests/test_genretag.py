"""Finding genres: matching a real source's replies, the person's list, and when a genre is kept."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon", "script.kodisorter"))
import genretag as g  # noqa: E402

LIST = g.DEFAULT_GENRES


def replying(reply):
    seen = []

    def fetch(url, headers):
        seen.append((url, headers))
        return json.dumps(reply).encode("utf-8")
    fetch.seen = seen
    return fetch


def release(title, style=(), genre=(), fmt=("File", "MP3")):
    return {"title": title, "style": list(style), "genre": list(genre), "format": list(fmt)}


class Names(unittest.TestCase):
    def test_spellings_become_the_name_on_the_list(self):
        for raw, wanted in (("dub step", "Dubstep"), ("BROSTEP", "Dubstep"), ("DnB", "Drum & Bass"),
                            ("Drum n Bass", "Drum & Bass"), ("hip-hop", "Hip Hop"), ("Breaks", "Breakbeat"),
                            ("livetronica", "Electronic Jam Band"), ("basshouse", "Bass House")):
            self.assertEqual(g.combine({"lastfm": [raw], "discogs": [raw]}, LIST)["keep"], [wanted], raw)

    def test_the_persons_own_spelling_wins(self):
        self.assertEqual(g.combine({"lastfm": ["dnb"], "discogs": ["dnb"]}, ["drum and bass"])["keep"], ["drum and bass"])

    def test_a_name_on_the_list_is_not_merged_into_a_similar_one(self):
        out = g.combine({"lastfm": ["Indie Rock", "Indie"], "discogs": ["Indie Rock"]}, ["Indie", "Indie Rock"])
        self.assertEqual(out["keep"], ["Indie Rock"])
        self.assertEqual(out["single"], [("Indie", "Last.fm")])

    def test_a_shared_name_matches_either_side_of_a_slash(self):
        self.assertEqual(g.combine({"discogs": ["Funk / Soul"], "lastfm": ["funk"]}, LIST)["keep"], ["Funk"])

    def test_junk_is_dropped_and_other_tags_are_listed(self):
        out = g.combine({"lastfm": ["seen live", "Glitch Hop"]}, LIST)
        self.assertEqual(out["unlisted"], ["Glitch Hop"])

    def test_typed_list_has_no_repeats(self):
        self.assertEqual(g.parse_list(" Dubstep, dub-step ;  Riddim\nHouse,"), ["Dubstep", "Riddim", "House"])


class KeepRule(unittest.TestCase):
    def test_one_source_is_not_enough(self):
        out = g.combine({"discogs": ["Dubstep"]}, LIST)
        self.assertEqual(out["keep"], [])
        self.assertEqual(out["single"], [("Dubstep", "Discogs")])

    def test_two_sources_are_enough(self):
        self.assertEqual(g.combine({"discogs": ["Dubstep"], "lastfm": ["dubstep"]}, LIST)["keep"], ["Dubstep"])

    def test_beatport_alone_is_enough_and_comes_first(self):
        out = g.combine({"discogs": ["House"], "lastfm": ["House"], "beatport": ["Bass House"]}, LIST)
        self.assertEqual(out["keep"], ["Bass House", "House"])

    def test_the_tag_is_one_readable_line(self):
        self.assertEqual(g.format_tag(["Dubstep", "Riddim"]), "Dubstep / Riddim")


class Titles(unittest.TestCase):
    def test_credits_and_standard_versions_go_but_remixes_stay(self):
        for raw, wanted in (("Song (feat. Someone)", "Song"), ("Song ft. Someone", "Song"), ("Song [Original Mix]", "Song"),
                            ("Song (Extended Mix)", "Song"), ("Song - Original Mix", "Song"),
                            ("Song (Skrillex Remix)", "Song (Skrillex Remix)"),
                            ("Soft Skin", "Soft Skin")):
            self.assertEqual(g.clean_title(raw), wanted)

    def test_first_credited_artist_is_searched(self):
        self.assertEqual(g.main_artist("Antiserum feat. Mayhem"), "Antiserum")


class Discogs(unittest.TestCase):
    def ask(self, *results, artist="RL Grime"):
        return g.lookup_discogs(replying({"results": list(results)}), artist, "Song")

    def test_marks_on_artist_names_are_ignored(self):
        self.assertEqual(self.ask(release("Buku (2) - Janky EP", ["Trap"], ["Hip Hop"]), artist="Buku"), ["Trap", "Hip Hop"])
        self.assertEqual(self.ask(release("Antiserum* & Mayhem (7) - Bangladesh", ["Dubstep"]), artist="Antiserum"), ["Dubstep"])

    def test_a_longer_name_is_a_different_artist(self):
        self.assertEqual(self.ask(release("Professor Green - Album", ["Grime"]), artist="Prof"), [])

    def test_the_is_optional(self):
        self.assertEqual(self.ask(release("The Chemical Brothers - Album", ["Big Beat"]), artist="Chemical Brothers"), ["Big Beat"])

    def test_one_odd_album_is_outvoted(self):
        plain = release("Gramatik - Coffee Shop Selection", ["Downtempo"], ["Electronic"])
        odd = release("Gramatik - The Age Of Reason", ["Dubstep", "Glitch"], ["Electronic"])
        self.assertEqual(self.ask(plain, plain, plain, plain, odd, artist="Gramatik"), ["Downtempo", "Electronic"])

    def test_compilations_count_only_when_there_is_nothing_else(self):
        album = release("Pretty Lights - Album", ["Downtempo"])
        box = release("Pretty Lights - Box", ["Electro"], fmt=("CD", "Compilation"))
        self.assertEqual(self.ask(album, box, artist="Pretty Lights"), ["Downtempo"])
        self.assertEqual(self.ask(box, artist="Pretty Lights"), ["Electro"])

    def test_the_token_goes_in_a_header_and_never_the_address(self):
        fetch = replying({"results": []})
        g.lookup_discogs(fetch, "A", "B", "secret")
        url, headers = fetch.seen[0]
        self.assertNotIn("secret", url)
        self.assertEqual(headers["Authorization"], "Discogs token=secret")

    def test_a_refusal_is_explained(self):
        with self.assertRaises(g.SourceError) as e:
            g.lookup_discogs(replying({"message": "You are making requests too quickly."}), "A", "B")
        self.assertIn("too quickly", str(e.exception))


class LastFm(unittest.TestCase):
    def test_weak_tags_are_left_out(self):
        reply = {"toptags": {"tag": [{"name": "dubstep", "count": 100}, {"name": "riddim", "count": 12},
                                     {"name": "cats", "count": 2}]}}
        self.assertEqual(g.lookup_lastfm(replying(reply), "A", "B", "k"), ["dubstep", "riddim"])

    def test_a_single_tag_can_arrive_alone(self):
        reply = {"toptags": {"tag": {"name": "jungle", "count": 100}}}
        self.assertEqual(g.lookup_lastfm(replying(reply), "A", "B", "k"), ["jungle"])

    def test_an_unknown_track_is_not_a_failure(self):
        self.assertEqual(g.lookup_lastfm(replying({"error": 6, "message": "Track not found"}), "A", "B", "k"), [])

    def test_a_wrong_key_stops_with_a_reason(self):
        with self.assertRaises(g.SourceError):
            g.lookup_lastfm(replying({"error": 10, "message": "Invalid API key"}), "A", "B", "k")


class Scan(unittest.TestCase):
    SONG = {"file": "a.mp3", "folder": "x/", "artist": "RL Grime", "title": "Pockets", "genres": "Electronic"}

    def run_it(self, songs, sources, cache=None, stop_at=None):
        waits = []
        out = g.scan(songs, sources, LIST, {} if cache is None else cache,
                     lambda i, n, name: i == stop_at, waits.append)
        return out + (waits,)

    def test_a_rerun_asks_only_about_what_is_missing(self):
        asked = []
        source = ("discogs", lambda a, t: asked.append(t) or ["Trap"], 1)
        cache = {}
        self.run_it([self.SONG], [source], cache)
        rows = self.run_it([self.SONG], [source], cache)[0]
        self.assertEqual(asked, ["Pockets"])
        self.assertEqual(rows[0]["single"], [("Trap", "Discogs")])

    def test_nothing_found_is_asked_again_next_time(self):
        asked = []
        source = ("discogs", lambda a, t: asked.append(t) or [], 1)
        cache = {}
        self.run_it([self.SONG], [source], cache)
        self.run_it([self.SONG], [source], cache)
        self.assertEqual(len(asked), 2)

    def test_a_failing_source_stops_but_the_other_carries_on(self):
        def broken(a, t):
            raise g.SourceError("Invalid API key")
        asked = []
        other = dict(self.SONG, file="b.mp3", title="Other")
        rows, failed, stopped, _ = self.run_it(
            [self.SONG, other], [("lastfm", broken, 0), ("discogs", lambda a, t: asked.append(t) or ["Trap"], 0)])
        self.assertEqual(failed, {"lastfm": "Invalid API key"})
        self.assertEqual(len(asked), 2)
        self.assertFalse(stopped)
        self.assertEqual(len(rows), 2)

    def test_it_waits_between_real_questions_only(self):
        source = ("discogs", lambda a, t: ["Trap"], 1.1)
        cache = {}
        self.assertEqual(self.run_it([self.SONG], [source], cache)[3], [1.1])
        self.assertEqual(self.run_it([self.SONG], [source], cache)[3], [])

    def test_the_same_file_listed_twice_is_asked_once(self):
        asked = []
        self.run_it([self.SONG, dict(self.SONG)], [("discogs", lambda a, t: asked.append(t) or [], 0)])
        self.assertEqual(len(asked), 1)

    def test_stopping_keeps_what_was_found(self):
        other = dict(self.SONG, file="b.mp3")
        rows, _, stopped, _ = self.run_it([self.SONG, other], [("discogs", lambda a, t: ["Trap"], 0)], stop_at=1)
        self.assertTrue(stopped)
        self.assertEqual(len(rows), 1)

    def test_the_report_says_nothing_changed_and_what_to_add(self):
        rows = self.run_it([self.SONG], [("discogs", lambda a, t: ["Glitch Hop", "Dubstep"], 0)])[0]
        text = g.report(rows, ["Discogs: used"])
        self.assertIn("no files were changed", text)
        self.assertIn("Now: Electronic", text)
        self.assertIn("One source only: Dubstep (Discogs)", text)
        self.assertIn("Glitch Hop (1)", text)


class ArtistStep(unittest.TestCase):
    def row(self, artist, title, discogs=(), lastfm=()):
        out = g.combine({"discogs": list(discogs), "lastfm": list(lastfm)}, LIST)
        out.update(artist=artist, title=title, current="", found={"discogs": list(discogs), "lastfm": list(lastfm)})
        return out

    def test_found_on_both_comes_first_and_starts_on(self):
        groups = g.group_by_artist([self.row("GRiZ", "One", ["Funk", "Glitch"]), self.row("GRiZ feat. X", "Two", ["Future Jazz"])])
        self.assertEqual(len(groups), 1)
        sources = g.artist_suggestions(groups[0], ["dubstep", "funk"], LIST)
        self.assertEqual(g.kind_of(sources["Funk"]), "both")
        self.assertEqual(g.kind_of(sources["Glitch"]), "discogs")
        self.assertEqual(g.kind_of(sources["Dubstep"]), "lastfm")
        order = g.order_genres(LIST, sources)
        self.assertEqual(order[:4], ["Funk", "Future Jazz", "Glitch", "Dubstep"])
        self.assertEqual(order[4], "Acid")
        self.assertEqual(g.default_picks(order, sources), ["Funk"])

    def test_nothing_starts_on_when_the_sources_never_agree(self):
        sources = g.suggestions(["Trap"], ["dubstep"], LIST)
        self.assertEqual(g.default_picks(g.order_genres(LIST, sources), sources), [])

    def test_a_track_has_its_own_suggestions(self):
        row = self.row("A", "T", ["Trap"], ["trap"])
        self.assertEqual(g.kind_of(g.track_suggestions(row, [], LIST)["Trap"]), "both")

    def test_choices_decide_what_is_written(self):
        rows = [self.row("GRiZ", "Smash the Funk (feat. X)", ["Dubstep"], ["dubstep"]), self.row("GRiZ", "Other"), self.row("Zomboy", "Z", ["Dubstep"], ["dubstep"])]
        g.apply_choices(rows, {"griz": {"genres": ["Funk", "Glitch"], "tracks": {"other": ["Dubstep"]}}})
        self.assertEqual(rows[0]["keep"], ["Funk", "Glitch"])
        self.assertEqual(rows[1]["keep"], ["Dubstep"])
        self.assertEqual(rows[2]["keep"], [])  # the sources agreed, but nobody reviewed this artist
        self.assertIn("Artist not reviewed", g.report(rows[2:], []))

    def test_a_big_artist_is_sampled_across_the_list(self):
        songs = [{"artist": "Big", "file": str(i)} for i in range(100)] + [{"artist": "Small", "file": "s"}]
        chosen, rest = g.sample_songs(songs, 20)
        self.assertEqual(len(chosen), 21)
        self.assertEqual(len(rest), 80)
        self.assertIn("80", [s["file"] for s in chosen])

    def test_artist_tags_come_from_lastfm(self):
        fetch = replying({"toptags": {"tag": [{"name": "trap", "count": 100}]}})
        self.assertEqual(g.lookup_lastfm_artist(fetch, "RL Grime", "k"), ["trap"])
        self.assertIn("artist.gettoptags", fetch.seen[0][0])


class Featured(unittest.TestCase):
    def test_credited_artists(self):
        self.assertEqual(g.credited("GRiZ feat. Big Gigantic & Probcause"), [g.key("GRiZ"), g.key("Big Gigantic"), g.key("Probcause")])

    def test_featured_artists_lend_their_genres(self):
        choices = {"griz": {"genres": ["Funk"]}, g.key("Big Gigantic"): {"genres": ["Electro Funk", "Jam Band"]},
                   "probcause": {"genres": ["Hip Hop"]}}
        rows = [{"artist": "GRiZ feat. Big Gigantic & Probcause", "title": "Good Times"}]
        self.assertEqual(g.featured_genres(rows, choices), ["Electro Funk", "Jam Band", "Hip Hop"])
        self.assertEqual(g.featured_genres([{"artist": "GRiZ", "title": "Solo"}], choices), [])

    def test_featured_genres_come_after_the_found_ones(self):
        sources = g.with_featured({"Funk": {"discogs", "lastfm"}}, ["Hip Hop", "Funk"])
        self.assertEqual(sources["Hip Hop"], {"artists"})
        self.assertEqual(g.order_genres(["Ambient", "Hip Hop", "Funk"], sources), ["Funk", "Hip Hop", "Ambient"])

    def test_a_track_choice_beats_its_artist(self):
        rows = [{"artist": "GRiZ", "title": "Crossover", "single": []}, {"artist": "GRiZ", "title": "Usual", "single": []}]
        g.apply_choices(rows, {"griz": {"genres": ["Funk"], "tracks": {g.key("Crossover"): ["Dubstep"]}}})
        self.assertEqual([r["keep"] for r in rows], [["Dubstep"], ["Funk"]])


class ScreenChoices(unittest.TestCase):
    def test_found_genres_off_the_list_show_and_tagged_ones_start_ticked(self):
        genres = ["Dubstep", "Funk"]
        rows = [{"artist": "GRiZ", "title": "A", "current": "Funk / Electro Soul",
                 "found": {"discogs": ["Dubstep", "Glitch Hop"], "lastfm": ["dubstep", "seen live", "future funk"]}},
                {"artist": "GRiZ", "title": "B", "current": "",
                 "found": {"lastfm": ["future funk", "one off"]}}]
        sources = g.suggestions(["Dubstep"], ["dubstep"], genres)
        names, out, start = g.screen_choices(rows, sources, genres)
        self.assertIn("Glitch Hop", names)        # a release source gave it
        self.assertIn("Future Funk", names)       # came up twice
        self.assertNotIn("One Off", names)        # once, from a tag source only
        self.assertNotIn("Seen Live", names)      # junk
        self.assertIn("Electro Soul", names)      # already in the tags
        self.assertEqual(start, ["Dubstep", "Funk", "Electro Soul"])

    def test_new_genres_are_offered_for_the_list(self):
        choices = {"griz": {"genres": ["Funk", "Glitch Hop"], "tracks": {"a": ["Future Funk", "Funk"]}}}
        self.assertEqual(g.new_genres(choices, ["Funk", "Dubstep"]), ["Glitch Hop", "Future Funk"])


if __name__ == "__main__":
    unittest.main()
