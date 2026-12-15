"""V274: resumable owner-playlist inventory, direct URI queue, recent Duyster."""
import re
import time
import json
from pathlib import Path

VOLUME3="6jN0iXwqaI1xvJmuuQ3Ocj"
SOURCE="personal_playlist"
FIRST_PID=838
PAGE=50

def register_volume(cache):
    mapping=cache.setdefault("__vuurland_volume_playlists",{})
    if mapping.get("3") not in (None,VOLUME3):
        raise RuntimeError("Volume 3 ID conflict; no writes")
    mapping["3"]=VOLUME3

def page(request,pid,offset):
    data=request("GET",f"/playlists/{pid}/items",params={"limit":PAGE,"offset":offset})
    rows=data.get("items")
    total=data.get("total")
    if not isinstance(rows,list) or type(total) is not int or total<0 or (not rows and offset<total):
        raise RuntimeError("Invalid source playlist pagination")
    return rows,total

def track(entry):
    t=(entry or {}).get("item") or (entry or {}).get("track")
    if not isinstance(t,dict) or t.get("is_local") or t.get("type","track")!="track": return None
    uri=t.get("uri","")
    if not re.fullmatch(r"spotify:track:[A-Za-z0-9]{22}",uri): return None
    return t

def inventory(cache,request,make_keys,save,now=None):
    """Union only; never erase old duplicate history. One page per slot."""
    register_volume(cache)
    if cache.get("__v274_vol3_complete"): return True
    now=time.time() if now is None else now
    stage=cache.setdefault("__v274_vol3_scan",{"offset":0})
    offset=stage["offset"]
    rows,total=page(request,VOLUME3,offset)
    if "total" in stage and stage["total"]!=total:
        stage.clear(); stage["offset"]=0; save(cache); return False
    stage["total"]=total
    uris=set(cache.get("__playlist_uris",[]))
    keys=set(cache.get("__playlist_keys",[]))
    codes=set(cache.get("__playlist_isrcs",[]))
    mapping=cache.setdefault("__spotify_uri_isrc",{})
    for entry in rows:
        t=track(entry)
        if not t: continue
        uri=t["uri"]; uris.add(uri); keys.update(make_keys(t))
        code=str((t.get("external_ids") or {}).get("isrc") or "").upper()
        if code: codes.add(code); mapping[uri]=code
    cache["__playlist_uris"]=sorted(uris)
    cache["__playlist_keys"]=sorted(keys)
    cache["__playlist_isrcs"]=sorted(codes)
    stage["offset"]=offset+len(rows)
    complete=stage["offset"]>=total
    if complete: cache["__v274_vol3_complete"]=True
    save(cache)
    print(f"Volume 3 inventory: {stage['offset']}/{total}")
    return complete

def retire_old_duyster(queue,cache):
    if not cache.get("__v274_vol3_complete"): return 0
    removed=[x for x in queue if x.get("source")=="duyster" and int(x.get("_v274_pid",0) or 0)<FIRST_PID]
    if removed:
        cache.setdefault("__v274_retired_duyster",[]).extend(removed)
        queue[:]=[x for x in queue if not (x.get("source")=="duyster" and int(x.get("_v274_pid",0) or 0)<FIRST_PID)]
    return len(removed)

def personal_page(cache,queue,request,make_key,now=None):
    """Retired owner playlist: never request or enqueue its tracks."""
    return 0

def direct_uri(item):
    return None

def enqueue_recent(cache,queue,seen,*,data_dir,key_func,allowed,in_playlist):
    if not cache.get("__v274_vol3_complete"): return None
    path=Path(__file__).resolve().parent / "duyster_recent_episodes.json"
    if not path.exists(): return None
    episodes=json.loads(path.read_text(encoding="utf-8"))
    done=set(cache.get("__v274_recent_done",[]))
    queued={key_func(x.get("artist",""),x.get("title","")) for x in queue}
    known=set(cache.get("__playlist_keys",[]))
    added = 0
    newly_enqueued = set()
    for pid,songs in sorted(episodes.items(),key=lambda x:int(x[0])):
        if int(pid)<FIRST_PID: continue
        for artist,title in songs:
            key=key_func(artist,title)
            marker=pid+"|"+key
            if marker in done: continue
            done.add(marker)
            cache["__v274_recent_done"]=sorted(done)
            if key in queued or key in known or in_playlist(artist,title,known) or not allowed(artist,title): continue
            item={"artist":artist,"title":title,"source":"duyster","_v274_pid":int(pid)}
            queue.append(item)
            queued.add(key)
            newly_enqueued.add(key)
            added += 1
    # Owner-requested one-time recheck of these exact source observations.
    # Do not reset the episode cursor, reorder the FIFO, or bypass exclusions.
    requested = {
        ("Bruit ≤", "The Machine Is Burning (Live at Gésu Church, 2021)"),
        ("Ethel Cain", "Punish It"),
        ("Ólafur Arnalds & Nils Frahm", "Time Flies"),
        ("This Is The Kit", "Lamp Post"),
    }
    retried = set(cache.get("__duyster_838_recheck_v1", []))
    for artist, title in episodes.get("838", []):
        if (artist, title) not in requested:
            continue
        key = key_func(artist, title)
        if key in newly_enqueued:
            retried.add(key)
        if key in retried:
            continue
        if key in queued or key in known or key in seen or in_playlist(artist, title, known) or not allowed(artist, title):
            continue
        # Release only this exact source failure, never any positive match or
        # account-wide quota/cooldown. The normal matcher must still validate.
        for name in ("__v50_duyster_unmatched", "__v47_failed_tracks",
                     "__v51_radio_unmatched", "__v51_radio_failed_searches",
                     "__v51_radio_failed_cycles"):
            mapping = cache.get(name)
            if isinstance(mapping, dict):
                record = mapping.get(key)
                if isinstance(record, dict) and record.get("source") not in (None, "duyster"):
                    continue
                mapping.pop(key, None)
        for name in tuple(cache):
            if re.fullmatch(r"__not_found_v\d+__" + re.escape(key), name):
                cache.pop(name, None)
        queue.append({"artist": artist, "title": title, "source": "duyster",
                      "_v274_pid": 838, "_v34_search_variant": 0, "_v270_retry": True})
        queued.add(key)
        retried.add(key)
        added += 1
    if retried:
        cache["__duyster_838_recheck_v1"] = sorted(retried)
    return added


def personal_due(cache,now=None):
    return False

def audit_summary(cache):
    return {"status": "uitgeschakeld"}

def retire_personal_source(cache):
    # Owner explicitly accepts the existing inventory and cancels the rescan.
    cache.pop("__v274_personal", None)
    cache.pop("__v276_personal_audit", None)
    if not cache.get("__v278_vol3_rescan_disabled"):
        cache["__v278_vol3_rescan_disabled"] = True
        cache["__v277_vol3_recopy_refresh"] = True
        cache["__v274_vol3_complete"] = True
        return True
    return False
