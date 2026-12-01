"""Persistent retry classification, independent of resettable search strategy."""
def historical_miss(item, cache, make_key):
    if item.get("_v270_retry") or int(item.get("_v34_search_variant",0) or 0)>0:
        return True
    key=make_key(item.get("artist",""),item.get("title",""))
    for name in ("__v270_attempted_misses","__v47_failed_tracks","__v51_radio_unmatched","__v51_radio_failed_searches","__v51_radio_failed_cycles","__v50_duyster_unmatched","__v203_matcher_upgrade_retried_rules","__v258_matcher_triage"):
        if key in cache.get(name,{}):
            return True
    return False

def mark_miss(item,cache,make_key):
    item["_v270_retry"]=True
    key=make_key(item.get("artist",""),item.get("title",""))
    cache.setdefault("__v270_attempted_misses",{})[key]=True

def clear_miss(cache,key):
    cache.get("__v270_attempted_misses",{}).pop(key,None)

def label_retries(queue,cache,make_key):
    for item in queue:
        if isinstance(item,dict) and historical_miss(item,cache,make_key):
            item["_v270_retry"]=True

def prioritize(candidates, ready, processed, source):
    """Stable partition within the chosen station, no mutation or extra search."""
    relevant=[(i,x) for i,x in candidates if str(x.get("source") or "vuurland").strip()==source and id(x) not in processed and ready(x)]
    return sorted(relevant,key=lambda p: bool(p[1].get("_v270_retry")))
