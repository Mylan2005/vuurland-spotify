"""V274: resumable owner-playlist inventory, direct URI queue, recent Duyster."""
import re
import time
import json
from pathlib import Path

VOLUME3="6jN0iXwqaI1xvJmuuQ3Ocj"
PERSONAL="1rsnoOydiRqByY17iQRxUV"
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
    """Audit every volume once, then retain hourly tail polling."""
    now=time.time() if now is None else now
    if cache.get(AUDIT_KEY, {}).get("result") is None:
        return _personal_audit_page(cache, queue, request, now)
    state=cache.setdefault("__v274_personal",{"offset":0,"next_at":0})
    if now<state["next_at"]: return 0
    rows,total=page(request,PERSONAL,state["offset"])
    if total<state["offset"]:
        state["offset"]=0; state["next_at"]=now+3600; return 0
    known=set(cache.get("__playlist_uris",[]))
    codes=set(cache.get("__playlist_isrcs",[]))
    queued={x.get("_v274_uri") for x in queue}
    n=0
    for entry in rows:
        t=track(entry)
        if not t or t.get("is_playable") is False or (t.get("restrictions") or {}).get("reason")=="market": continue
        uri=t["uri"]; code=str((t.get("external_ids") or {}).get("isrc") or "").upper()
        artists=[x.get("name","") for x in t.get("artists",[]) if x.get("name")]
        title=t.get("name","")
        if not artists or not title or uri in known or uri in queued or (code and code in codes): continue
        queue.append({"source":SOURCE,"artist":artists[0],"title":title,"_v274_uri":uri,"_v274_isrc":code})
        queued.add(uri); n+=1
    state["offset"]+=len(rows)
    state["next_at"]=now+3600
    if state["offset"]>=total:
        state["offset"]=max(0,total-50)
        state["next_at"]=now+3600
    return n

def direct_uri(item):
    uri=item.get("_v274_uri","")
    return uri if item.get("source")==SOURCE and re.fullmatch(r"spotify:track:[A-Za-z0-9]{22}",uri) else None

def enqueue_recent(cache,queue,seen,*,data_dir,key_func,allowed,in_playlist):
    if not cache.get("__v274_vol3_complete"): return None
    path=Path(__file__).resolve().parent / "duyster_recent_episodes.json"
    if not path.exists(): return None
    episodes=json.loads(path.read_text(encoding="utf-8"))
    done=set(cache.get("__v274_recent_done",[]))
    queued={key_func(x.get("artist",""),x.get("title","")) for x in queue}
    known=set(cache.get("__playlist_keys",[]))
    added = 0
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
            added += 1
    return added


def personal_due(cache,now=None):
    now=time.time() if now is None else now
    a = cache.get(AUDIT_KEY, {})
    if a.get("result") is None:
        return now >= a.get("next_at", 0)
    return now>=cache.get("__v274_personal",{}).get("next_at",0)

# V276: one resumable, live comparison against ALL THREE actual playlists.
# Retain historical dedupe and do not write to Spotify here.
AUDIT_KEY = "__v276_personal_audit"
AUDIT_INTERVAL = 120
AUDIT_ORDER = ("1", "2", "3", "personal")

def _audit_code(t):
    return str((t.get("external_ids") or {}).get("isrc") or "").strip().upper()

def audit_summary(cache):
    a = cache.get(AUDIT_KEY, {})
    if a.get("result") is not None:
        return {"status": "voltooid", **a["result"]}
    phase = a.get("phase", 0)
    return {"status": "bezig" if a else "wachten",
            "playlist": AUDIT_ORDER[phase], "ingelezen": a.get("offset", 0),
            "totaal": a.get("total"), "volumes_klaar": AUDIT_ORDER[:phase]}

