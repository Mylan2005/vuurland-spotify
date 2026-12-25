"""v234: 10.000-grens zonder echte Spotify-writes of wijzigingen aan wachtrij.

Voer het echte get_active_volume_playlist-functieobject uit met uitsluitend
lokale Spotify-stubs. Valideer de overgang, restart en re-use van Vol 2.
"""
import ast
from pathlib import Path

src = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
tree = ast.parse(src)
fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
          and n.name == "get_active_volume_playlist")
code = compile(ast.Module(body=[fn], type_ignores=[]), "<volume-boundary>", "exec")

base_id = "test-volume-1"
vol2_id = "test-volume-2"
existing = {base_id: 9999}
created = []
saved = []

def get_playlist_total(pid):
    return existing[pid]

def find_named_playlist(name):
    return vol2_id if name == "🔥 Vol 2" and vol2_id in existing else None

def create_volume_playlist(n):
    assert n == 2, "Never create an unexpected volume"
    created.append(n)
    existing[vol2_id] = 0
    return vol2_id

scope = {
    "VOLUME_LIMIT": 10000,
    "VOLUME_NAME_PREFIX": "🔥 Vol ",
    "PLAYLIST_ID": base_id,
    "_get_playlist_total": get_playlist_total,
    "_find_named_playlist": find_named_playlist,
    "_create_volume_playlist": create_volume_playlist,
    "save_cache": lambda cache: saved.append(dict(cache)),
}
exec(code, scope)
choose = scope["get_active_volume_playlist"]
cache = {
    "__vuurland_volume_playlists": {"1": base_id},
    "__vuurland_active_volume": 1,
    "__vuurland_active_playlist_id": base_id,
    "__vuurland_active_playlist_count": 9999,
}
assert choose(cache) == (base_id, 1, 9999)
assert not created

# At exactly 10k, the next call creates volume 2, no extra writes in vol 1.
existing[base_id] = 10000
cache["__vuurland_active_playlist_count"] = 10000
assert choose(cache) == (vol2_id, 2, 0)
assert created == [2]
assert cache["__vuurland_volume_playlists"] == {"1": base_id, "2": vol2_id}
assert saved[-1]["__vuurland_active_volume"] == 2

# A new runner must reuse volume 2, never create an extra duplicate.
assert choose(dict(cache)) == (vol2_id, 2, 0)
assert created == [2]

# If Spotify already had Vol 2, find and reuse it.
old_cache = {"__vuurland_volume_playlists": {"1": base_id},
             "__vuurland_active_volume": 1,
             "__vuurland_active_playlist_id": base_id,
             "__vuurland_active_playlist_count": 10000}
existing[vol2_id] = 22
assert choose(old_cache) == (vol2_id, 2, 22)
assert created == [2]

# When the source count is stale but the final 10 places are reached, live
# add-flow must re-read the real Spotify total before add_tracks().
assert "VOLUME_EXACT_COUNT_GUARD = 10" in src
assert "if active_playlist_count >= VOLUME_LIMIT - VOLUME_EXACT_COUNT_GUARD:" in src
guard = src.index("if active_playlist_count >= VOLUME_LIMIT - VOLUME_EXACT_COUNT_GUARD:")
add = src.index("        was_added = add_tracks(\n", guard)
assert src.index("active_playlist_count = _get_playlist_total(playlist_id)", guard) < add
assert src.index("= get_active_volume_playlist(cache)", guard) < add
print("✅ v234: 9.999→10.000→Vol 2; restart, bestaande Vol 2 en exacte guard veilig.")


# v314: owner removes tracks from completed volumes. The highest registered
# volume must remain registered and all future additions use the same FIFO.
import time
from unittest.mock import patch

ids = {str(n): f"synthetic-volume-{n}" for n in range(1,5)}
totals = {ids["1"]: 9999, ids["2"]: 9997, ids["3"]: 10000, ids["4"]: 2100}
reads = []
def counted(pid):
    reads.append(pid)
    return totals[pid]
scope["PLAYLIST_ID"] = ids["1"]
scope["_get_playlist_total"] = counted
scope["_find_named_playlist"] = lambda _: None
scope["_create_volume_playlist"] = lambda _: (_ for _ in ()).throw(AssertionError("unexpected create"))
cache = {"__vuurland_volume_playlists": dict(ids),
         "__vuurland_active_volume":4,
         "__vuurland_active_playlist_id":ids["4"],
         "__vuurland_active_playlist_count":2100,
         "__playlist_keys":["historical-deleted"],
         "__playlist_uris":["historical-uri"],
         "__playlist_isrcs":["historical-code"],
         "__v227_last_source_turn":"synthetic-source"}
