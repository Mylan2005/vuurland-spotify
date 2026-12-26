"""DKFM Shoegaze + Classic: source activation without backfill or Spotify changes."""
import ast
from pathlib import Path

src = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
tree = ast.parse(src)
assignment = next(node for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "RADIO_SOURCE_ORDER"
                          for t in node.targets))
sources = ast.literal_eval(assignment.value)
assert len(sources) >= 109
assert sources[8:10] == ("dkfm_shoegaze", "dkfm_classic")
assert sources[10:36] == ("egofm_rnb", "egofm_chillout", "dj_neihtul", "gri_balkon", "ignoreradio_shoegaze", "radio_britannia", "wbru", "indie_x_fm", "post_rock_nation", "laut_fm_post_rock", "caprice_post_metal", "pinguin_indie", "radio_phenix", "flux_lounge", "soma_folkfwd", "caprice_indie_folk", "soma_n5md", "rtbf_jam", "radio_robotic", "eight_radio", "wa3_psyrock", "kexp_astral_plane", "morow_fm", "laut_fm_prog_fm", "soma_fluid", "kexp_mechanical_breakdown")
assert sources[36:48] == ("caprice_dream_pop", "caprice_shoegaze", "caprice_post_rock", "caprice_post_punk", "caprice_trip_hop", "caprice_chillwave", "caprice_indie_rock", "caprice_indie_electronic", "caprice_darkwave", "caprice_math_rock", "caprice_psychedelic_rock", "caprice_space_rock")
assert sources[48:53] == ("black_corvette", "soma_digitalis", "kexp_pacific_notions", "soma_lush", "soma_indiepop")
assert "duyster" not in sources
assert "radio_x_main" not in sources

funcs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
sync = ast.get_source_segment(src, funcs["sync"])
collect = ast.get_source_segment(src, funcs["v96_collect_live_plays"])
assert '"dkfm_shoegaze": ("DKFM Shoegaze Radio", get_dkfm_shoegaze_tracks,' in sync
assert '"dkfm_classic": ("DKFM Classic", get_dkfm_classic_tracks,' in sync
assert 'for sid in RADIO_SOURCE_ORDER' in sync
assert '__v213_dkfm_shoegaze_classic_baseline_20261109' in sync
assert 'for dkfm_sid in ("dkfm_shoegaze", "dkfm_classic"):' in sync
assert 'cache.setdefault("__v96_radio_snapshots", {}).pop(dkfm_sid, None)' in sync
assert 'cache.setdefault("__v174_radio_snapshot_times", {}).pop(dkfm_sid, None)' in sync
assert 'if sid in RADIO_SOURCE_ORDER:' in collect
assert 'arrivals = []' in collect
assert 'if sid != "dark_edge" and global_music_reject_reason(artist, title):' in collect
assert 'elif sid != "dark_edge" and is_confirmed_german_vocal(artist, title):' in collect
assert 'FIFO_SOURCE_ORDER = RADIO_SOURCE_ORDER + ("duyster",)' in src
assert "SPOTIFY_SEARCH_HTTP_LIMIT = 1" in src
assert "max_additions_per_round = 1" in sync
assert 'if item.get("source") == "dark_edge" and not dark_edge_track_allowed(artist, title):' in sync
print("✅ 109 bronnen, DKFM-feeds en egoFM actief; veilige nulmeting, Duyster en Spotify-limieten behouden.")

# DIIV Radio: official last_songs API, safe parsing and failure isolation.
import requests
from unittest.mock import Mock, patch
import os
os.environ.setdefault('SPOTIFY_CLIENT_ID', 'offline-test-no-spotify')
import vuurland_sync as sync
response = Mock()
response.json.return_value = [
    {"artist": {"name": "DIIV"}, "title": "Doused", "started_at": "2026-12-07T12:24:00Z"},
    {"artist": {"name": "Wild Nothing"}, "title": "Paradise", "started_at": "2026-12-07T12:20:00Z"},
    {"artist": None, "title": "Invalid"},
]
with patch.object(sync.requests, "get", return_value=response) as get:
    assert sync.get_laut_fm_diiv_tracks() == [("DIIV", "Doused"), ("Wild Nothing", "Paradise")]
    assert get.call_args.args[0] == "https://api.laut.fm/station/diiv-radio/last_songs"
with patch.object(sync.requests, "get", side_effect=requests.Timeout):
    assert sync.get_laut_fm_diiv_tracks() == []
assert "laut_fm_diiv" in sync.RADIO_SOURCE_ORDER
print("DIIV Radio: official history and safe polling OK")

