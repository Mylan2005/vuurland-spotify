from v268_matcher_observability import start,reject,plan_query,known_recording_query,record
state={"queries":["old"]}
start(state)
assert plan_query(state,"old",[("new","fresh")],1)=="fresh"
assert state["strategy"]=="new"
assert plan_query(state,"old",[("new","fresh")],1,protected=True)=="old"
assert plan_query(state,"old",[("new","fresh")],0)=="old"
item={"id":"A"*22,"name":"Song","artists":[{"name":"Artist"}]}
for _ in range(25): reject(state,item,"market_restricted")
assert len(state["rejections"])==20
cache={"__v265_recordings":{"artist|song":{"isrc":"USABC1234567","id":"A"*22}}}
assert known_recording_query(cache,"Artist","Song")=="isrc:USABC1234567"
cache["__v265_recordings"]["artist|song"]["conflict"]=True
assert known_recording_query(cache,"Artist","Song") is None
record(cache,"radio","Artist","Song",state,False,1)
assert cache["__v268_replay"]["artist|song"]["rejections"][0]["reason"]=="market_restricted"
record(cache,"radio","Artist","Song",state,True,2)
assert not cache["__v268_replay"]
row=next(iter(cache["__v268_metrics"].values()))["268"]["radio"]
assert row["attempts"]==2 and row["matched"]==1 and row["missed"]==1
print("V268 evidence and query planning tests passed")

from v268_matcher_observability import catalog_number_query, observed_retry_relevant, report
assert catalog_number_query("Artist","Song Pt. 2") == 'artist:"Artist" track:"Song part 2"'
assert catalog_number_query("Artist","Song 2") is None
evidence={"artist":"Artist","title":"Song","source":"radio","rejections":[{"reason":"mandatory_guest_missing"}]}
assert observed_retry_relevant("Artist","Song",evidence)
assert not observed_retry_relevant("Artist","Other",evidence)
assert not observed_retry_relevant("Artist","Song",dict(evidence,rejections=[{"reason":"market_restricted"}]))
assert report(cache)["268"]["radio"]["match_rate"]==50
