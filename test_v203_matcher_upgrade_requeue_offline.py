"""v203: offline unit/regression gates, no Spotify, no persistent mutations."""
import ast
from pathlib import Path
from v203_matcher_upgrade_requeue import (
    applicable_rules, release_for_matcher_upgrades, MATCHER_RETRY_RULES,
)

def key(a, t):
    return a.casefold().strip() + "|||" + t.casefold().strip()

SOURCES = ("vuurland", "indie_select", "dark_edge")
def run(cache, queue, seen=(), allowed=lambda a,t: True, now=2000000000):
    return release_for_matcher_upgrades(
        cache, queue, set(seen), active_sources=SOURCES, make_key=key,
        in_playlist=lambda a,t,known: key(a,t) in known,
        eligible=allowed, now=now,
    )

def parked(a="Tired Pony", t="All Things At Once", source="indie_select"):
    k = key(a, t)
    return k, {
        "__v51_radio_unmatched": {
            k: {"artist": a, "title": t, "source": source, "failed_at": 100}
        },
        "__v51_radio_failed_searches": {k: 5},
        "__not_found_v35__" + k: 123,
        "unrelated": "keep",
    }

assert "v200_tired_pony_verified_catalog_title" in applicable_rules("Tired Pony", "All Things At Once")
assert "v199_exact_trailing_artist" in applicable_rules("Birkii", "Holy War - Birkii")
assert "v194_reversed_the_artist_credit" in applicable_rules("Decemberists, The", "Rise To Me")
for a, t in (
    ("Hyper Nova", "Lost In Space"),
    ("Tired Pony", "All Things All At Once Remix"),
    ("Birkii", "Holy War - Other Artist"),
    ("Tired Pony Tribute", "All Things At Once"),
    ("Artist", "Song"),
):
    assert applicable_rules(a, t) == (), (a,t)

# General spelling fixes are retry-eligible only for real historical misses.
assert "v238_general_radio_metadata" in applicable_rules("GoldLink x Hare Squead", "Herside Story")
assert "v238_general_radio_metadata" in applicable_rules("Portishead", "Portishead - Half Day Closing")
assert "v238_spotify_search_spelling" in applicable_rules("Josh Rouse", "Streetlights")
assert "v238_spotify_search_spelling" in applicable_rules("T R A C E S", "conceal")
assert applicable_rules("GoldLink & Hare Squead", "Herside Story") == ()
k_spelling, spelling_cache = parked("Josh Rouse", "Streetlights")
spelling_queue = []
assert run(spelling_cache, spelling_queue) == (1, 0)
assert spelling_queue[0] == {"artist": "Josh Rouse", "title": "Streetlights", "source": "indie_select", "_v34_search_variant": 0, "_v270_retry": True}
assert k_spelling not in spelling_cache["__v51_radio_unmatched"]
assert run(spelling_cache, spelling_queue, now=2000000000 + 7 * 3600) == (0, 0)

k, cache = parked()
queue = [{"artist": "Other", "title": "First", "source": "vuurland",
          "_v116_fifo_seq": 41}]
before = queue[0].copy()
assert run(cache, queue) == (1, 0)
assert queue[0] == before and len(queue) == 2
assert queue[1]["artist"] == "Tired Pony" and queue[1]["source"] == "indie_select"
assert queue[1]["_v34_search_variant"] == 0
assert k not in cache["__v51_radio_unmatched"]
assert "__not_found_v35__" + k not in cache
assert cache["unrelated"] == "keep"
assert cache["__v203_matcher_upgrade_retried_rules"][k] == [
    "v200_tired_pony_verified_catalog_title"]
assert run(cache, queue, now=2000000000 + 7 * 3600) == (0, 0)
assert len(queue) == 2

# Further syncs cannot release the SAME rule again even if search fails.
cache["__v51_radio_unmatched"][k] = {
    "artist": "Tired Pony", "title": "All Things At Once",
    "source": "indie_select", "failed_at": 2000000010,
}
queue.clear()
assert run(cache, queue, now=2000000000 + 24 * 3600) == (0, 0)
assert len(queue) == 0

# A fresh, separately tested matcher rule may retry one more time later.
cache["__v203_matcher_upgrade_retried_rules"][k] = []
assert run(cache, queue, now=2000000000 + 24 * 3600) == (1, 0)

# Zero race with already waiting tracks: no duplicate or reordered sequence.
k, cache = parked("Birkii", "Holy War - Birkii")
waiting = [{"artist":"Birkii", "title":"Holy War - Birkii", "source":"indie_select",
            "_v34_retry_at": 999999999, "_v34_search_variant": 2,
            "_v116_fifo_seq": 12}]
before = waiting[0].copy()
assert run(cache, waiting) == (0, 0)
assert waiting == [before]