def _personal_audit_page(cache, queue, request, now):
    a = cache.setdefault(AUDIT_KEY, {"phase": 0, "offset": 0, "next_at": 0, "volumes": {}, "personal": []})
    if now < a["next_at"]:
        return 0
    phase = a["phase"]
    label = AUDIT_ORDER[phase]
    mapping = cache.get("__vuurland_volume_playlists", {})
    ids = {"1": mapping.get("1") or "555lFTvdRswe9ukybmOM8T",
           "2": mapping.get("2"), "3": VOLUME3, "personal": PERSONAL}
    if not ids["2"] or len(set(ids.values())) != 4:
        print("V276 audit: volume-ID ontbreekt of conflicteert; geen vergelijking of toevoeging.")
        a["next_at"] = now + 3600
        return 0
    offset = a["offset"]
    rows, total = page(request, ids[label], offset)
    prior = a.get("total")
    # Restart on shrink; restart source on any size change. Appended target
    # tracks can be read in following pages without restarting the whole scan.
    if prior is not None and (total < prior or (label == "personal" and total != prior)):
        a["offset"] = 0
        a.pop("total", None)
        if label == "personal":
            a["personal"] = []
        else:
            a["volumes"].pop(label, None)
        a["next_at"] = now + AUDIT_INTERVAL
        return 0
    a["total"] = total
    if label == "personal":
        for entry in rows:
            t = track(entry)
            if not t:
                a["personal"].append({"unavailable": True})
                continue
            artists = [x.get("name", "") for x in t.get("artists", []) if x.get("name")]
            title = t.get("name", "")
            a["personal"].append({
                "uri": t["uri"], "isrc": _audit_code(t),
                "artist": artists[0] if artists else "", "title": title,
                "unavailable": not artists or not title or t.get("is_playable") is False
                  or (t.get("restrictions") or {}).get("reason") == "market",
            })
    else:
        v = a["volumes"].setdefault(label, {"tracks": {}, "rows": 0})
        for entry in rows:
            t = track(entry)
            if t:
                v["tracks"][t["uri"]] = _audit_code(t)
        v["rows"] += len(rows)
        v["total"] = total
    a["offset"] = offset + len(rows)
    a["next_at"] = now + AUDIT_INTERVAL
    print(f"V276 personal audit {label}: {a['offset']}/{total}")
    if a["offset"] < total:
        return 0
    if label != "personal":
        a["phase"] += 1
        a["offset"] = 0
        a.pop("total", None)
        return 0
    # Compare each source entry separately against exact URI and recording ISRC.
    maps = {k: v["tracks"] for k, v in a["volumes"].items()}
    codes = {k: set(m.values()) - {""} for k, m in maps.items()}
    known = set(cache.get("__playlist_uris", []))
    known_codes = set(cache.get("__playlist_isrcs", []))
    # Never erase historical protection, even if a song was deliberately removed.
    live_uris = set().union(*(set(m) for m in maps.values()))
    live_codes = set().union(*codes.values())
    cache["__playlist_uris"] = sorted(known | live_uris)
    cache["__playlist_isrcs"] = sorted(known_codes | live_codes)
    queued = {x.get("_v274_uri") for x in queue}
    queued_codes = {x.get("_v274_isrc") for x in queue} - {"", None}
    result = {"source_rows": len(a["personal"]), "exact": 0, "same_recording": 0,
              "unavailable": 0, "missing": [], "cache_only": [], "queued_new": 0,
              "volume_matches": {k: 0 for k in maps},
              "volume_rows": {k: v["rows"] for k, v in a["volumes"].items()},
              "volume_unique_uris": {k: len(m) for k, m in maps.items()},
              "finished_at": int(now)}
    for t in a["personal"]:
        uri, code = t.get("uri"), t.get("isrc")
        exact = [k for k, m in maps.items() if uri in m]
        equivalent = [k for k, c in codes.items() if code and code in c]
        for k in set(exact + equivalent):
            result["volume_matches"][k] += 1
        if exact:
            result["exact"] += 1
        elif equivalent:
            result["same_recording"] += 1
        elif t.get("unavailable"):
            result["unavailable"] += 1
        elif uri in known or (code and code in known_codes):
            # Could be a newer addition during the audit, or old dedupe history.
            result["cache_only"].append(t)
        else:
            result["missing"].append(t)
            if uri not in queued and (not code or code not in queued_codes):
                queue.append({"source": SOURCE, "artist": t["artist"], "title": t["title"],
                              "_v274_uri": uri, "_v274_isrc": code})
                queued.add(uri)
                if code:
                    queued_codes.add(code)
                result["queued_new"] += 1
    # Compact persisted result; discard the temporary inventories.
    a.clear()
    a["result"] = result
    cache["__v274_personal"] = {"offset": max(0, total - PAGE), "next_at": now + 3600}
    print(f"V276 personal audit voltooid: {result['source_rows']} bronregels, "
          f"{result['exact']} exact, {result['same_recording']} ISRC, "
          f"{len(result['missing'])} ontbrekend, {len(result['cache_only'])} cache-only, "
          f"{result['queued_new']} nieuw in queue.")
    return result["queued_new"]