with patch("time.time",return_value=100000):
    assert choose(cache)==(ids["1"],1,9999)
    assert reads==[ids["1"],ids["2"],ids["3"]]
    # Simulate the existing local count increment after a successful POST.
    totals[ids["1"]]=10000
    cache["__vuurland_active_playlist_count"]=10000
    assert choose(cache)==(ids["2"],2,9997)
    for count in (9998,9999):
        totals[ids["2"]]=count
        cache["__vuurland_active_playlist_count"]=count
        assert choose(cache)==(ids["2"],2,count)
    totals[ids["2"]]=10000
    cache["__vuurland_active_playlist_count"]=10000
    assert choose(cache)==(ids["4"],4,2100)
    assert reads==[ids["1"],ids["2"],ids["3"],ids["4"]]
    assert choose(cache)==(ids["4"],4,2100)
    assert len(reads)==4
    # Another deletion is discovered by the next hourly check, not by a
    # full rescan or extra Search. Restart with the same persisted state.
    totals[ids["3"]]=9999
with patch("time.time",return_value=103601):
    assert choose(dict(cache))==(ids["3"],3,9999)
assert cache["__vuurland_volume_playlists"]==ids
assert cache["__playlist_keys"]==["historical-deleted"]
assert cache["__playlist_uris"]==["historical-uri"]
assert cache["__playlist_isrcs"]==["historical-code"]
assert cache["__v227_last_source_turn"]=="synthetic-source"

# Missing/ambiguous volume registrations cannot fall back to Vol 1.
for mapping in ({"1":ids["1"],"4":ids["4"]},
                {"1":ids["1"],"2":ids["1"]}):
    try:
        choose({"__vuurland_volume_playlists":mapping})
    except RuntimeError:
        pass
    else:
        raise AssertionError("invalid mapping allowed")
# Malformed count responses are not treated as an empty playlist.
total_fn = next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                and n.name=="_get_playlist_total")
total_scope = {}
exec(compile(ast.Module(body=[total_fn],type_ignores=[]),"<total>","exec"),total_scope)
for response in ({}, {"total":None}, {"total":-1}, {"total":True}):
    total_scope["spotify_request"] = lambda *a, **k: response
    try:
        total_scope["_get_playlist_total"]("synthetic")
    except RuntimeError:
        pass
    else:
        raise AssertionError("invalid count accepted")
print("v314: oldest gap refill, hourly checks, restart, no dedupe/cursor changes.")


# Cached full frontier with a new manual deletion: do not create another volume.
scope["PLAYLIST_ID"] = "synthetic-single"
scope["_get_playlist_total"] = lambda _: 9999
with patch("time.time",return_value=200000):
    assert choose({"__vuurland_volume_playlists":{"1":"synthetic-single"},
                   "__vuurland_active_volume":1,
                   "__vuurland_active_playlist_id":"synthetic-single",
                   "__vuurland_active_playlist_count":10000})==("synthetic-single",1,9999)

# A URI with an unresolved POST to a different volume cannot be appended.
add_fn = next(n for n in tree.body if isinstance(n,ast.FunctionDef)
              and n.name=="add_tracks")
pending = {"__v247_uncertain_playlist_appends":{
    "old|spotify:track:synthetic":{"playlist_id":"old","uri":"spotify:track:synthetic"}}}
def unexpected_request(*args, **kwargs):
    raise AssertionError("cross-volume uncertain URI must not reach Spotify")
add_scope = {"is_blocked_german_spotify_uri":lambda _:False,
             "load_cache":lambda:pending, "spotify_request":unexpected_request}
exec(compile(ast.Module(body=[add_fn],type_ignores=[]),"<add>", "exec"),add_scope)
assert add_scope["add_tracks"]("new",["spotify:track:synthetic"]) is None


# v321: a persisted pre-upgrade full count must not hide an owner's gaps,
# even if the cached observation is less than an hour old. After renewal,
# the exact reported 9998 / 9998 scenario fills Vol 2 then Vol 3 then Vol 4.
scope["PLAYLIST_ID"] = ids["1"]
scope["_get_playlist_total"] = counted
totals.update({ids["1"]:10000, ids["2"]:9998, ids["3"]:9998, ids["4"]:2100})
reads.clear()
cache = {
    "__vuurland_volume_playlists":dict(ids),
    "__vuurland_active_volume":4,
    "__vuurland_active_playlist_id":ids["4"],
    "__vuurland_active_playlist_count":2100,
    "__v314_refill_counts":{str(n):{"playlist_id":ids[str(n)],"count":10000,
                                    "checked_at":299999} for n in (1,2,3)},
    "__playlist_keys":["historical-deleted"],
    "__playlist_uris":["historical-uri"],
    "__playlist_isrcs":["historical-code"],
    "__v227_last_source_turn":"synthetic-source",
}
with patch("time.time",return_value=300000):
    for expected in [2,2,3,3,4]:
        pid, number, count = choose(cache)
        assert number == expected, (number,expected)
        if number != 4:
            totals[pid] += 1
            cache["__vuurland_active_playlist_count"] = totals[pid]
    assert reads == [ids["1"],ids["2"],ids["3"],ids["4"]]
    reads.clear()
    assert choose(dict(cache))==(ids["4"],4,2100)
    assert not reads  # no recurring extra API calls on restart