# Missing or unproven source, wrong key, playlist, seen and filters fail closed.
for mode in ("unknown_source", "wrong_key", "seen", "playlist", "filter"):
    k, cache = parked()
    if mode == "unknown_source":
        cache["__v51_radio_unmatched"][k]["source"] = "invented"
    if mode == "wrong_key":
        cache["__v51_radio_unmatched"][k]["artist"] = "Not Tired Pony"
    if mode == "playlist":
        cache["__playlist_keys"] = [k]
    q=[]
    assert run(cache, q, seen=[k] if mode == "seen" else [],
               allowed=lambda a,t: mode != "filter") == (0, 0), mode
    assert not q and k in cache["__v51_radio_unmatched"], mode

# One per 6h even when multiple proven misses exist.
k, cache = parked()
k2 = key("Birkii", "Holy War - Birkii")
cache["__v51_radio_unmatched"][k2] = {
    "artist": "Birkii", "title": "Holy War - Birkii",
    "source": "vuurland", "failed_at": 100,
}
q=[]
assert run(cache, q) == (1, 0)
assert run(cache, q, now=2000000000+30) == (0, 0)
assert run(cache, q, now=2000000000+7*3600) == (1, 0)
assert len(q) == 2 and q[0]["artist"] == "Tired Pony"

# Large existing FIFO and 100+ Duyster items must not block a verified retry.
from v203_matcher_upgrade_requeue import RADIO_RETRY_MAX_TOTAL_QUEUE
k, cache = parked("Tired Pony", "All Things At Once", source="duyster")
cache["__v50_duyster_unmatched"] = cache.pop("__v51_radio_unmatched")
q = [{"artist": "Duyster older", "title": str(i), "source": "duyster"} for i in range(9001)]
q += [{"artist": "Other", "title": str(i), "source": "vuurland"} for i in range(11000)]
original = list(q)
assert run(cache, q) == (1, 0)
assert q[:-1] == original and q[-1]["source"] == "duyster"
assert len(q) == 20002

# The shared limits still prevent unbounded queue growth.
k, cache = parked()
q = [{"artist": "Other", "title": str(i), "source": "vuurland"} for i in range(RADIO_RETRY_MAX_TOTAL_QUEUE)]
assert run(cache, q) == (0,0) and len(q) == RADIO_RETRY_MAX_TOTAL_QUEUE

# Corrupt state must never trigger broad requeue.
k, cache = parked()
cache["__v203_matcher_upgrade_retried_rules"] = "not-a-dict"
q=[]
assert run(cache, q) == (0,0) and not q

src = (Path(__file__).parent/"vuurland_sync.py").read_text(encoding="utf-8")
ast.parse(src)
assert "max_additions_per_round = 1" in src
assert "SPOTIFY_SEARCH_HTTP_LIMIT = 1" in src
assert "v203_release_matcher_upgrade(" in src
assert "v116_stamp_fifo(live_queue, cache)" in src
assert len(MATCHER_RETRY_RULES) == len(set(MATCHER_RETRY_RULES))
print("✅ v203: specific matcher triggers, exact source/identity, FIFO, caps, no repeated old rules.")

# Exact user-requested Lorelei retry; do not conflate distinct artist credits.
assert "lorelei_user_requested_retry" in applicable_rules("Lorelei", "Throwaway")
assert "lorelei_user_requested_retry" in applicable_rules(" LORELEI ", "Windmill")
for other_artist in ("This Is Lorelei", "Lorelei Salone", "Lorelei Tribute"):
    assert "lorelei_user_requested_retry" not in applicable_rules(other_artist, "Throwaway")
old_key, c = parked()
lorelei_key = key("Lorelei", "Throwaway")
second_key = key("Lorelei", "Windmill")
for title in ("Throwaway", "Windmill"):
    c["__v51_radio_unmatched"][key("Lorelei", title)] = {
        "artist": "Lorelei", "title": title, "source": "indie_select"}
waiting = [{"artist": "Other", "title": "First", "source": "vuurland"}]
assert run(c, waiting) == (1, 0)
assert waiting[0]["artist"] == "Other"
assert waiting[-1]["title"] == "Throwaway" and waiting[-1]["_v270_retry"]
assert old_key in c["__v51_radio_unmatched"]
assert run(c, waiting, now=2000000000+7*3600) == (1,0)
assert waiting[-1]["title"] == "Windmill"
assert lorelei_key not in c["__v51_radio_unmatched"]
assert second_key not in c["__v51_radio_unmatched"]

# Confirmed new catalog artist name, independent retry after prior request.
assert "lorelei_salone_confirmed_alias" in applicable_rules("Lorelei", "Throwaway")
assert "lorelei_salone_confirmed_alias" in applicable_rules("Lorelei", "Any Song")
assert "lorelei_salone_confirmed_alias" not in applicable_rules("This Is Lorelei", "Throwaway")
_k, _c = parked("Lorelei", "Throwaway")
_c["__v203_matcher_upgrade_retried_rules"] = {_k: ["lorelei_user_requested_retry"]}
_q = []
assert run(_c, _q) == (1, 0)
assert _q[0]["artist"] == "Lorelei" and _q[0]["title"] == "Throwaway"
_aliases = next(ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ARTIST_ALIASES" for t in n.targets))
assert _aliases["lorelei"] == ["Lorelei Salone"]
