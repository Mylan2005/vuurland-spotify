"""DKFM Shoegaze + Classic: source activation without backfill or Spotify changes."""
import ast
from pathlib import Path

src = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
tree = ast.parse(src)
assignment = next(node for node in tree.body if isinstance(node, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "RADIO_SOURCE_ORDER"
                          for t in node.targets))
sources = ast.literal_eval(assignment.value)
assert len(sources) == 22
assert sources[8:10] == ("dkfm_shoegaze", "dkfm_classic")
assert sources[10:] == ("egofm_rnb", "egofm_chillout", "dj_neihtul", "gri_balkon", "ignoreradio_shoegaze", "radio_britannia", "wbru", "indie_x_fm", "post_rock_nation", "laut_fm_post_rock", "caprice_post_metal", "laut_fm_diiv")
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
print("✅ 21 bronnen, DKFM-feeds en egoFM actief; veilige nulmeting, Duyster en Spotify-limieten behouden.")

# DIIV Radio: official last_songs API, safe parsing and failure isolation.
import requests
from unittest.mock import Mock, patch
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
assert sync.RADIO_SOURCE_ORDER[-1] == "laut_fm_diiv"
print("DIIV Radio: official history and safe polling OK")
