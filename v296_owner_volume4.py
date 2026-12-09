"""V296: owner-created volume 4 handoff; bounded, union-only dedupe import."""
import v274_playlist_source as v274

VOLUME4 = "4CY5Yl4Q4VyfKdvjpIKjrr"
STATE = "__v296_owner_vol4_handoff"
# Last independently backed-up count before owner's manual append.
BACKUP_VOL3_COUNT = 9352

def prepare(cache, request, make_keys, save):
    """Return False until appended Vol 3 tail and existing Vol 4 are indexed.

    One page per invocation; never delete historical dedupe keys, create
    playlists, write Spotify, or reorder the queue. Persist progress.
    """
    mapping = cache.setdefault("__vuurland_volume_playlists", {})
    if mapping.get("4") not in (None, VOLUME4):
        raise RuntimeError("v296: conflicting Volume 4 ID; no playlist writes")
    mapping["4"] = VOLUME4
    if mapping.get("3") not in (None, v274.VOLUME3):
        raise RuntimeError("v296: conflicting Volume 3 ID; no playlist writes")
    mapping["3"] = v274.VOLUME3
    stage = cache.get(STATE)
    if stage and stage.get("complete"):
        return True
    if not stage:
        # Owner confirmed manual appends, not reordering. Read from the last
        # backed-up boundary (or earlier if the local counter is lower).
        count = cache.get("__vuurland_active_playlist_count")
        offset = min(BACKUP_VOL3_COUNT,count) if cache.get("__vuurland_active_volume")==3 and type(count) is int and count>=0 else BACKUP_VOL3_COUNT
        stage={"phase":3,"offset":offset}
        cache[STATE]=stage
    phase=stage["phase"]
    pid=v274.VOLUME3 if phase==3 else VOLUME4
    offset=stage["offset"]
    rows,total=v274.page(request,pid,offset)
    if phase==3 and total<10000:
        raise RuntimeError("v296: Volume 3 is not confirmed full; no playlist writes")
    # Restart only the affected tail/page scan if playlist total changes.
    if "total" in stage and stage["total"]!=total:
        stage["offset"]=min(BACKUP_VOL3_COUNT,total) if phase==3 else 0
        stage.pop("total",None)
        save(cache)
        return False
    stage["total"]=total
    uris=set(cache.get("__playlist_uris",[]))
    keys=set(cache.get("__playlist_keys",[]))
    codes=set(cache.get("__playlist_isrcs",[]))
    uri_codes=cache.setdefault("__spotify_uri_isrc",{})
    for entry in rows:
        track=v274.track(entry)
        if not track:
            continue
        uri=track["uri"]
        uris.add(uri)
        keys.update(make_keys(track))
        code=str((track.get("external_ids") or {}).get("isrc") or "").upper()
        if code:
            codes.add(code)
            uri_codes[uri]=code
    cache["__playlist_uris"]=sorted(uris)
    cache["__playlist_keys"]=sorted(keys)
    cache["__playlist_isrcs"]=sorted(codes)
    stage["offset"]=offset+len(rows)
    print(f"v296: Volume {phase} dedupe handoff {stage['offset']}/{total}")
    if stage["offset"]>=total:
        if phase==3:
            stage.clear()
            stage.update({"phase":4,"offset":0})
        else:
            stage["complete"]=True
            cache["__vuurland_active_volume"]=4
            cache["__vuurland_active_playlist_id"]=VOLUME4
            cache["__vuurland_active_playlist_count"]=total
            cache.pop("__v177_playlist_delta",None)
            cache.pop("__v164_playlist_count_checked_at",None)
            print(f"v296: existing Volume 4 activated, {total} tracks; old dedupe preserved.")
    save(cache)
    return bool(stage.get("complete"))