# v285: shared fetcher, source segregation, and preserved existing source order.
assert len(set(sources)) == len(sources)
from v285_lautfm_audit import ACTIVE, TRIAL, OWNER_DISABLED
restored = ("laut_fm_diiv",) + tuple("laut_fm_" + slug.replace("-", "_") for slug in ACTIVE)
assert sources[53:53+len(restored)] == restored
extras = (("laut_fm_a_motionradio","a-motionradio","laut.fm A Motion Radio"),("laut_fm_the_clash_of_music","the_clash_of_music","laut.fm The Clash of Music"),("laut_fm_schneeweissfm","schneeweissfm","laut.fm Schneeweiss FM"))
extra_ids = tuple(row[0] for row in extras)
extra_start = 53 + len(restored)
assert sources[extra_start:extra_start+len(extra_ids)] == extra_ids
ben_sources = ("rosa_scotia_radio", "laut_fm_rockthefolk", "oui_fm_acoustic")
ben_start = extra_start + len(extra_ids)
assert sources[ben_start:ben_start+len(ben_sources)] == ben_sources
assert len(restored) == 49
assert [sid for sid in sources[:ben_start+len(ben_sources)] if sid.startswith("laut_fm_")] == ["laut_fm_post_rock", "laut_fm_prog_fm", *restored, *extra_ids, "laut_fm_rockthefolk"]
assert sync.FIFO_SOURCE_ORDER == sources + ("duyster",)
# Owner restored 50 former feeds on 25 Dec, then disabled Indie Experience on 26 Dec.
assert all(sid in sync.FIFO_SOURCE_ORDER for sid in restored)
# Restored source mappings are present; historical trial stations stay disabled.
sync_body = ast.get_source_segment(src, funcs["sync"])
assert '"laut_fm_post_rock": (' in sync_body
assert all('"' + sid + '": (' in sync_body for sid in restored)
assert all('"laut_fm_' + slug.replace("-", "_") + '": (' not in sync_body for slug in TRIAL)
assert not (set(sources) & {"laut_fm_" + slug.replace("-", "_") for slug in TRIAL + OWNER_DISABLED})
assert all('"laut_fm_' + slug.replace("-", "_") + '": (' not in sync_body for slug in OWNER_DISABLED)
with patch.object(sync.requests, "get", return_value=response) as get:
    assert sync.get_laut_fm_station_tracks("beach-house-radio", "Beach House") == [("DIIV", "Doused"), ("Wild Nothing", "Paradise")]
    assert get.call_args.args[0] == "https://api.laut.fm/station/beach-house-radio/last_songs"
with patch.object(sync.requests, "get", side_effect=requests.Timeout):
    assert sync.get_laut_fm_station_tracks("beach-house-radio", "Beach House") == []
# Full real source order, synthetic data only: each ready station gets a turn.
from v227_strict_source_turns import next_source_turn
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
from maak_muziekoverzicht import SOURCE_NAMES
assert all(ACTIVE_SOURCES[sid] == BRONNEN[sid] == SOURCE_NAMES[sid] for sid in restored + extra_ids + ben_sources)
for sid, slug, name in extras:
    assert f'"{sid}": ("{name}", lambda: get_laut_fm_station_tracks("{slug}", "{name}")' in sync_body
    with patch.object(sync.requests, 'get', return_value=response) as get:
        assert sync.get_laut_fm_station_tracks(slug, name) == [("DIIV", "Doused"), ("Wild Nothing", "Paradise")]
        assert get.call_args.args[0] == f"https://api.laut.fm/station/{slug}/last_songs"
from v256_station_hygiene import non_music_fragment
assert non_music_fragment('laut_fm_the_clash_of_music', 'Synthetic artist', 'Synthetic song (Radio Jingle)')
assert not non_music_fragment('laut_fm_the_clash_of_music', 'Synthetic artist', 'Synthetic song')
assert not non_music_fragment('morow_fm', 'Synthetic artist', 'Radio song (Studio Version)')
assert non_music_fragment('laut_fm_a_motionradio', 'laut.fm', 'Nachrichten & Wetter')
queue = [{"source": sid, "ready": True} for sid in sync.FIFO_SOURCE_ORDER]
queue.extend({"source": restored[0], "ready": True} for _ in range(50))
cursor = None
turns = []
for _ in range(len(sync.FIFO_SOURCE_ORDER)):
    cursor, _ = next_source_turn(queue, sync.FIFO_SOURCE_ORDER, cursor, lambda item: item["ready"])
    turns.append(cursor)
assert tuple(turns) == sync.FIFO_SOURCE_ORDER
queue = [item for item in queue if item["source"] != restored[0]]
for item in queue:
    if item["source"] == restored[1]:
        item["ready"] = False