assert cache["__playlist_keys"]==["historical-deleted"]
assert cache["__playlist_uris"]==["historical-uri"]
assert cache["__playlist_isrcs"]==["historical-code"]
assert cache["__v227_last_source_turn"]=="synthetic-source"

# A full authoritative capacity can never be treated as a vacant slot.
totals.update({ids["2"]:10000,ids["3"]:10000})
with patch("time.time",return_value=303601):
    assert choose(cache)==(ids["4"],4,2100)
calls=[]
def count_only(*args, **kwargs):
    calls.append((args,kwargs))
    return {"total":9998}
total_scope["spotify_request"]=count_only
assert total_scope["_get_playlist_total"]("synthetic")==9998
assert len(calls)==1
assert calls[0][1]["params"]=={"limit":1,"offset":0,"fields":"total"}
assert calls[0][1]["headers"]=={"Cache-Control":"no-cache"}
print("v321: 9998 + 9998, one-time count renewal, no extra Search or state reset.")

# The owner wants just music outcome rows; technical diagnostics are retained.
import io
import re
import tempfile
from live_music_stream import stream
with tempfile.TemporaryDirectory() as root:
    visible=[]
    raw = (
        "VUURLAND → SPOTIFY\n"
        "v321: Volume 2 capaciteit gecontroleerd: 9998/10000.\n"
        "v321: Schrijfbestemming Volume 2.\n"
        "🎯 v224 Spotify-zoekbeurt: dkfm_edge\n"
        "⚠️ Geen betrouwbare Spotify-match gevonden: Fictief - Onbekend\n"
        "⏱️ v311: geen toevoeging in dit slot; zoekbeurten 1\n"
        "VUURLAND → SPOTIFY\n"
        "🎯 v224 Spotify-toevoegbeurt: morow_fm\n"
        "✅ Toegevoegd: Synthetic - Track\n"
        "⏱️ v311: toevoeging voltooid; radio 3.2s\n"
        "❌ Synthetic diagnostic\n"
        "v321: unrelated technical content\n"
    )
    log = Path(root)/"synthetic.log"
    stream(io.StringIO(raw), log, emit=lambda line,**kwargs:visible.append(line))
    assert len(visible)==2, visible
    assert re.fullmatch(r"⚠️ \d{2}:\d{2} \| DKFM Edge \| Geen betrouwbare Spotify-match: Fictief - Onbekend",visible[0])
    assert re.fullmatch(r"✅ \d{2}:\d{2} \| Morow FM \| Synthetic — Track",visible[1])
    assert log.read_text(encoding="utf-8")==raw


# Fresh authoritative routing counts must also satisfy the subsequent hourly
# count stage. Never skip the final pre-POST guard or overwrite a newer stamp.
scope["PLAYLIST_ID"] = ids["1"]
scope["_get_playlist_total"] = counted
totals.update({ids["1"]:10000,ids["2"]:9999,ids["3"]:10000,ids["4"]:2100})
reads.clear()
cache = {"__vuurland_volume_playlists":dict(ids),
         "__vuurland_active_volume":2,
         "__vuurland_active_playlist_id":ids["2"],
         "__vuurland_active_playlist_count":9999,
         "__v164_playlist_count_checked_at":1}
with patch("time.time",return_value=400000):
    assert choose(cache)==(ids["2"],2,9999)
    assert cache["__v164_playlist_count_checked_at"]==400000
    assert reads==[ids["1"],ids["2"],ids["3"]]
    cache["__v164_playlist_count_checked_at"]=400001
    assert choose(cache)==(ids["2"],2,9999)
    assert cache["__v164_playlist_count_checked_at"]==400001
    totals[ids["2"]]=10000
    cache["__vuurland_active_playlist_count"]=10000
    assert choose(cache)==(ids["4"],4,2100)
    assert cache["__v164_playlist_count_checked_at"]==400000
    assert reads==[ids["1"],ids["2"],ids["3"],ids["4"]]
# An unknown frontier count which is already full is never read twice in
# routing; the existing next volume is checked and reused.
scope["PLAYLIST_ID"]=ids["1"]
scope["_find_named_playlist"]=lambda _:ids["2"]
totals[ids["1"]]=10000
totals[ids["2"]]=22
reads.clear()
with patch("time.time",return_value=500000):
    cache={"__vuurland_volume_playlists":{"1":ids["1"]},
           "__vuurland_active_volume":1,
           "__vuurland_active_playlist_id":ids["1"],
           "__vuurland_active_playlist_count":None}
    assert choose(cache)==(ids["2"],2,22)
    assert reads==[ids["1"],ids["2"]]
    assert cache["__v164_playlist_count_checked_at"]==500000
print("Fresh capacity observation reused; no redundant count read and final guard intact.")
