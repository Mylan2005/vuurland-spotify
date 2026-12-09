"""Exact KEXP programme identity, talk removal and persistent dedupe."""
from datetime import datetime, timezone
from unittest.mock import patch
import v302_kexp_astral_plane as k
import vuurland_sync as s
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
now=datetime(2026,12,9,13,tzinfo=timezone.utc)
show={"id":68478,"program":38,"program_name":"Astral Plane","start_time":"2026-12-03T03:00:15Z"}
def play(i,a,t,kind="trackplay",sid=68478,when="2026-12-03T03:05:00Z"):
    return {"id":i,"show":sid,"artist":a,"song":t,"airdate":when,"play_type":kind}
def fake(path,params):
    if path=="shows/":
        assert params["start_time_after"]=="2026-12-03T02:50:00Z"
        return {"results":[show,dict(show,id=22,program=99,program_name="Other")]}
    assert params["airdate_after"]=="2026-12-03T03:00:00Z"
    return {"results":[play(1,"Radiohead","Myxomatosis"),play(2,None,None,"airbreak"),play(3,"Portishead","Sour Times",when="2026-12-03T04:05:00Z"),play(4,"Future","Song",when="2026-12-10T00:00:00Z")]}
rows=k.read_episode(now,fake)
p=k.Plays(rows)
assert p==[("Portishead","Sour Times"),("Radiohead","Myxomatosis")]
current=[(a+"|||"+t,a,t) for a,t in p]
cache={}
assert k.new_arrivals(p,current,cache)==current
assert k.new_arrivals(p,current,cache)==[]
def wrong(path,params):
    if path=="shows/":return {"results":[show]}
    return {"results":[play(5,"Other","Song",sid=22)]}
assert k.read_episode(now,wrong)==[]
assert k.read_episode(now,lambda path,params:{"results":[dict(show,program=99)]})==[]
assert "kexp_astral_plane" in s.RADIO_SOURCE_ORDER
assert ACTIVE_SOURCES["kexp_astral_plane"]==BRONNEN["kexp_astral_plane"]=="KEXP Astral Plane"
print("KEXP Astral Plane: programme 38, actual trackplays only, persistent cursor OK")
