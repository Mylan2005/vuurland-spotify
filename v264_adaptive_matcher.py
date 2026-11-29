"""V264: bounded, non-authorizing search memory and matcher metrics."""
import re
import time
from collections import Counter
from v263_matcher_core import identity, version_parts, equivalent_title

ID = re.compile(r"^[A-Za-z0-9]{22}$")
def quote(s):
    return '"' + str(s or "").replace('"', ' ').strip() + '"'

def primary(artist):
    return re.split(r"\s+(?:feat\.?|ft\.?|featuring|mit)\s+", str(artist), maxsplit=1, flags=re.I)[0]

def title_key(s):
    s = str(s or "").casefold()
    numbers = {"i":"1","ii":"2","iii":"3","iv":"4","v":"5","vi":"6","vii":"7","viii":"8","ix":"9","x":"10"}
    s = re.sub(r"\b(?:pt\.?|part)\s+(i{1,3}|iv|vi{0,3}|ix|x|\d+)\b", lambda m:"part "+numbers.get(m[1],m[1]), s)
    return identity(s)

def title_equal(a,b):
    return bool(identity(a) and (equivalent_title(a,b) or title_key(a)==title_key(b)))

def remember_candidates(state, items, artist, title, query):
    # Full track payloads are not persisted: old results cannot bypass market
    # or current candidate validation. Keep only bounded search hints.
    hints=[]
    for x in items[:10]:
        if not isinstance(x,dict):
            continue
        credits=[a for a in x.get("artists",[]) if isinstance(a,dict)]
        name=str(x.get("name") or "")[:300]
        p=primary(artist)
        a_hit=any(identity(a.get("name"))==identity(p) for a in credits)
        t_hit=title_equal(version_parts(title)[0],version_parts(name)[0])
        if a_hit or t_hit:
            hints.append({"title":name,"artists":[str(a.get("name") or "")[:160] for a in credits[:8]],
                          "id":str(x.get("id") or ""), "artist_hit":a_hit,"title_hit":t_hit,
                          "playable":x.get("is_playable") is not False and (x.get("restrictions") or {}).get("reason")!="market"})
    state["hints"]=hints[:8]
    queries=state.setdefault("queries",[])
    if query not in queries:
        queries.append(query)
    state["queries"]=queries[-3:]
    state["at"]=int(time.time())

def adaptive_query(state, artist, title, default, attempt):
    if attempt<1 or not isinstance(state,dict):
        return default
    a=primary(artist)
    t=version_parts(title)[0]
    hints=state.get("hints",[])
    choices=[]
    # Search only from source identity or same-artist candidates.
    for h in hints:
        if h.get("artist_hit") and h.get("title_hit") and h.get("playable"):
            choices.append(f'{quote(a)} {quote(h["title"])}')
    if any(h.get("artist_hit") and not h.get("title_hit") for h in hints):
        choices.append(f'artist:{quote(a)} {quote(t)}')
    if any(h.get("title_hit") and not h.get("artist_hit") for h in hints):
        choices.append(f'{quote(t)} {quote(a)}')
    choices.extend([default, f'artist:{quote(a)} track:{quote(t)}', f'{quote(a)} {t}',f'{t} {a}'])
    return next((q for q in choices if q and q not in state.get("queries",[])),default)

def learn_id(cache, artist, title, track):
    if not isinstance(track,dict):
        return
    credits=track.get("artists",[])
    if len(credits)!=1 or not title_equal(title,track.get("name")):
        return
    credit=credits[0]
    if not ID.fullmatch(str(credit.get("id",""))) or identity(artist)!=identity(credit.get("name")):
        return
    ledger=cache.setdefault("__v264_artist_ids",{})
    key=identity(artist)
    if key not in ledger and len(ledger)>=4000:
        return
    row=ledger.setdefault(key,{"id":credit["id"],"name":credit["name"],"songs":[]})
    if row["id"]!=credit["id"]:
        row["conflict"]=True
        return
    song=identity(title)
    if song not in row["songs"] and len(row["songs"])<3:
        row["songs"].append(song)

def artist_hint(cache, artist):
    row=cache.get("__v264_artist_ids",{}).get(identity(artist),{})
    return row.get("name") if not row.get("conflict") and len(row.get("songs",[]))>=2 else None

def metrics(cache, source, attempt, matched, reason, request_kind):
    ledger=cache.setdefault("__v264_metrics",{})
    day=time.strftime("%Y-%m-%d",time.gmtime())
    bucket=ledger.setdefault(day,{})
    row=bucket.setdefault(str(source),{})
    for k in ("attempts", "matched" if matched else "missed", "strategy_"+str(attempt), "request_"+request_kind, "reason_"+reason):
        row[k]=row.get(k,0)+1
    if matched:
        k="matched_strategy_"+str(attempt)
        row[k]=row.get(k,0)+1
    for old in sorted(ledger)[:-30]:
        del ledger[old]

def report(cache):
    totals={}
    for day in cache.get("__v264_metrics",{}).values():
        for source,row in day.items():
            totals.setdefault(source,Counter()).update(row)
    return {source:dict(row,match_rate=round(100*row["matched"]/max(1,row["attempts"]),2)) for source,row in totals.items()}
