"""Offline regression: independently published titles, synthetic results only."""
from pathlib import Path
from v317_amenra_reverse_fallback import (
    REVERSE, NORMAL, relevant, exact_candidate, observe_primary, fallback_title,
)

def candidate(title, artist="Amenra", album="Afterlife"):
    return {"name": title, "artists": [{"name": artist}], "album": {"name": album}}

assert relevant("AMENRA", REVERSE)
assert relevant("Amenra", "Tuo Htiw Evil Dna No Og Ot")
assert not relevant("Another Artist", REVERSE)
assert not relevant("Amenra", NORMAL)
assert not relevant("Amenra", "Thgil Fo Gniyd Eht")
assert not relevant("Amenra", "Nworc Ym Reaw")
assert not relevant("Amenra", REVERSE + " (Live)")
state = {}
assert fallback_title("Amenra", REVERSE, 2, state) is None
observe_primary(state, 0, [candidate(NORMAL)])
assert fallback_title("Amenra", REVERSE, 2, state) is None
observe_primary(state, 1, [candidate("Synthetic Unrelated Song")])
assert fallback_title("Amenra", REVERSE, 0, state) is None
assert fallback_title("Amenra", REVERSE, 1, state) is None
assert fallback_title("Amenra", REVERSE, 2, state) == NORMAL
assert exact_candidate(candidate(REVERSE), REVERSE)
assert not exact_candidate(candidate(NORMAL), REVERSE)
assert exact_candidate(candidate(NORMAL), NORMAL, normal_fallback=True)
assert not exact_candidate(candidate(REVERSE), NORMAL, normal_fallback=True)
assert not exact_candidate(candidate(NORMAL, "Other Artist"), NORMAL, normal_fallback=True)
assert not exact_candidate(candidate(NORMAL, album="Synthetic Compilation"), NORMAL, normal_fallback=True)
assert not exact_candidate(candidate(NORMAL+" (Live)"), NORMAL, normal_fallback=True)
assert not exact_candidate(candidate(NORMAL+" (Remix)"), NORMAL, normal_fallback=True)
assert not exact_candidate({"name": NORMAL, "artists": [{"name":"Amenra"},{"name":"Other"}]}, NORMAL, normal_fallback=True)
state2 = {}
observe_primary(state2, 0, [dict(candidate(REVERSE), is_playable=False)])
observe_primary(state2, 1, [])
assert fallback_title("Amenra", REVERSE, 2, state2) is None
# The normal recording is never rewritten into the reverse, or vice versa.
assert fallback_title("Amenra", NORMAL, 2, state) is None

root = Path(__file__).parent
src = (root / "vuurland_sync.py").read_text(encoding="utf-8")
finder = src[src.index("def find_spotify_track("):src.index("def add_tracks(")]
assert finder.index("v101_original_key = v101_radio_key(artist, title)") < finder.index("v317.fallback_title(")
assert "v317.observe_primary(matcher_state, search_variant, items)" in finder
assert "item, v317.NORMAL if _v317_fallback else v317.REVERSE," in finder
assert "normal_fallback=bool(_v317_fallback)):" in finder
assert "if uri in playlist_uris:" in src
assert '"v317_owner_amenra_reverse_fallback"' in (root / "v203_matcher_upgrade_requeue.py").read_text(encoding="utf-8")
print("OK: exact reverse preferred, normal fallback only after two checked misses; all independent recordings protected.")
