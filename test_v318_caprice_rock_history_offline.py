"""Synthetic source metadata, no Spotify access or live requests."""
import ast
import unittest
from pathlib import Path
import v318_caprice_rock_history as cap

SID = "caprice_dream_pop"

def page(rows, label="DREAM POP"):
    body = "".join(f"<tr><td>{clock}</td><td>{song}</tr>" for clock, song in rows)
    # Mimic the malformed unclosed title/current-song cells of the official history.
    return (f"<title>Channel: RADCAP - {label} - Playback History</title>"
            "<table id='list-history'><tr><td><table>"
            "<tr><td>Played @</td><td><b>Song Title</b></td></tr>"
            + body + "</table></td></tr></table>")

def current(plays):
    return [(f"{a}|{t}", a, t) for a, t in plays]

class HistoryTests(unittest.TestCase):
    def test_parser_midnight_and_hyphens(self):
        p = cap.parse_html(page([("00:01:04", "Artist A - Song &amp; More - Live"),
                                 ("23:58:02", "Artist B - Song B"),
                                 ("bad", "Wrong - Row")]), SID)
        self.assertEqual(list(p), [("Artist A", "Song & More - Live"), ("Artist B", "Song B")])
        self.assertEqual(p.rows[1][0], "23:58:02")
        self.assertFalse(cap.parse_html(page([("00:02:03", "A - B")], "OTHER"), SID))

    def test_first_poll_repeated_track_and_independent_cursors(self):
        state = {}
        old = cap.parse_html(page([("23:55:03", "Artist A - Track A"),
                                   ("23:52:01", "Artist B - Track B")]), SID)
        self.assertEqual(cap.new_arrivals(SID, old, current(old), state, now=10), current(old)[:1])
        new = cap.parse_html(page([("00:03:00", "Artist A - Track A"),
                                   ("23:59:07", "Artist C - Track C"),
                                   ("23:55:03", "Artist A - Track A")]), SID)
        self.assertEqual(cap.new_arrivals(SID, new, current(new), state, now=20), current(new)[:2])
        self.assertEqual(cap.new_arrivals(SID, new, current(new), state, now=30), [])
        other = "caprice_post_rock"
        self.assertEqual(cap.new_arrivals(other, new, current(new), state, now=30), current(new)[:1])
        prev = dict(state)
        self.assertEqual(cap.new_arrivals(SID, cap.Plays(), [], state, now=40), [])
        self.assertEqual(state, prev)

    def test_gap_does_not_import_history(self):
        state = {}
        old = cap.Plays([("02:00:00", "A", "B")])
        cap.new_arrivals(SID, old, current(old), state, now=1)
        new = cap.Plays([("03:00:00", "C", "D"), ("02:55:00", "E", "F")])
        self.assertEqual(cap.new_arrivals(SID, new, current(new), state, now=3600), current(new)[:1])

    def test_station_labels(self):
        self.assertTrue(cap.non_music(SID, "Radio Caprice", "Dream Pop - station ID"))
        self.assertFalse(cap.non_music(SID, "Example Band", "Radio Song"))
        self.assertFalse(cap.non_music("other_station", "Radio Caprice", "Jingle"))

    def test_all_station_identity_and_cursor_isolation(self):
        state = {}
        self.assertEqual(len(cap.STATIONS), 12)
        for sid, (_, _, label) in cap.STATIONS.items():
            tracks = cap.parse_html(page([("10:00:01", "Synthetic Artist - Track")], label), sid)
            self.assertEqual(len(tracks), 1)
            self.assertEqual(cap.new_arrivals(sid, tracks, current(tracks), state, now=1), current(tracks))
            self.assertEqual(cap.new_arrivals(sid, tracks, current(tracks), state, now=2), [])
        self.assertEqual(len(state), 12)

    def test_observed_heavy_artist_policy(self):
        from vuurland_music_policy import global_music_reject_reason
        self.assertTrue(global_music_reject_reason("Every Time I Die", "Synthetic Test"))
        self.assertFalse(global_music_reject_reason("TTNG", "Synthetic Test"))
        self.assertFalse(global_music_reject_reason("Amenra", "Synthetic Test"))

    def test_slow_consumer_and_restart(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root, patch.dict(cap.os.environ, {cap.SPOOL_ENV: root}):
            state = {}
            def consume():
                t = cap.fetch_tracks(SID)
                return cap.new_arrivals(SID, t, current(t), state, now=200)
            def capture(n):
                t = cap.Plays([(f"01:00:{i:02}", "Artist", str(i)) for i in range(n, n-20, -1)])
                cap.record_observation(SID, cap.journal_path(root, SID), t, now_ns=(100+n)*10**9)
            capture(20)
            self.assertEqual([x[-1] for x in consume()], ["20"])
            for i in range(21, 50):
                capture(i)
            self.assertEqual([x[-1] for x in reversed(consume())], list(map(str, range(21,50))))
            self.assertEqual(consume(), [])
            cap.journal_path(root, SID).unlink()
            capture(51)
            self.assertEqual([x[-1] for x in consume()], ["51", "50"])
            self.assertEqual(consume(), [])

    def test_wiring(self):
        text = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        order = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "RADIO_SOURCE_ORDER" for t in n.targets))
        self.assertEqual(len(order), len(set(order)))
        for sid in cap.STATIONS:
            self.assertIn(sid, order)
            self.assertIn(f'"{sid}": (', text)
        self.assertIn('v318.new_arrivals(sid, source["tracks"], current, cache)', text)
        self.assertIn('v318.non_music(source, artist, title)', text)

if __name__ == "__main__":
    unittest.main()
