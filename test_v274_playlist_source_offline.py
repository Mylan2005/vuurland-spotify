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

# V276: all three volumes, different URI/same recording, history, and missing.
def at(i, code):
    x = t(i)
    x["item"]["external_ids"]["isrc"] = code
    return x
v1, v2 = "a"*22, "b"*22
pages = {v1:[at(1,"A")], v2:[at(2,"B")], v.VOLUME3:[at(3,"C")],
         v.PERSONAL:[at(1,"A"),at(2,"B"),at(3,"C"),at(4,"A"),at(5,"E"),at(6,"F"),at(7,"F"),{}]}
def audit_request(method,path,params):
    assert method == "GET"
    entries = pages[path.split("/")[2]]
    off = params["offset"]
    return {"items":entries[off:off+50],"total":len(entries)}
c = {"__vuurland_volume_playlists":{"1":v1,"2":v2,"3":v.VOLUME3},
     "__playlist_uris":[at(5,"E")["item"]["uri"]]}
q = []
for i in range(4):
    assert v.personal_due(c,now=1000+i*120)
    v.personal_page(c,q,audit_request,lambda a,b:a+b,now=1000+i*120)
r = v.audit_summary(c)
assert r["status"] == "voltooid"
assert r["source_rows"] == 8 and r["exact"] == 3 and r["same_recording"] == 1
assert r["volume_matches"] == {"1":2,"2":1,"3":1}
assert len(r["cache_only"]) == 1 and len(r["missing"]) == 2 and r["unavailable"] == 1
assert len(q) == 1 and q[0]["_v274_uri"] == at(6,"F")["item"]["uri"]
assert not v.personal_due(c,now=1480)
assert v.personal_due(c,now=4960)
print("V276 audit tests OK")
