"""V298: owner-requested full one-time Vol 3/4 dedupe import.

Only read Spotify; one page per existing slot. Preserve every historical
URI, title key and ISRC, including tracks the owner has removed.
"""
import v274_playlist_source as v274
from v296_owner_volume4 import VOLUME4

STATE = "__v298_full_vol3_vol4_inventory"

def prepare(cache, request, make_keys, save):
    mapping = cache.setdefault("__vuurland_volume_playlists", {})
    for number,pid in (("3",v274.VOLUME3),("4",VOLUME4)):
        if mapping.get(number) not in (None,pid):
            raise RuntimeError(f"v298: conflicting volume {number} ID; no writes")
        mapping[number]=pid
    stage=cache.setdefault(STATE,{"phase":3,"offset":0,"totals":{}})
    if stage.get("complete"):
        return True
    phase=stage["phase"]
    offset=stage["offset"]
    pid=mapping[str(phase)]
    # Owner explicitly requested an incremental resume rather than another
    # complete reread. Reuse only the durable v296 append-only checkpoint,
    # whose prefix was already covered by the backed-up dedupe inventory.
    # Require consistent playlist identity, totals and nonempty dedupe data.
    prior=cache.get("__v296_owner_vol4_handoff") or {}
    checkpoint=prior.get("offset")
    if (phase==3 and not stage.get("v304_checkpoint_checked")
            and prior.get("phase")==3
            and type(checkpoint) is int
            and type(stage.get("total")) is int
            and stage["total"]==prior.get("total")
            and 9352<=checkpoint<=stage["total"]
            and cache.get("__vuurland_active_volume")==3
            and cache.get("__vuurland_active_playlist_id")==pid
            and type(cache.get("__vuurland_active_playlist_count")) is int
            and cache["__vuurland_active_playlist_count"]>=9352
            and len(cache.get("__playlist_uris",[]))>=9352
            and cache.get("__playlist_keys")):
        stage["v304_checkpoint_checked"]=True
        if checkpoint>offset:
            print(f"v304: bestaande Vol 3 dedupe-checkpoint hergebruikt: {offset} -> {checkpoint}.")
            offset=checkpoint
    rows,total=v274.page(request,pid,offset)
    if "total" in stage and stage["total"]!=total:
        stage["offset"]=0
        stage.pop("total",None)
        save(cache)
        print(f"v298: Volume {phase} changed during scan; restart from zero.")
        return False
    if offset>total or offset+len(rows)>total:
        raise RuntimeError("v298: inconsistent playlist pagination; no writes")
    stage["total"]=total
    uris=set(cache.get("__playlist_uris",[]))
    keys=set(cache.get("__playlist_keys",[]))
    codes=set(cache.get("__playlist_isrcs",[]))
    uri_codes=cache.setdefault("__spotify_uri_isrc",{})
    for entry in rows:
        t=v274.track(entry)
        if not t:
            continue
        uri=t["uri"]
        uris.add(uri)
        keys.update(make_keys(t))
        code=str((t.get("external_ids") or {}).get("isrc") or "").strip().upper()
        if code:
            codes.add(code)
            uri_codes[uri]=code
    cache["__playlist_uris"]=sorted(uris)
    cache["__playlist_keys"]=sorted(keys)
    cache["__playlist_isrcs"]=sorted(codes)
    stage["offset"]=offset+len(rows)
    print(f"v298: volledige dedupe-inventaris Volume {phase}: {stage['offset']}/{total}")
    if stage["offset"]>=total:
        stage["totals"][str(phase)]=total
        if phase==3:
            stage.update({"phase":4,"offset":0})
            stage.pop("total",None)
        else:
            stage["complete"]=True
            # Explicit owner handoff; do not roll back a later volume.
            if int(cache.get("__vuurland_active_volume",1) or 1)<=4:
                cache["__vuurland_active_volume"]=4
                cache["__vuurland_active_playlist_id"]=VOLUME4
                cache["__vuurland_active_playlist_count"]=total
                cache.pop("__v177_playlist_delta",None)
                cache.pop("__v164_playlist_count_checked_at",None)
            print(f"v298: volumes 3/4 volledig gelezen; historische dedupe behouden: {len(uris)} URI's.")
    save(cache)
    return bool(stage.get("complete"))
