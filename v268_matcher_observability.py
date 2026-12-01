"""V268: bounded matcher evidence and query planning, no network or acceptance overrides."""
import re
import time
from v263_matcher_core import identity

VERSION = "268"
ID = re.compile(r"^[A-Za-z0-9]{22}$")
ISRC = re.compile(r"^[A-Z]{2}[A-Z0-9]{3}[0-9]{7}$")

def start(state):
    state["rejections"] = []
    state["strategy"] = "default"

def reject(state, item, reason):
    rows = state.setdefault("rejections", [])
    if len(rows) < 20:
        rows.append({"id": str(item.get("id",""))[:22],
                     "title": str(item.get("name",""))[:180],
                     "artists": [str(a.get("name",""))[:100] for a in item.get("artists",[])[:8]],
                     "reason": reason})

def plan_query(state, preferred, alternatives, attempt, protected=False):
    """Keep specialized version/locator decisions; otherwise prefer untried queries."""
    if protected or attempt == 0:
        state["strategy"] = "specialized" if protected else "initial"
        return preferred
    seen = state.get("queries", [])
    for label, query in [("planned", preferred), *alternatives]:
        if query and query not in seen:
            state["strategy"] = label
            return query
    state["strategy"] = "repeat"
    return preferred

def known_recording_query(cache, artist, title):
    row = cache.get("__v265_recordings", {}).get(identity(artist)+"|"+identity(title), {})
    if not isinstance(row, dict) or row.get("conflict"):
        return None
    code = str(row.get("isrc","")).upper()
    return "isrc:"+code if ISRC.fullmatch(code) else None

def record(cache, source, artist, title, state, matched, attempt):
    # Bounded by days, sources and reason keys, not individual songs.
    ledger = cache.setdefault("__v268_metrics", {})
    day = time.strftime("%Y-%m-%d",time.gmtime())
    row = ledger.setdefault(day, {}).setdefault(VERSION, {}).setdefault(str(source), {})
    reasons = sorted(set(r["reason"] for r in state.get("rejections",[]) if isinstance(r,dict) and "reason" in r))
    for k in ["attempts","matched" if matched else "missed",
              "attempt_"+str(attempt), "strategy_"+state.get("strategy","unknown"),
              "strategy_"+state.get("strategy","unknown")+("_matched" if matched else "_missed"),
              *["rejected_"+x for x in reasons]]:
        row[k] = row.get(k,0)+1
    for old in sorted(ledger)[:-30]:
        del ledger[old]
    if not matched:
        # Store real observed misses for offline replay. Not an approved match.
        misses = cache.setdefault("__v268_replay", {})
        key = identity(artist)+"|"+identity(title)
        if key.strip("|"):
            misses.pop(key,None)
            misses[key] = {"artist":str(artist)[:300],"title":str(title)[:300],
                           "source":str(source),"attempt":attempt,"version":VERSION,
                           "queries":list(state.get("queries",[]))[-6:],
                           "rejections":list(state.get("rejections",[]))[:10]}
        while len(misses)>300:
            del misses[next(iter(misses))]
    else:
        cache.get("__v268_replay",{}).pop(identity(artist)+"|"+identity(title),None)