assert next_source_turn(queue, sync.FIFO_SOURCE_ORDER, sources[52], lambda item: item["ready"])[0] == restored[2]
# RadioBox OUI FM Acoustic uses reversed metadata. Pure synthetic HTML.
synthetic_response = Mock()
synthetic_response.text = "<table><tr><td>12:00</td><td>Track (Acoustic - Session) - Synthetic Artist</td></tr><tr><td>11:57</td><td>OUI FM Acoustic</td></tr></table>"
with patch.object(sync, "v145_fetch_radiobox_response", return_value=synthetic_response):
    assert sync.get_radiobox_tracks("https://example.invalid", "OUI FM Acoustic", title_first=True) == [("Synthetic Artist", "Track (Acoustic - Session)")]
    assert sync.get_radiobox_tracks("https://example.invalid", "Ordinary Radio") == [("Track (Acoustic", "Session) - Synthetic Artist")]
assert non_music_fragment("rosa_scotia_radio", "Rosa Scotia Radio", "Station ID 6")
assert non_music_fragment("laut_fm_rockthefolk", "RTF", "Das Musikradio - Folk & Rock nonstop")
assert not non_music_fragment("laut_fm_rockthefolk", "Synthetic Artist", "Folk Song")
assert all('"' + sid + '": (' in sync_body for sid in ben_sources)
print(f"{len(sources)} live bronnen + Duyster; drie Ben Howard-bronnen, bronmetadata en eerlijke beurtrol getest.")

# v287: exact Indie mount, DST-safe Friday exclusion, no old metal replay.
from datetime import datetime
from zoneinfo import ZoneInfo
from io import BytesIO
import v287_pinguin_indie as pinguin
tz = ZoneInfo("Europe/Brussels")
def at(month,day,hour,minute=0):
    return datetime(2026,month,day,hour,minute,tzinfo=tz)
assert pinguin.blocked_slot(at(12,4,22))
assert pinguin.blocked_slot(at(12,4,21,55))
assert not pinguin.blocked_slot(at(12,4,21,54))
assert pinguin.blocked_slot(at(12,5,0))
assert pinguin.blocked_slot(at(12,5,2,14))
assert not pinguin.blocked_slot(at(12,5,2,15))
assert pinguin.blocked_slot(at(7,3,22))
assert not pinguin.blocked_slot(at(12,7,22))
assert pinguin.parse_metadata(b"StreamTitle='Fontaines D.C. - Tongue';") == [("Fontaines D.C.","Tongue")]
assert pinguin.parse_metadata(b"StreamTitle='PINGUINpromo - Aardschok Kort';") == []
assert pinguin.parse_metadata(b"StreamTitle='Insomnium - Test';") == []
assert pinguin.parse_metadata(b"invalid") == []
current=[("new","The Haunted Youth","Emo Song")]
stamp=at(12,7,19).timestamp()
assert pinguin.new_arrivals(current,None,None,stamp)==[]
assert pinguin.new_arrivals(current,["old"],stamp-60,stamp)==current
assert pinguin.new_arrivals(current,["new"],stamp-60,stamp)==[]
assert pinguin.new_arrivals(current,["old"],stamp-3600,stamp)==[]
assert pinguin.new_arrivals(current,["old"],at(12,4,21,59).timestamp(),at(12,4,22).timestamp())==[]
with patch.object(pinguin,"blocked_slot",return_value=True), patch.object(pinguin.requests,"get") as get:
    assert pinguin.fetch_tracks()==[]
    get.assert_not_called()
payload=b"StreamTitle='Fontaines D.C. - Tongue';"
payload=payload.ljust((len(payload)+15)//16*16,b"\x00")
with patch.object(pinguin,"blocked_slot",return_value=False), patch.object(pinguin.requests,"get") as get:
    resp=get.return_value.__enter__.return_value
    resp.status_code=200
    resp.headers={"icy-metaint":"4"}
    resp.raw=BytesIO(b"aaaa"+bytes([len(payload)//16])+payload)
    assert pinguin.fetch_tracks()==[("Fontaines D.C.","Tongue")]
    assert get.call_args.args[0]=="https://streams.pinguinradio.com/PinguinRadio192.mp3"
    assert get.call_args.kwargs["allow_redirects"] is False
    resp.raw=BytesIO(b"aaaa"+bytes([len(payload)//16])+payload)
    with patch.object(pinguin,"blocked_slot",side_effect=[False,True]):
        assert pinguin.fetch_tracks()==[]
assert "pinguin_indie" in sources and "pinguin_radio" not in sources
assert '"pinguin_indie": ("Pinguin Indie", v287.fetch_tracks,' in sync_body
print("✅ v287: Pinguin Indie isolated; Friday Aardschok and Saturday buffer blocked; no historical import.")
