"""Bounded deterministic memory of independent broadcast metadata only.

No Spotify data, IDs, user playlist data or API responses may enter this field.
The existing runtime state writer persists this separately keyed radio ledger.
Only spelling-equivalent search hints are produced; no automatic acceptance.
"""
import time
import v315_radio_spelling as spelling

KEY = "__v316_independent_radio_memory"
MAX_ROWS = 5000
MAX_AGE_DAYS = 90

def update(cache, sources, now=None):
    day = int((time.time() if now is None else now) // 86400)
    active = {s.get("id") for s in sources if isinstance(s, dict)
              and isinstance(s.get("id"),str)}
    rows = {}
    old = cache.get(KEY, [])
    if isinstance(old,list):
        for row in old[:MAX_ROWS]:
            if not isinstance(row,list) or len(row)!=4:
                continue
            a,t,s,d = row
            if (isinstance(a,str) and isinstance(t,str) and isinstance(s,str) and s in active
                    and type(d) is int and 0 <= day-d <= MAX_AGE_DAYS
                    and len(a)<=150 and len(t)<=300 and spelling._identity(a,t)):
                rows[(a,t,s)] = d
    for station in sources:
        if not isinstance(station,dict) or station.get("id") not in active:
            continue
        sid = station["id"]
        for pair in station.get("tracks",[]) or []:
            if not isinstance(pair,(tuple,list)) or len(pair)<2:
                continue
            a,t = pair[:2]
            if not isinstance(a,str) or not isinstance(t,str):
                continue
            a,t = spelling._clean(a),spelling._clean(t)
            if len(a)<=150 and len(t)<=300 and spelling._identity(a,t):
                rows[(a,t,sid)] = day
    # Prefer newest observations, then deterministic ordering. No catalog data.
    ordered = sorted(rows.items(),key=lambda item:(-item[1],item[0]))[:MAX_ROWS]
    cache[KEY] = [[*key,d] for key,d in ordered]
    for (a,t,s),_ in ordered:
        spelling._observe(spelling._INDEX,a,t,s)
    return sum(len(variants)>1 for variants in spelling._INDEX.values())

def query(artist,title,state,attempt,protected=False):
    """For ordinary retries, use independently observed spelling first.

    Otherwise diversify exact full-credit/full-title query forms, without
    changing the source identity or increasing the number of attempts.
    """
    if attempt < 1 or protected:
        return None
    hint = spelling.query(artist,title,state,attempt,protected)
    if hint:
        return hint
    if not spelling._identity(artist,title):
        return None
    a,t = spelling._clean(artist),spelling._clean(title)
    # Quotation is syntax, not identity. Do not interpret embedded filters.
    if any(c in a+t for c in ('"', ':')):
        return None
    seen = {spelling._query_key(q) for q in state.get("queries",[])}
    seen.update(spelling._query_key(q) for q in state.get("v272_queries",[]))
    options = [f'artist:"{a}" track:"{t}"', f'track:"{t}" "{a}"',
               f'"{t}" "{a}"', f'"{a}" "{t}"']
    return next((q for q in options if spelling._query_key(q) not in seen),None)
