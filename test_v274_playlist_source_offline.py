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
