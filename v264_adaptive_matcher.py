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


# V325: online selection of retrieval strategies, within the existing retry
# slot. Store only fixed-vocabulary aggregate counters, not catalog results,
# track identities, queries, external data or new candidate snapshots.
LEARNING = "__v325_query_learning"
_LEARN_STRATEGIES = ("fields","title_filter","artist_filter","quoted","plain","title_first","diacritics","title_only")
_LEARN_SHAPES = ("plain","long","punctuation","diacritics")
_LEARN_REASONS = ("empty","artist_only","title_only","other")
_PROTECTED = re.compile(r"\b(?:feat|featuring|ft|with|live|remix|mix|edit|demo|acoustic|version|session|instrumental|remaster\w*|cover|tribute|medley|alternate)\b",re.I)

def _learn_query_key(query):
    value = " ".join(str(query or "").casefold().split())
    fields = re.findall(r'(?:artist|track):"[^"]+"',value)
    if len(fields)==2 and not re.sub(r'(?:artist|track):"[^"]+"',"",value).strip():
        return " ".join(sorted(fields))
    return value

def _learn_bucket(artist,title,state):
    import unicodedata
    def accentless(v):
        return "".join(c for c in unicodedata.normalize("NFD",v) if not unicodedata.combining(c))
    shape = ("diacritics" if accentless(artist+" "+title)!=artist+" "+title else
             "long" if len(title.split())>=6 else
             "punctuation" if re.search(r"[/&:;,.()\[\]–—'’]",artist+" "+title) else "plain")
    hints = [h for h in state.get("hints",[]) if isinstance(h,dict)]
    cause = ("empty" if state.get("reason") in ("no_results","geen_resultaten") else
             "artist_only" if any(h.get("artist_hit") and not h.get("title_hit") for h in hints) else
             "title_only" if any(h.get("title_hit") and not h.get("artist_hit") for h in hints) else "other")
    return shape+"|"+cause

def _learn_options(artist,title):
    import unicodedata
    a,t = (" ".join(str(v).replace('"'," ").split()) for v in (artist,title))
    if len(identity(a))<3 or len(identity(t))<4:
        return {}
    options = {
        "fields":f'artist:"{a}" track:"{t}"',
        "title_filter":f'track:"{t}" {a}',
        "artist_filter":f'artist:"{a}" {t}',
        "quoted":f'"{t}" "{a}"',
        "plain":f'{a} {t}',
        "title_first":f'{t} {a}',
    }
    # Search-only accent variant: all words and all numeric groups retained.
    fold=lambda v:"".join(c for c in unicodedata.normalize("NFD",v) if not unicodedata.combining(c))
    if (fold(a),fold(t))!=(a,t):
        options["diacritics"]=f'artist:"{fold(a)}" track:"{fold(t)}"'
    if len(identity(t))>=12:
        options["title_only"]=f'track:"{t}"'
    return options

def _learn_stats(cache,bucket,strategy):
    row=cache.get(LEARNING,{}).get(bucket,{}).get(strategy,{})
    try:
        n=max(0,min(100,int(row.get("tries",0))))
        h=max(0,min(n,int(row.get("hits",0))))
        return n,h
    except (AttributeError,TypeError,ValueError,OverflowError):
        return 0,0

def learned_retry_query(cache,state,artist,title,default,attempt,protected=False):
    """Choose one untried generic retrieval query using local aggregate feedback.

    Never override first searches, catalog locators, edition/guest-specific
    strategies or an already specialized query. Full identity validation is
    independent of this planner. No network calls.
    """
    state.pop("v325_plan",None)
    artist,title=str(artist),str(title)
    if attempt<1 or protected or _PROTECTED.search(artist+" "+title):
        return None
    options=_learn_options(artist,title)
    # A query not generated by these generic forms came from a specialized
    # planner; preserve it rather than loosen a known release or artist hint.
    if _learn_query_key(default) not in {_learn_query_key(v) for v in options.values()}:
        return None
    history=state.get("v272_queries")
    if not isinstance(history,list):
        history=[] if state.get("request_kind")=="locator" else state.get("queries",[])
    used={_learn_query_key(q) for q in history}
    available={k:v for k,v in options.items() if _learn_query_key(v) not in used}
    if not available:
        return None
    bucket=_learn_bucket(artist,title,state)
    reason=bucket.split("|")[1]
    priorities = {
        "empty":("plain","title_first","quoted","diacritics"),
        "artist_only":("title_filter","fields","quoted"),
        "title_only":("artist_filter","fields","quoted"),
        "other":("fields","title_filter","artist_filter"),
    }[reason]
    prior={k:len(priorities)-i for i,k in enumerate(priorities)}
    stats={k:_learn_stats(cache,bucket,k) for k in available}
    total=sum(_learn_stats(cache,bucket,k)[0] for k in _LEARN_STRATEGIES)
    # Bounded deterministic exploration: never permanently suppress an
    # alternative after a few unlucky results. Otherwise prefer observed
    # success with a conservative prior, rather than resetting every round.
    if total%5==0:
        choice=min(available,key=lambda k:(stats[k][0],-prior.get(k,0),k))
    else:
        choice=max(available,key=lambda k:((stats[k][1]+1)/(stats[k][0]+2),
                                           prior.get(k,0),-stats[k][0],k))
    state["v325_plan"]=[bucket,choice]
    return available[choice]

def learn_query_outcome(cache,state,matched,http_calls):
    """Count only a completed single Search, not errors, waits or locators."""
    planned=state.pop("v325_plan",None)
    if (not isinstance(planned,(list,tuple)) or len(planned)!=2
            or http_calls!=1 or state.get("request_kind")!="search"):
        return
    bucket,strategy=planned
    if (bucket not in {a+"|"+b for a in _LEARN_SHAPES for b in _LEARN_REASONS}
            or strategy not in _LEARN_STRATEGIES):
        return
    n,h=_learn_stats(cache,bucket,strategy)
    # Decay old evidence rather than letting outdated behavior dominate
    # forever. Fixed number of rows regardless of songs or source count.
    if n>=80:
        n,h=n//2,h//2
    row=cache.setdefault(LEARNING,{}).setdefault(bucket,{})
    row[strategy]={"tries":n+1,"hits":h+int(bool(matched))}
