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
        self.assertGreaterEqual(len(cap.STATIONS), 20)
        for sid, (_, _, label) in cap.STATIONS.items():
            tracks = cap.parse_html(page([("10:00:01", "Synthetic Artist - Track")], label), sid)
            self.assertEqual(len(tracks), 1)
            self.assertEqual(cap.new_arrivals(sid, tracks, current(tracks), state, now=1), current(tracks))
            self.assertEqual(cap.new_arrivals(sid, tracks, current(tracks), state, now=2), [])
        self.assertEqual(len(state), len(cap.STATIONS))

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

    def test_exact_caprice_redirect_only(self):
        from unittest.mock import patch, Mock
        from urllib.error import HTTPError
        from email.message import Message
        path = cap.STATIONS[SID][1]
        url = "http://radcap.ru/playback-history/" + path
        headers = Message()
        headers["Location"] = url
        error = HTTPError(cap.BASE + path, 301, "Moved", headers, None)
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.headers = Message()
        response.headers["Content-Type"] = "text/html"
        response.read.return_value = b"synthetic"
        opener = Mock()
        opener.open.side_effect = [error, response]
        with patch.object(cap, "build_opener", return_value=opener):
            self.assertEqual(cap._read_history_body(path), b"synthetic")
        self.assertEqual(opener.open.call_args_list[1].args[0].full_url, url)
        headers.replace_header("Location", "http://example.invalid/metadata")
        opener.reset_mock()
        opener.open.side_effect = HTTPError(cap.BASE+path, 301, "Moved", headers, None)
        with patch.object(cap, "build_opener", return_value=opener):
            with self.assertRaises(HTTPError):
                cap._read_history_body(path)
        self.assertEqual(opener.open.call_count, 1)

    def test_five_new_sources_wired(self):
        text = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        order = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "RADIO_SOURCE_ORDER" for t in n.targets))
        self.assertGreaterEqual(len(order), 109)
        for sid in ("black_corvette", "soma_digitalis", "kexp_pacific_notions",
                    "soma_lush", "soma_indiepop"):
            self.assertIn(sid, order)
            self.assertIn(f'"{sid}": (', text)
            self.assertIn(f'"__last_radio_key_{sid}"', text)
        self.assertIn('v302.pacific_arrivals(source["tracks"], current, cache)', text)

    def test_pacific_show_identity_and_cursor(self):
        from datetime import datetime, timezone
        import v302_kexp_astral_plane as kexp
        now = datetime(2026, 12, 20, 17, tzinfo=timezone.utc)
        def fetch(path, params):
            if path == "shows/":
                return {"results": [
                    {"program":24, "program_name":"Pacific Notions", "id":101,
                     "start_time":"2026-12-20T14:00:00Z"},
                    {"program":99, "program_name":"Pacific Notions", "id":999,
                     "start_time":"2026-12-20T14:05:00Z"}]}
            return {"results": [
                {"show":101,"play_type":"trackplay","artist":"Synthetic A","song":"Track A",
                 "airdate":"2026-12-20T14:10:00Z"},
                {"show":999,"play_type":"trackplay","artist":"Wrong Show","song":"Track",
                 "airdate":"2026-12-20T14:15:00Z"},
                {"show":101,"play_type":"airbreak","artist":"Announcement","song":"Talk",
                 "airdate":"2026-12-20T14:20:00Z"}]}
        tracks = kexp.Plays(kexp.read_pacific(now, fetch))
        self.assertEqual(list(tracks), [("Synthetic A", "Track A")])
        state = {}
        self.assertEqual(kexp.pacific_arrivals(tracks, current(tracks), state), [])
        new = kexp.Plays([(tracks.rows[0][0]+1, "Synthetic B", "Track B")] + tracks.rows)
        self.assertEqual(kexp.pacific_arrivals(new, current(new), state), current(new)[:1])
        self.assertEqual(kexp.pacific_arrivals(new, current(new), state), [])
        self.assertNotIn(kexp.STATE, state)

    def test_electronic_source_wiring_and_metadata(self):
        import os
        os.environ.setdefault('SPOTIFY_CLIENT_ID', 'offline-test-no-spotify')
        import vuurland_sync as live
        from bronrapport_v138 import ACTIVE_SOURCES
        from live_music_stream import BRONNEN
        from maak_muziekoverzicht import SOURCE_NAMES
        from unittest.mock import patch, Mock
        import datetime
        names = {"flux_elektro":"FluxFM ElektroFlux","flux_finest":"FluxFM Finest","onefm_underground":"1.FM Underground","laut_fm_royalfm":"laut.fm Royal FM","laut_fm_1000_e":"laut.fm 1000 E","laut_fm_zoo":"laut.fm Zoo","laut_fm_alternative_radio":"laut.fm Alternative Radio","laut_fm_boombarradio":"laut.fm Boombar Radio","fip_electro":"FIP Electro","dirty_radio":"Dirty Radio"}
        self.assertEqual(tuple(k for k in live.RADIO_SOURCE_ORDER if k in names), tuple(names))
        for sid, name in names.items():
            self.assertEqual(ACTIVE_SOURCES[sid], name)
            self.assertEqual(BRONNEN[sid], name)
            self.assertEqual(SOURCE_NAMES[sid], name)
        with patch.object(live, "get_radiobox_tracks", return_value=[
            ("Synthetic Artist", "Track A"), ("1FM30", "1FM30"), ("FluxFM - ElektroFlux", "Station ID")]):
            self.assertEqual(live.get_electronic_radiobox_tracks("onefm_underground", "1.FM Underground", "https://example.invalid"), [("Synthetic Artist", "Track A")])
        r = Mock()
        now = 1798223000
        stamp = datetime.datetime.fromtimestamp(now-20, datetime.timezone.utc).isoformat()
        r.text = ('<section aria-labelledby="h-history"><li class="lr" data-at="1"><time datetime="'+stamp+'"></time>'
                  '<span class="la">Synthetic Artist</span><span class="lt">Track A</span></li>'
                  '<li class="lr" data-at="2"><time datetime="'+stamp+'"></time>'
                  '<span class="la">Station</span><span class="lt">Le direct</span></li></section>')
        with patch.object(live.requests, "get", return_value=r), patch.object(live.time, "time", return_value=now):
            self.assertEqual(live.get_fip_electro_tracks(), [("Synthetic Artist", "Track A")])
        with patch.object(live.requests, "get", return_value=r), patch.object(live.time, "time", return_value=now+8000):
            self.assertEqual(live.get_fip_electro_tracks(), [])
        r.text = ('<section id="playlistSection"><div id="playlistTracks">'
                  '<button class="ef-item"><span class="ef-time" data-ts="'+str(now-20)+'"></span>'
                  '<span class="ef-artist">Synthetic Artist</span><span class="ef-song">Track B</span></button>'
                  '<button class="ef-item"><span class="ef-time" data-ts="'+str(now-30)+'"></span>'
                  '<span class="ef-artist">Synthetic Artist</span><span class="ef-song">Track (feat. X</span></button></div></section>')
        with patch.object(live.requests, "get", return_value=r), patch.object(live.time, "time", return_value=now):
            self.assertEqual(live.get_dirty_radio_tracks(), [("Synthetic Artist", "Track B")])
        with patch.object(live.requests, "get", return_value=r), patch.object(live.time, "time", return_value=now+8000):
            self.assertEqual(live.get_dirty_radio_tracks(), [])

    def test_curated_music_sources(self):
        import os
        os.environ.setdefault("SPOTIFY_CLIENT_ID", "offline-test-no-spotify")
        import vuurland_sync as live
        from bronrapport_v138 import ACTIVE_SOURCES
        from live_music_stream import BRONNEN
        from maak_muziekoverzicht import SOURCE_NAMES
        from unittest.mock import patch
        names = {"soma_beatblender": "SomaFM Beat Blender", "george_chillsville": "George FM Chillsville"}
        self.assertEqual(tuple(k for k in live.RADIO_SOURCE_ORDER if k in names), tuple(names))
        self.assertEqual(live.FIFO_SOURCE_ORDER, live.RADIO_SOURCE_ORDER + ("duyster",))
        for sid, name in names.items():
            self.assertEqual(ACTIVE_SOURCES[sid], name)
            self.assertEqual(BRONNEN[sid], name)
            self.assertEqual(SOURCE_NAMES[sid], name)
        with patch.object(live, "get_somafm_tracks", return_value=[("Synthetic Artist", "Track A")]) as getter:
            self.assertEqual(live.get_soma_beatblender_tracks(), [("Synthetic Artist", "Track A")])
            getter.assert_called_once_with("beatblender", "SomaFM Beat Blender")
        with patch.object(live, "get_radiobox_tracks", return_value=[("Synthetic Artist", "Track A"), ("GFM SWP: Chillsville Music Plus", "Station ID")]):
            self.assertEqual(live.get_george_chillsville_tracks(), [("Synthetic Artist", "Track A")])
        with patch.object(live, "get_radiobox_tracks", return_value=[("Synthetic Artist", "Track B"), ("Facebook: radionovaporto", "Promo")]):
            self.assertEqual(live.get_radio_nova_porto_tracks(), [("Synthetic Artist", "Track B")])

    def test_new_indie_rnb_and_classic_rock_sources(self):
        import os
        os.environ.setdefault("SPOTIFY_CLIENT_ID","offline-test-no-spotify")
        import vuurland_sync as live
        from bronrapport_v138 import ACTIVE_SOURCES
        from live_music_stream import BRONNEN
        from maak_muziekoverzicht import SOURCE_NAMES
        from v227_strict_source_turns import next_source_turn
        from unittest.mock import patch
        names = {
          "loudrift": "Loudrift",
          "rb_modern": "R&B Modern",
          "laut_fm_sza_radio": "laut.fm SZA Radio",
          "laut_fm_mac_miller_radio": "laut.fm Mac Miller Radio",
          "laut_fm_daniel_caesar_radio": "laut.fm Daniel Caesar Radio",
          "laut_fm_pink_floyd_radio": "laut.fm Pink Floyd Radio",
          "laut_fm_led_zeppelin_radio": "laut.fm Led Zeppelin Radio"
        }
        start=live.RADIO_SOURCE_ORDER.index("george_chillsville")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+7],tuple(names))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),129)
        self.assertEqual(len(set(live.RADIO_SOURCE_ORDER)),len(live.RADIO_SOURCE_ORDER))
        new={"urban_hit_love":"Urban Hit Love (selectie)","laut_fm_don_toliver_radio":"laut.fm Don Toliver Radio"}
        tail=live.RADIO_SOURCE_ORDER.index("laut_fm_led_zeppelin_radio")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[tail:tail+2],tuple(new))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),131)
        for sid,name in new.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
        with patch.object(live,"get_radiobox_tracks",return_value=[("Don Toliver","Euphoria"),("Travis Scott","MELTDOWN"),("Unknown Artist","Other")]):
            self.assertEqual(live.get_v326_radiobox_tracks("urban_hit_love","Urban Hit Love","https://example.test"),[("Don Toliver","Euphoria")])
        dream={"laut_fm_phantogram_radio":"laut.fm Phantogram Radio","laut_fm_trentemoller_radio":"laut.fm Trentemøller Radio","soma_groove_salad":"SomaFM Groove Salad"}
        next_position=live.RADIO_SOURCE_ORDER.index("laut_fm_don_toliver_radio")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[next_position:next_position+3],tuple(dream))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),134)
        for sid,name in dream.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
        with patch.object(live,"get_laut_fm_station_tracks",return_value=[("New Dream Pop Artist","Synthetic Song"),("laut.fm","News")]) as getter:
            self.assertEqual(live.get_v326_laut_tracks("laut_fm_phantogram_radio","laut.fm Phantogram Radio","phantogram-radio"),[("New Dream Pop Artist","Synthetic Song")])
            getter.assert_called_once_with("phantogram-radio","laut.fm Phantogram Radio")
        self.assertEqual(live.v326_source_hygiene("soma_groove_salad","SomaFM Groove Salad",[("New Ambient Artist","Synthetic Track"),("Break / Station ID","Promotion")]),[("New Ambient Artist","Synthetic Track")])
        discovery={"dreamscape_radio":"Dreamscape Radio","soma_cliqhop":"SomaFM cliqhop idm","soma_poptron":"SomaFM PopTron","laut_fm_planet80s":"laut.fm Planet 80s","laut_fm_077radio":"laut.fm 077 Radio"}
        start=live.RADIO_SOURCE_ORDER.index("soma_groove_salad")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+5],tuple(discovery))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),139)
        for sid,name in discovery.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            self.assertEqual(live.v326_source_hygiene(sid,name,[("New Discovery Artist","Synthetic Song"),(name,"Station ID"),("Break / Station ID","Promotion")]),[("New Discovery Artist","Synthetic Song")])
        with patch.object(live,"get_radiobox_tracks",return_value=[("New Modern Classical Artist","Synthetic Song"),("Dreamscape Radio","Station ID")]) as getter:
            self.assertEqual(live.get_v326_radiobox_tracks("dreamscape_radio","Dreamscape Radio","https://example.test"),[("New Modern Classical Artist","Synthetic Song")])
        with patch.object(live,"get_laut_fm_station_tracks",return_value=[("New Wave Artist","Synthetic Song"),("laut.fm","News")]) as getter:
            self.assertEqual(live.get_v326_laut_tracks("laut_fm_planet80s","laut.fm Planet 80s","planet80s"),[("New Wave Artist","Synthetic Song")])
            getter.assert_called_once_with("planet80s","laut.fm Planet 80s")
        self.assertEqual(live.v326_source_hygiene("laut_fm_077radio","laut.fm 077 Radio",[("077Radio","Your Alternative"),("New Indie Artist","Synthetic Song")]),[("New Indie Artist","Synthetic Song")])
        extra_genres={"soma_underground80s":"SomaFM Underground 80s","soma_groove_salad_classic":"SomaFM Groove Salad Classic","soma_space_station":"SomaFM Space Station Soma","soma_deep_space_one":"SomaFM Deep Space One","caprice_britpop":"Radio Caprice - Britpop","caprice_new_wave":"Radio Caprice - New Wave / Cold Wave","caprice_chamber_pop":"Radio Caprice - Chamber Pop","caprice_idm_ambient":"Radio Caprice - IDM Ambient","caprice_downtempo":"Radio Caprice - Downtempo","caprice_art_rock":"Radio Caprice - Art Rock","caprice_gothic_rock":"Radio Caprice - Gothic Rock","caprice_synthpop":"Radio Caprice - Synthpop"}
        start=live.RADIO_SOURCE_ORDER.index("laut_fm_077radio")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+12],tuple(extra_genres))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),151)
        for sid,name in extra_genres.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            if sid in cap.STATIONS:
                self.assertEqual(cap.STATIONS[sid][0],name)
                self.assertTrue(live.v276_non_music(sid,"Radio Caprice","Station ID"))
                self.assertFalse(live.v276_non_music(sid,"New Discovery Artist","Synthetic Song"))
            else:
                self.assertEqual(live.v326_source_hygiene(sid,name,[("Break / Station ID","Promotion"),("New Discovery Artist","Synthetic Song")]),[("New Discovery Artist","Synthetic Song")])
        specialists={"egofm_flash":"egoFM FLASH","sunshine_peaceful_beats":"Sunshine Live - Peaceful Beats","neo_soul_cafe":"Neo Soul Cafe","ella_jazz_hop":"Ella Radio - Jazz Hop"}
        start=live.RADIO_SOURCE_ORDER.index("caprice_synthpop")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+4],tuple(specialists))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),155)
        for sid,name in specialists.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            self.assertEqual(live.v326_source_hygiene(sid,name,[("New Discovery Artist","Synthetic Song"),(name,"Station ID")]),[("New Discovery Artist","Synthetic Song")])
        with patch.object(live,"get_radiobox_tracks",return_value=[("RÜFÜS DU SOL","Synthetic Song"),("Unknown Melodic Artist","Synthetic Song"),("Ed Sheeran","Synthetic Pop Remix"),("Kygo, Conrad Sewell","Synthetic Pop"),("sunshine live","Peaceful Beats")]):
            self.assertEqual(live.get_v326_radiobox_tracks("sunshine_peaceful_beats","Sunshine Live - Peaceful Beats","https://example.test"),[("RÜFÜS DU SOL","Synthetic Song"),("Unknown Melodic Artist","Synthetic Song")])
        self.assertEqual(live.v326_source_hygiene("egofm_flash","egoFM FLASH",[("Overmono","Synthetic Song"),("New Electronic Artist","Synthetic Song")]),[("Overmono","Synthetic Song"),("New Electronic Artist","Synthetic Song")])
        self.assertEqual(live.v326_source_hygiene("neo_soul_cafe","Neo Soul Cafe",[("Loyle Carner","Synthetic Song"),("New Soul Artist","Synthetic Song")]),[("Loyle Carner","Synthetic Song"),("New Soul Artist","Synthetic Song")])
        festival={"laut_fm_bristol_sound":"laut.fm The Bristol Sound Webradio","laut_fm_trip_hop":"laut.fm Trip Hop","laut_fm_downtempo":"laut.fm Downtempo","laut_fm_tallest_man_on_earth":"laut.fm Tallest Man On Earth Radio"}
        start=live.RADIO_SOURCE_ORDER.index("ella_jazz_hop")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+4],tuple(festival))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),159)
        for sid,name in festival.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            self.assertEqual(live.v326_source_hygiene(sid,name,[("New Discovery Artist","Synthetic Song"),(name,"Station ID")]),[("New Discovery Artist","Synthetic Song")])
        with patch.object(live,"get_radiobox_tracks",return_value=[("Keo","Synthetic Track (2026)"),("Gurriers","Synthetic Track (Live) (2026)"),("Within Temptation","Synthetic Track (2026)"),("Het Radionieuws","Nieuws"),("IndieXL","Station ID")]):
            self.assertEqual(live.get_v326_radiobox_tracks("radio_indiexl","IndieXL","https://example.test"),[("Keo","Synthetic Track"),("Gurriers","Synthetic Track (Live)")])
        # Reproduce the normal RadioBox artist - title (year) rows using
        # synthetic song metadata and observed broadcast labels only.
        from types import SimpleNamespace
        indiexl_html = "<table>" + "".join(
            f"<tr><td>12:{i:02d}</td><td>{entry}</td></tr>"
            for i, entry in enumerate((
                "Synthetic Artist - Example Song (1991)",
                "Synthetic Artist - Example Song (12 inch Extended Mix) (1981)",
                "Synthetic Artist - Example Song (2011 Remaster)",
                "IndieXL - Station ID", "Het Radionieuws - Nieuws",
                "Durf te ontdekken, luister IndieXL",
                "Peter Dekkers - Indee2000A", "Peter Dekkers - Indee2000B",
                "Rene Paymans - De Platenkast Live", "rec 20260615-162123",
                "Synthetic Artist - Radio Song (2026)",
            ))) + "</table>"
        with patch.object(live,"v145_fetch_radiobox_response",return_value=SimpleNamespace(text=indiexl_html)):
            self.assertEqual(live.get_v326_radiobox_tracks("radio_indiexl","IndieXL","https://example.test"),[
                ("Synthetic Artist","Example Song"),("Synthetic Artist","Example Song (12 inch Extended Mix)"),
                ("Synthetic Artist","Example Song (2011 Remaster)"),("Synthetic Artist","Radio Song"),
            ])
        for a,t in (("Peter Dekkers","Indee2000A"),("René Paymans","De Platenkast Live"),("Het Radionieuws","Nieuws")):
            self.assertTrue(live.v276_non_music("radio_indiexl",a,t))
        self.assertFalse(live.v256_non_music_fragment("other_station","Peter Dekkers","Indee2000A"))
        self.assertFalse(live.v276_non_music("radio_indiexl","Synthetic Artist","Indee2000B"))
        with patch.object(live,"get_laut_fm_station_tracks",return_value=[("Iron & Wine","Synthetic Song"),("Unknown Folk Artist","Synthetic Song"),("laut.fm","News")]) as getter:
            self.assertEqual(live.get_v326_laut_tracks("laut_fm_tallest_man_on_earth","laut.fm Tallest Man On Earth Radio","tallest-man-on-earth-radio"),[("Iron & Wine","Synthetic Song"),("Unknown Folk Artist","Synthetic Song")])
            getter.assert_called_once_with("tallest-man-on-earth-radio","laut.fm Tallest Man On Earth Radio")
        heavy_sources={"laut_fm_tool_radio":"laut.fm Tool Radio","laut_fm_a_perfect_circle_radio":"laut.fm A Perfect Circle Radio","laut_fm_puscifer_radio":"laut.fm Puscifer Radio","laut_fm_stone_prog":"laut.fm Stone Prog"}
        start=live.RADIO_SOURCE_ORDER.index("laut_fm_tallest_man_on_earth")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+4],tuple(heavy_sources))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),163)
        for sid,name in heavy_sources.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            self.assertEqual(live.v326_source_hygiene(sid,name,[("Tool","Synthetic Song"),("Unknown Prog Artist","Synthetic Song"),(name,"Station ID")]),[("Tool","Synthetic Song"),("Unknown Prog Artist","Synthetic Song")])
        ambient_sources={"soma_dronezone":"SomaFM Drone Zone","soma_synphaera":"SomaFM Synphaera Radio","soma_groove_salad_2":"SomaFM Groove Salad 2","radio_art_ambient":"Radio Art - Ambient","radio_art_ambient_piano":"Radio Art - Ambient Piano","nicecream_green":"Nicecream.fm Green"}
        start=live.RADIO_SOURCE_ORDER.index("laut_fm_stone_prog")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+6],tuple(ambient_sources))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),169)
        for sid,name in ambient_sources.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            self.assertNotIn(sid,live._V326_SCOPE)
            self.assertEqual(live.v326_source_hygiene(sid,name,[("Unknown Ambient Artist","Synthetic Song"),(name,"Station ID")]),[("Unknown Ambient Artist","Synthetic Song")])
        for sid in ("radio_art_ambient","radio_art_ambient_piano"):
            self.assertTrue(live.v276_non_music(sid,"Radio Art","Upgrade to Premium"))
            self.assertTrue(live.v276_non_music(sid,"Download our free","mobile application"))
            self.assertFalse(live.v276_non_music(sid,"Unknown Artist","Synthetic Song"))
        self.assertTrue(live.v276_non_music("nicecream_green","nicecream.fm","mellowdrop"))
        with patch.object(live,"get_radiobox_tracks",return_value=[("Overmono","Synthetic Song"),("Nicecream.fm","This is nicecream fm"),("New Electronic Artist","Synthetic Track")]) as getter:
            self.assertEqual(live.get_v326_radiobox_tracks("nicecream_green","Nicecream.fm Green","https://example.test"),[("Overmono","Synthetic Song"),("New Electronic Artist","Synthetic Track")])
        html="<table><tr><td>12:01</td><td>New Ambient Artist</td><td>New Track</td><td>Album</td></tr><tr><td>12:00</td><td>Break / Station ID</td><td></td><td></td></tr></table>"
        for channel in ("synphaera","groovesalad2"):
            empty=SimpleNamespace(raise_for_status=lambda:None,json=lambda:{"songs":[]})
            fallback=SimpleNamespace(raise_for_status=lambda:None,text=html)
            with patch("requests.get",side_effect=[empty,fallback]) as getter:
                self.assertEqual(live.get_somafm_tracks(channel,"Synthetic Station"),[("New Ambient Artist","New Track")])
                self.assertEqual(getter.call_args_list[1].args[0],f"https://somafm.com/{channel}/songhistory.html")
        specialized = {"caprice_slowcore":"Radio Caprice - Slowcore / Sadcore", "caprice_indie_twee":"Radio Caprice - Indie / Twee Pop", "caprice_abstract_hiphop":"Radio Caprice - Abstract Hip-Hop", "radio_80s80s_darkwave":"80s80s Dark Wave"}
        start=live.RADIO_SOURCE_ORDER.index("nicecream_green")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+4],tuple(specialized))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),173)
        for sid,name in specialized.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            self.assertNotIn(sid,live._V326_SCOPE)
            self.assertFalse(live.v276_non_music(sid,"Unfamiliar Artist","Synthetic Song"))
            if sid in cap.STATIONS:
                self.assertTrue(live.v276_non_music(sid,"Radio Caprice","Station ID"))
        self.assertTrue(live.v276_non_music("radio_80s80s_darkwave","80s80s DARK WAVE","Station ID"))
        with patch.object(live,"get_radiobox_tracks",return_value=[("Unfamiliar Darkwave Artist","Synthetic Song"),("80s80s DARK WAVE","Station ID")]):
            self.assertEqual(live.get_v326_radiobox_tracks("radio_80s80s_darkwave","80s80s Dark Wave","https://example.test"),[("Unfamiliar Darkwave Artist","Synthetic Song")])
        artist_radios = {"laut_fm_feist_radio":("laut.fm Feist Radio","feist-radio"), "laut_fm_faye_webster_radio":("laut.fm Faye Webster Radio","faye-webster-radio"), "laut_fm_neutral_milk_hotel_radio":("laut.fm Neutral Milk Hotel Radio","neutral-milk-hotel-radio"), "laut_fm_moby_radio":("laut.fm Moby Radio","moby-radio"), "laut_fm_brent_faiyaz_radio":("laut.fm Brent Faiyaz Radio","brent-faiyaz-radio"), "laut_fm_partynextdoor_radio":("laut.fm PARTYNEXTDOOR Radio","partynextdoor-radio")}
        start=live.RADIO_SOURCE_ORDER.index("radio_80s80s_darkwave")+1
        self.assertEqual(live.RADIO_SOURCE_ORDER[start:start+6],tuple(artist_radios))
        self.assertGreaterEqual(len(live.RADIO_SOURCE_ORDER),177)
        for sid,(name,slug) in artist_radios.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
            self.assertNotIn(sid,live._V326_SCOPE)
            with patch.object(live,"get_laut_fm_station_tracks",return_value=[("Unfamiliar Artist","Synthetic Song"),(name,"Station ID"),("laut.fm","Nachrichten & Wetter")]) as getter:
                self.assertEqual(live.get_v326_laut_tracks(sid,name,slug),[("Unfamiliar Artist","Synthetic Song")])
                getter.assert_called_once_with(slug,name)
        disabled_sources=("radio_iro_dance","bbc_radio1_dance","dance_department_538","radio_indiexl","laut_fm_sludge_427","radio_nova_porto","laut_fm_indie_experience")
        for sid in disabled_sources:
            self.assertNotIn(sid,live.RADIO_SOURCE_ORDER)
            self.assertNotIn(sid,ACTIVE_SOURCES)
            self.assertNotIn(sid,BRONNEN)
            self.assertNotIn(sid,SOURCE_NAMES)
        self.assertEqual(next_source_turn([{"source": sid, "ready": True} for sid in disabled_sources], live.FIFO_SOURCE_ORDER, None, lambda item: item["ready"]), (None, 0))
        self.assertNotIn("radio_paradise_rock",live.RADIO_SOURCE_ORDER)
        self.assertNotIn("radio_paradise_main",live.RADIO_SOURCE_ORDER)
        self.assertEqual(live.FIFO_SOURCE_ORDER,live.RADIO_SOURCE_ORDER+("duyster",))
        for sid,name in names.items():
            self.assertEqual(ACTIVE_SOURCES[sid],name)
            self.assertEqual(BRONNEN[sid],name)
            self.assertEqual(SOURCE_NAMES[sid],name)
        with patch.object(live,"get_radiobox_tracks",return_value=[("SZA","Synthetic Title"),("Generic Pop Artist","Other"),("R&B Modern","Station ID")]) as getter:
            self.assertEqual(live.get_v326_radiobox_tracks("rb_modern","R&B Modern","https://example.test",title_first=True),[("SZA","Synthetic Title")])
            getter.assert_called_once_with("https://example.test","R&B Modern",{"r&b modern"},title_first=True)
        with patch.object(live,"get_radiobox_tracks",return_value=[("Sam Fender","Synthetic Song"),("Unknown Artist","Other"),("News Loudrift Radio","We don't do background music")]):
            self.assertEqual(live.get_v326_radiobox_tracks("loudrift","Loudrift","https://example.test"),[("Sam Fender","Synthetic Song")])
        with patch.object(live,"get_laut_fm_station_tracks",return_value=[("Pink Floyd","Synthetic Title"),("Black Sabbath","Other"),("laut.fm","Nachrichten & Wetter"),("Pink Floyd Radio","Station ID")]) as getter:
            self.assertEqual(live.get_v326_laut_tracks("laut_fm_pink_floyd_radio","laut.fm Pink Floyd Radio","pink-floyd-radio"),[("Pink Floyd","Synthetic Title")])
            getter.assert_called_once_with("pink-floyd-radio","laut.fm Pink Floyd Radio")
        self.assertTrue(live.v326_music_scope("loudrift","Placebo"))
        self.assertFalse(live.v326_music_scope("loudrift","Random Artist"))
        self.assertTrue(live.v326_music_scope("laut_fm_mac_miller_radio","Mac Miller feat. Example Guest"))
        self.assertTrue(live.v326_music_scope("rb_modern","Frank Ocean"))
        self.assertTrue(live.v326_music_scope("rb_modern","Tyler The Creator"))
        self.assertTrue(live.v326_music_scope("rb_modern","Loyle Carner"))
        self.assertTrue(live.v326_music_scope("loudrift","NewDad"))
        self.assertTrue(live.v326_music_scope("loudrift","Bleech 9:3"))
        self.assertTrue(live.v326_music_scope("rb_modern","Drake","Marvins Room"))
        self.assertTrue(live.v326_music_scope("urban_hit_love","Don Toliver","Euphoria"))
        self.assertTrue(live.v326_music_scope("laut_fm_don_toliver_radio","Travis Scott","SKELETONS"))
        self.assertFalse(live.v326_music_scope("urban_hit_love","Travis Scott","MELTDOWN"))
        self.assertFalse(live.v326_music_scope("laut_fm_don_toliver_radio","Generic Trap Artist","Synthetic Song"))
        self.assertTrue(live.v326_music_scope("urban_hit_love","6LACK","Synthetic Song"))
        self.assertTrue(live.v326_music_scope("rb_modern","Drake feat. SZA","Slime You Out"))
        self.assertFalse(live.v326_music_scope("rb_modern","Drake","God's Plan"))
        self.assertFalse(live.v326_music_scope("rb_modern","Frank Ocean Tribute"))
        self.assertFalse(live.v326_music_scope("laut_fm_led_zeppelin_radio","Black Sabbath"))
        self.assertTrue(live.v326_music_scope("laut_fm_led_zeppelin_radio","Led Zeppelin"))
        self.assertTrue(live.v326_music_scope("existing_other_station","Unknown Artist"))
        order=live.FIFO_SOURCE_ORDER
        queue=[{"source":source,"ready":i%3!=0} for i,source in enumerate(order) if i%5!=0]
        expected=[row["source"] for row in queue if row["ready"]]
        last=None
        actual=[]
        for _ in expected:
            last,count=next_source_turn(queue,order,last,lambda row:row["ready"])
            self.assertEqual(count,1)
            actual.append(last)
        self.assertEqual(actual,expected)

if __name__ == "__main__":
    unittest.main()
