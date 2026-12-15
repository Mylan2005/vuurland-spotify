import v274_playlist_source as v
from pathlib import Path
import tempfile,json
def t(i):
    return {"item":{"uri":"spotify:track:"+str(i).zfill(22),"name":f"Song {i}","artists":[{"name":"Artist"}],"external_ids":{"isrc":str(i)}}}
def request(method,path,params):
    assert method=="GET"
    offset=params["offset"]
    return {"items":[t(i) for i in range(offset,min(offset+50,7227))],"total":7227}
c={"__playlist_uris":["spotify:track:"+"x"*22],"__playlist_keys":["old"],"__playlist_isrcs":["old"]}
q=[{"source":"duyster","title":"Old"},{"source":"radio"},{"source":"duyster","_v274_pid":838}]
for i in range(145):
    assert v.inventory(c,request,lambda t:{t["name"]},lambda c:None)==(i==144)
assert len(c["__playlist_uris"])==7228
assert "old" in c["__playlist_keys"]
assert v.retire_old_duyster(q,c)==1 and len(q)==2
assert c["__vuurland_volume_playlists"]["3"]==v.VOLUME3
with tempfile.TemporaryDirectory() as d:
    old=v.__file__
    v.__file__=str(Path(d)/"module.py")
    Path(d,"duyster_recent_episodes.json").write_text(json.dumps({"837":[["A","old"]],"838":[["A","new"],["A","new2"]]}))
    q=[]
    kwargs=dict(data_dir=d,key_func=lambda a,t:a+"|"+t,allowed=lambda a,t:True,in_playlist=lambda a,t,k:False)
    assert v.enqueue_recent(c,q,set(),**kwargs)==2
    assert all(x["_v274_pid"]==838 and not v.direct_uri(x) for x in q)
    assert v.enqueue_recent(c,q,set(),**kwargs)==0
    v.__file__=old
print("V274 tests OK")

# V277: retired source never calls Spotify or queues tracks; Volume 3 existing inventory retained.
c = {"__v274_personal":{"offset":100},"__v276_personal_audit":{"phase":1},
     "__v274_vol3_complete":True,"__v274_vol3_scan":{"offset":7227},
     "__playlist_uris":["preserve"],"__playlist_isrcs":["preserve"]}
assert v.retire_personal_source(c)
assert "__v274_personal" not in c and "__v276_personal_audit" not in c
assert c["__v274_vol3_complete"] and c["__v274_vol3_scan"]["offset"] == 7227
assert c["__v278_vol3_rescan_disabled"]
assert c["__playlist_uris"] == ["preserve"] and c["__playlist_isrcs"] == ["preserve"]
assert not v.retire_personal_source(c)
assert not v.personal_due(c)
def forbidden(*args, **kwargs):
    raise AssertionError("Retired source must never call Spotify")
q = []
assert v.personal_page(c,q,forbidden,forbidden) == 0 and not q
assert v.direct_uri({"source":v.SOURCE,"_v274_uri":"spotify:track:"+"a"*22}) is None
assert v.audit_summary(c)["status"] == "uitgeschakeld"
print("V277 retirement tests OK")

# An already started rescan must not call Spotify or block the FIFO.
c = {"__v277_vol3_recopy_refresh": True, "__v274_vol3_scan": {"offset": 1000, "total": 7226}, "__playlist_uris": ["preserve"]}
assert v.retire_personal_source(c)
assert v.inventory(c, forbidden, forbidden, forbidden)
assert c["__v274_vol3_scan"]["offset"] == 1000 and c["__playlist_uris"] == ["preserve"]


# Synthetic runtime state; real source observations, no Spotify API data.
from v297_miss_recovery import release_metadata, release_query
with tempfile.TemporaryDirectory() as d:
    old=v.__file__
    v.__file__=str(Path(d)/"module.py")
    try:
        songs=[
            ["Bruit ≤","The Machine Is Burning (Live at Gésu Church, 2021)"],
            ["Ethel Cain","Punish It"],
            ["Ólafur Arnalds & Nils Frahm","Time Flies"],
            ["This Is The Kit","Lamp Post"],
        ]
        k=lambda a,t:a+"|"+t
        keys=[k(*x) for x in songs]
        Path(d,"duyster_recent_episodes.json").write_text(json.dumps({"838":songs}),encoding="utf-8")
        c={"__v274_vol3_complete":True,
           "__v274_recent_done":["838|"+x for x in keys],
           "__playlist_keys":[keys[2]],
           "__not_found_v34__"+keys[0]:123,
           "__not_found_v34__other":456,
           "__v50_duyster_unmatched":{keys[0]:{"source":"duyster"}, "other":{}}}
        q=[{"artist":songs[3][0],"title":songs[3][1],"source":"duyster","_v274_pid":838}]
        original=dict(q[0])
        kw=dict(data_dir=d,key_func=k,allowed=lambda a,t:True,in_playlist=lambda a,t,known:k(a,t) in known)
        assert v.enqueue_recent(c,q,set(),**kw)==2
        assert q[0]==original and [k(x["artist"],x["title"]) for x in q[1:]]==keys[:2]
        assert all(x["_v274_pid"]==838 for x in q)
        assert "__not_found_v34__"+keys[0] not in c
        assert c["__not_found_v34__other"]==456 and "other" in c["__v50_duyster_unmatched"]
        assert keys[0] not in c["__v50_duyster_unmatched"]
        assert v.enqueue_recent(c,q,set(),**kw)==0
        assert v.enqueue_recent(c,[q[0]],set(),**kw)==0
    finally:
        v.__file__=old
assert release_metadata("Ethel Cain","Punish It")==("Ethel Cain","Punish II")
assert release_metadata("Ethel Cain","Punish")==("Ethel Cain","Punish")
assert "Live Session Collection" in release_query("Bruit ≤","The Machine Is Burning (Live at Gésu Church, 2021)",{},1,True)
assert "Lamp Post" in release_query("This Is The Kit","Lamp Post",{},1)
assert "Time Flies" in release_query("Ólafur Arnalds & Nils Frahm","Time Flies",{},1)
print("Duyster 838 targeted recheck tests OK")
