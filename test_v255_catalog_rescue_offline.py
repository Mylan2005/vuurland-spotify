"""v255: confirmed studio catalog queries and Search 5xx without global pause."""
from pathlib import Path
from v255_catalog_rescue import (
    catalog_metadata as metadata,
    safe_catalog_album_query as query,
    catalog_verified_retry as retry,
)
assert metadata("Martin Kohlstedt", "ELL (Christian Löffler Rework)") == (
    "Martin Kohlstedt", "ELL - Christian Loeffler Rework")
assert metadata("Elbow", "On a Day Like This") == ("Elbow", "One Day Like This")
assert metadata("Chicane vs. Natasha Bedingfield", "Bruised Water (Michael Woods Edit)") == (
    "Chicane feat. Natasha Bedingfield", "Bruised Water - Michael Woods Edit")
for artist, title, album in (
    ("Curve", "Chinese Burn", "Come Clean"),
    ("Palace Brothers", "You Will Miss Me When I Burn", "Days in the Wake"),
    ("Beady Eye", "For Anyone", "Different Gear, Still Speeding"),
):
    assert query(artist, title, 0) is None
    assert query(artist, title, 1) == f'"{artist}" "{title}" "{album}"'
    assert retry(artist, title)
for artist, title in (
    ("Curve", "Chinese Burn - Lunatic Calm Mix"),
    ("Curve", "Chinese Burn (Live)"),
    ("Other Band", "Chinese Burn"),
    ("Beady Eye", "For Anyone (Remix)"),
    ("Palace Brothers", "You Will Miss Me When I Burn (Live)"),
    ("Martin Kohlstedt", "ELL (Other Rework)"),
    ("Elbow", "One Day Like This"),
    ("Other Band", "On a Day Like This"),
    ("Chicane vs. Natasha Bedingfield", "Bruised Water (Original Radio Edit)"),
    ("Chicane vs. Natasha Bedingfield", "Bruised Water (Michael Woods Remix Dub)"),
    ("Chicane", "Bruised Water (Michael Woods Edit)"),
):
    assert metadata(artist, title) == (artist, title)
    assert query(artist, title, 1) is None
    assert not retry(artist, title)

src = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
matching = src[src.index("def find_spotify_track("):src.index("def add_tracks(")]
assert matching.index("v101_original_key = v101_radio_key(artist, title)") < matching.index("v255_catalog_metadata(artist, title)")
assert "query = v255_catalog_album_query(*v101_original_key, search_variant) or query" in matching
assert "v211_version_guard(" in matching
assert "has_unrequested_performance_modifiers(" in matching
assert "safe_remix_original_fallback(" in matching
api = src[src.index("def spotify_request("):src.index("\ndef get_playlist(",src.index("def spotify_request("))]
assert 'cache["__spotify_server_error_until"] = max(' not in api[api.index("if is_search:",api.index("if response.status_code in (500, 502, 503, 504):")):api.index("server_errors += 1")]
assert "Spotify Search HTTP" in api
sync = src[src.index("def sync("):]
assert "if v255_search_server_failure(error):" in sync
assert 'live_queue.append(live_queue.pop(0))' in sync
assert 'item["_v34_retry_at"] = int(time.time()) + 3600' in sync
r = Path(__file__).with_name("v203_matcher_upgrade_requeue.py").read_text(encoding="utf-8")
assert "v255_catalog_verified_retry" in r
assert '"v255_catalog_verified_retry"' in r
assert "_MIN_GAP = 6 * 3600" in r
print("✅ v255: albumgerichte bestaande retry, veilige matcher, Spotify Search 5xx zonder globale pauze.")

# 2026-12-05 regression cases: complete source metadata, no dropped versions.
for raw_artist, raw_title, artist, title in (
    ("COCTEAU TWINS", "Glass Candle Grenads", "Cocteau Twins", "Glass Candle Grenades"),
    ("RHYE", "A White Shade Of Pale", "Rhye", "A Whiter Shade Of Pale - Recorded at Spotify Studios NYC"),
    ("Kenny Beats", "11 Kenny Beats Last Words", "Kenny Beats", "Last Words"),
    ("Chris Carter's Chemistry Lessons Volume One", "Blissters", "Chris Carter", "Blissters"),
    ("SOLAL FEAT. SAM BUSH & MELONIE CANNON", "Psycho Girls & Psycow Boys (Haaksman & Haaksman Remix)", "Philippe Cohen Solal feat. Melanie Cannon & Sam Bush", "Psycho Girls & Psycow Boys (Haaksman & Haaksman Remix)"),
    ("Secrets of the third planet/S3P", "Здесь", "Secrets of the third Planet", "Здесь"),
    ("Other Band", "03 Other Band Distinctive Song (Live)", "Other Band", "Distinctive Song (Live)"),
):
    assert metadata(raw_artist, raw_title) == (artist, title), (raw_artist, raw_title)
    assert retry(raw_artist, raw_title)
for artist, title in (
    ("Kenny Beats", "11 Last Words"),
    ("Kenny Beats", "11 Kenny Beatsmore Last Words"),
    ("Kenny Beats", "1989 Kenny Beats Last Words"),
    ("Cocteau Twins", "Glass Candle Grenads (Live)"),
    ("Rhye", "A White Shade Of Pale (Remix)"),
    ("Solal", "Psycho Girls & Psycow Boys (Haaksman & Haaksman Remix)"),
    ("Marteria x Lambert x Stefan Marx", "Niemand bringt Marten um (Lambert Rework)"),
    ("Sloen & Swan Porter", "If We Meet Again Somehow (Instrumental version)"),
):
    assert metadata(artist, title) == (artist, title)
assert query("Kenny Beats", "11 Kenny Beats Last Words", 1) == '"Kenny Beats" "Last Words" "LOUIE"'
assert query("Cocteau Twins", "Glass Candle Grenads", 1) == '"Cocteau Twins" "Glass Candle Grenades" "Head Over Heels"'
assert query("Chris Carter's Chemistry Lessons Volume One", "Blissters", 1) == '"Chris Carter" "Blissters" "Chemistry Lessons Volume 1"'
assert query("Kenny Beats", "11 Kenny Beats Last Words", 0) is None
print("Dec 5 metadata regressions passed.")

from v255_catalog_rescue import final_search_hint
assert final_search_hint("Stimming x Lambert", "Edelweiss", {}, 1) == 'artist:"Stimming x Lambert" track:"Edelweiss"'
assert final_search_hint("Stan Forebee, Josh Jacobson & The Field Tapes", "Snowland Sunset (feat. Kennebec)", {}, 1) == 'artist:"Stan Forebee" track:"Snowland Sunset"'
assert final_search_hint("Cocteau Twins", "Glass Candle Grenads", {}, 1) == '"Cocteau Twins" "Glass Candle Grenades" "Head Over Heels"'
assert final_search_hint("Other Artist", "Distinctive Candle Grenads", {}, 2) == 'artist:"Other Artist" "Distinctive Candle"'
assert final_search_hint("Other Artist", "Distinctive Candle Grenads", {}, 1) is None
assert final_search_hint("Other Artist", "Distinctive Candle Grenads (Live)", {}, 2, protected=True) is None
assert final_search_hint("Stimming x Lambert", "Edelweiss", {"v272_queries": ['artist:"Stimming x Lambert" track:"Edelweiss"']}, 1) is None
assert final_search_hint("Other Artist", "Distinctive Candle Grenads", {}, 0) is None
assert matching.index("_v278_hint = v278_final_search_hint(") < matching.index("v272.remember_query(matcher_state, query)")
print("Dec 5 bounded final query regressions passed.")
