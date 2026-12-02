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
