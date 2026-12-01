"""Pure candidate ranking and replay capture. No network or playlist writes."""
import copy

def rank_candidates(candidates):
    return sorted(candidates, key=lambda c: (c[0],c[1],c[2],c[3],c[4]), reverse=True)

def ambiguous(best, second, hard_alternative_versions, core_identity):
    same_recording = bool(best[6] and second[6] and best[6] == second[6])
    same_core_variant_family = (
        best[10] == second[10]
        and best[10] in hard_alternative_versions
        and core_identity(best[7]) == core_identity(second[7])
    )
    return (not same_recording and not same_core_variant_family
            and best[5] != second[5] and best[0] == second[0]
            and best[1] == second[1] and best[2] == second[2]
            and abs(best[3]-second[3]) < 0.015 and best[3] < 2.40)

def snapshot_candidates(items):
    # Keep only catalog metadata used by validation, never tokens or URLs.
    fields = ("id","uri","name","duration_ms","explicit","is_playable","restrictions",
              "external_ids","popularity","type","is_local","linked_from","available_markets")
    rows=[]
    for item in items[:10]:
        if not isinstance(item,dict):
            continue
        row={k:copy.deepcopy(item[k]) for k in fields if k in item}
        row["artists"]=[{k:a[k] for k in ("id","name","uri","type") if k in a}
                        for a in item.get("artists",[]) if isinstance(a,dict)]
        album=item.get("album") or {}
        row["album"]={k:copy.deepcopy(album[k]) for k in ("id","name","album_type","release_date","artists","total_tracks") if k in album}
        rows.append(row)
    return rows

def replay_cases(cache):
    # Actual observed misses, not invented expected matches.
    rows=cache.get("__v269_replay",{})
    if not isinstance(rows,dict):
        return []
    return [v for v in rows.values() if isinstance(v,dict) and
            isinstance(v.get("artist"),str) and isinstance(v.get("title"),str)
            and isinstance(v.get("items"),list) and v.get("items")][:300]

def capture(cache,artist,title,state,matched,attempt,source):
    from v263_matcher_core import identity
    key=identity(artist)+"|"+identity(title)
    rows=cache.setdefault("__v269_replay",{})
    if matched:
        rows.pop(key,None)
    elif state.get("request_kind")=="search" and state.get("replay_items") and key.strip("|"):
        rows.pop(key,None)
        rows[key]={"artist":artist,"title":title,"attempt":attempt,"source":source,
                   "items":state["replay_items"],"query":state.get("replay_query",""),
                   "expected":"unconfirmed"}
        while len(rows)>300:
            del rows[next(iter(rows))]
