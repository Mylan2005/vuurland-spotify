"""Offline: stream metadata, chronological durable handoff and source safety."""
import io
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import v282_caprice_post_metal as cap

def block(text):
    b = text.encode("utf-8")
    return b + b"\0" * ((-len(b)) % 16)

assert cap.parse_metadata(block("StreamTitle='Amenra - A Solitary Reign';StreamUrl='';")) == ("Amenra", "A Solitary Reign")
assert cap.parse_metadata(block("StreamTitle='Cult of Luna - The Silent Man - Live';")) == ("Cult of Luna", "The Silent Man - Live")
assert cap.parse_metadata(block("StreamTitle='Radio Caprice';")) is None
assert cap.read_exact(io.BytesIO(b"abc"), 3) == b"abc"
class Response:
    headers = {"icy-metaint": "4"}
    def __init__(self):
        b = block("StreamTitle='Amenra - A Solitary Reign';")
        self.raw = io.BytesIO(b"abcd" + bytes([len(b)//16]) + b)
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def raise_for_status(self): pass
with patch.object(cap.requests, "get", return_value=Response()):
    gen = cap.icy_tracks("http://example.test")
    assert next(gen) == ("Amenra", "A Solitary Reign")
    gen.close()
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/"spool"
    path.write_text("\n".join(json.dumps(x) for x in [
        [10,"Amenra","A Solitary Reign"], [20,"Cult of Luna","The Silent Man"],
        [30,"Rosetta","Wake"]])+"\n"+"{partial", encoding="utf-8")
    tracks = cap.load_spool(path)
    current = [(a+"|||"+t,a,t) for a,t in tracks]
    state = {}
    assert [x[1] for x in reversed(cap.new_arrivals(tracks,current,state))] == ["Amenra","Cult of Luna","Rosetta"]
    assert cap.new_arrivals(tracks,current,state) == []
    assert state[cap.STATE] == 30
    assert cap.new_arrivals(cap.Plays(), [], state) == []
    assert state[cap.STATE] == 30
    with path.open("w",encoding="utf-8") as f:
        f.write(json.dumps([40,"Amenra","Razoreater"])+"\n")
    tracks = cap.load_spool(path)
    assert cap.new_arrivals(tracks,[("k",*tracks[0])],state) == [("k","Amenra","Razoreater")]
src = Path("vuurland_sync.py").read_text(encoding="utf-8")
assert '"caprice_post_metal": ("Radio Caprice - Post Metal", v282.fetch_tracks,' in src
assert 'arrivals = v282.new_arrivals(source["tracks"], current, cache)' in src
assert 'for key, artist, title in reversed(arrivals):' in src
assert 'max_additions_per_round = 1' in src
assert 'global_music_reject_reason(artist, title)' in src
from vuurland_music_policy import global_music_reject_reason
assert not global_music_reject_reason("Amenra","A Solitary Reign")
print("Caprice: offline metadata capture and FIFO handoff passed")
