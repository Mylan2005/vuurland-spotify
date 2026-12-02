"""No network or Spotify calls; public API format and durable play cursor."""
from pathlib import Path
from unittest.mock import patch
import v275_post_rock_nation as station


def entry(i, artist, title):
    return {"sh_id": i, "played_at": 1000+i*100, "song": {"artist": artist, "title": title}}


def payload(now, history, next_song=None):
    return {"station": {"shortcode": "radio"}, "is_online": True,
            "now_playing": now, "song_history": history, "playing_next": next_song}


def current(tracks):
    return [(a.lower()+"|||"+t.lower(), a, t) for a,t in tracks]


old = entry(152618, "Oh Hiroshima", "Drones")
now = entry(152619, "Daturah", "Ghost Track")
future = entry(152620, "Arctic Rise", "Sky")
raw = payload(now, [old, old, {}], future)
tracks = station.parse(raw)
assert list(tracks) == [("Daturah", "Ghost Track"), ("Oh Hiroshima", "Drones")]
cache = {}
assert station.new_arrivals(tracks, current(tracks), cache) == current(tracks)[:1]
assert station.new_arrivals(tracks, current(tracks), cache) == []
new = station.parse(payload(future, [now, old]))
assert station.new_arrivals(new, current(new), cache) == current(new)[:1]
assert station.new_arrivals(tracks, current(tracks), cache) == []  # stale cache
assert station.parse({"code": 403}) == []
assert station.parse({**raw, "is_online": False}) == []
saved = dict(cache)
assert station.new_arrivals(station.Plays(), [], cache) == [] and cache == saved
gap = station.parse(payload(entry(152630,"Caspian","Flowers"), [entry(152629,"MONO","Ashes")]))
assert station.new_arrivals(gap, current(gap), cache) == current(gap)
with patch.object(station.requests, "get") as get:
    get.return_value.json.return_value = raw
    assert station.fetch_tracks() == tracks
    get.return_value.raise_for_status.side_effect = station.requests.HTTPError("403")
    assert station.fetch_tracks() == []
source = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
assert '"post_rock_nation": ("Post-Rock Nation Radio", v275.fetch_tracks,' in source
assert 'arrivals = v275.new_arrivals(source["tracks"], current, cache)' in source
assert source.index("added_to_live_queue = v96_collect_live_plays(") < source.index("V146_SPOTIFY_INTERVAL_SECONDS = 60")
print("✅ Post-Rock Nation: API-format, live-start, volgende track niet vroegtijdig toegevoegd, herhalingen, storingen en herstel getest.")
