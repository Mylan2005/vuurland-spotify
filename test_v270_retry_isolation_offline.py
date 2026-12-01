from v270_retry_isolation import label_retries,mark_miss,clear_miss
from v221_source_round_robin import fair_source_candidates
from v256_station_hygiene import non_music_fragment
key=lambda a,t:a+"|"+t
cache={}
old={"artist":"Old","title":"Song","source":"radio","_v116_fifo_seq":1}
fresh={"artist":"Fresh","title":"Song","source":"radio","_v116_fifo_seq":2}
fresh2={"artist":"Fresh2","title":"Song","source":"radio","_v116_fifo_seq":3}
mark_miss(old,cache,key)
old["_v34_search_variant"]=0
restored={k:v for k,v in old.items() if k!="_v270_retry"}
queue=[restored,fresh,fresh2]
label_retries(queue,cache,key)
assert [x["artist"] for _,x in fair_source_candidates(queue,("radio",),None)]==["Fresh","Fresh2","Old"]
assert restored["_v270_retry"]
assert len(queue)==3
assert [x["artist"] for _,x in fair_source_candidates([restored],("radio",),None)]==["Old"]
clear_miss(cache,key("Old","Song"))
assert not cache["__v270_attempted_misses"]
assert non_music_fragment("wbru","Science Podcast","Why are there so many birds in this city?")
assert not non_music_fragment("wbru","Musician","Podcast")
assert not non_music_fragment("wbru","Science Podcast","Short Song")
print("V270 retry isolation and podcast tests passed")
