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


def catalog_number_query(artist,title):
    # Explicit catalogue/part formatting only; never strip a meaningful number.
    raw = str(title or "")
    expanded = re.sub(r"\b(?:pt|vol|no)\.\s*(?=\d)", lambda m: {"pt":"part ", "vol":"volume ", "no":"number "}[m[0].split(".")[0].lower()], raw, flags=re.I)
    if expanded == raw: return None
    a = str(artist).replace('"',' ').strip()
    t = expanded.replace('"',' ').strip()
    return f'artist:"{a}" track:"{t}"' if a and t else None

def observed_retry_relevant(artist,title,entry):
    """Only real misses with concrete, addressable candidate evidence."""
    if not isinstance(entry,dict) or entry.get("artist")!=artist or entry.get("title")!=title:
        return False
    reasons = {x.get("reason") for x in entry.get("rejections",[]) if isinstance(x,dict)}
    return bool(reasons & {"semicolon_credit_mismatch","featured_remix_identity","collaboration_title_mismatch","mandatory_guest_missing","named_variant_mismatch"}) and not bool(reasons & {"market_restricted","market_unplayable"})

def report(cache):
    totals={}
    for day in cache.get("__v268_metrics",{}).values():
        for version,sources in day.items():
            for source,counts in sources.items():
                target=totals.setdefault(version,{}).setdefault(source,{})
                for k,v in counts.items():
                    target[k]=target.get(k,0)+v
    for sources in totals.values():
        for counts in sources.values():
            counts["match_rate"]=round(100*counts.get("matched",0)/max(1,counts.get("attempts",0)),2)
    return totals
