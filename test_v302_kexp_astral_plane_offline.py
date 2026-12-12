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

# V312: exact Mechanical Breakdown programme, timezone, episode and cursor.
now2=datetime(2026,12,12,12,tzinfo=timezone.utc)
def mechanical_fake(path,params):
    if path=="shows/":
        assert params["start_time_after"]=="2026-12-12T08:50:00Z"
        return {"results":[{"id":123,"program":999,"program_name":"Mechanical Breakdown","start_time":"2026-12-12T09:00:00Z"},
                           {"id":124,"program":998,"program_name":"Street Sounds","start_time":"2026-12-12T09:00:00Z"}]}
    assert params["airdate_before"]=="2026-12-12T11:00:00Z"
    return {"results":[play(10,"Synthetic Artist","First Track",sid=123,when="2026-12-12T09:10:00Z"),
                       play(11,"Other Artist","Not This Show",sid=124,when="2026-12-12T09:11:00Z"),
                       play(12,"Host","Talk",kind="airbreak",sid=123,when="2026-12-12T09:12:00Z"),
                       play(13,"Synthetic Artist","Too Late",sid=123,when="2026-12-12T11:01:00Z")]}
mechanical=k.Plays(k.read_mechanical(now2,mechanical_fake))
assert mechanical==[("Synthetic Artist","First Track")]
current2=[(a+"|||"+t,a,t) for a,t in mechanical]
cache2={}
assert k.mechanical_arrivals(mechanical,current2,cache2)==[]
assert k.MECHANICAL_STATE in cache2 and k.STATE not in cache2
ns=mechanical.rows[0][0]+60*10**9
later=k.Plays([(ns,"Synthetic Artist","Second Track")]+mechanical.rows)
later_current=[(a+"|||"+t,a,t) for a,t in later]
assert k.mechanical_arrivals(later,later_current,cache2)==later_current[:1]
assert k.mechanical_arrivals(later,later_current,cache2)==[]
assert "kexp_mechanical_breakdown" in s.RADIO_SOURCE_ORDER
assert ACTIVE_SOURCES["kexp_mechanical_breakdown"]==BRONNEN["kexp_mechanical_breakdown"]=="KEXP Mechanical Breakdown"
