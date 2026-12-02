"""Evidence-based search planning. Learned spelling is a query hint, never permission."""
import re
from v263_matcher_core import identity
from v272_general_recovery import connector_title, punctuation_artist
from v269_candidate_pipeline import snapshot_candidates

def learn(cache,artist,title,selected,reason):
    if not isinstance(selected,dict) or reason not in {"exact title","structural title","exact core title"}: return
    credits=selected.get("artists",[])
    if len(credits)!=1: return
    c=credits[0]; name=str(c.get("name","")); aid=str(c.get("id",""))
    if not re.fullmatch(r"[A-Za-z0-9]{22}",aid): return
    if not (identity(artist)==identity(name) or punctuation_artist(artist,name)): return
    if not (identity(title)==identity(selected.get("name","")) or connector_title(title,selected.get("name",""))): return
    k=identity(artist)
    if not k: return
    ledger=cache.setdefault("__v273_spelling",{})
    if k not in ledger and len(ledger)>=4000: return
    row=ledger.setdefault(k,{"id":aid,"name":name,"songs":[]})
    if row["id"]!=aid or row["name"]!=name:
        row["conflict"]=True; return
    song=identity(title)
    if song not in row["songs"] and len(row["songs"])<3: row["songs"].append(song)

def learned(cache,artist):
    row=cache.get("__v273_spelling",{}).get(identity(artist),{})
    if not row.get("conflict") and len(row.get("songs",[]))>=2: return row.get("name")
    return None

def plan(cache,artist,title,state,attempt):
    if re.search(r"\b(?:feat|featuring|ft|with|live|remix|mix|edit|demo|acoustic|version|session|instrumental)\b",artist+" "+title,re.I) or " / " in artist or ";" in artist: return None
    a=learned(cache,artist) or artist
    if not a or not title: return None
    if attempt==0 and a==artist: return None
    a=a.replace('"',' '); t=title.replace('"',' ')
    options=[f'{a} {t}',f'artist:"{a}" {t}',f'track:"{t}" {a}']
    # Unquoted connector-neutral search only; acceptance remains separate.
    neutral=re.sub(r"\s+(?:&|and)\s+"," ",t,flags=re.I)
    if neutral!=t: options.insert(0,f'{a} {neutral}')
    seen=set(state.get("queries",[]))|set(state.get("v272_queries",[]))
    return next((q for q in options if q not in seen),None)

def classify(artist,title,items,rejections,matched):
    if matched: return "matched"
    if not items: return "no_search_results"
    reasons={r.get("reason") for r in rejections if isinstance(r,dict)}
    exact=[]
    for item in items:
        names=[a.get("name","") for a in item.get("artists",[]) if isinstance(a,dict)]
        if len(names)==1 and (identity(artist)==identity(names[0]) or punctuation_artist(artist,names[0])) and (identity(title)==identity(item.get("name")) or connector_title(title,item.get("name"))):
            exact.append(item)
    if exact:
        if all(x.get("is_playable") is False or (x.get("restrictions") or {}).get("reason")=="market" for x in exact): return "observed_exact_candidates_market_blocked"
        return "identity_candidate_needs_guard_review"
    if "market_unplayable" in reasons or "market_restricted" in reasons: return "some_candidates_market_blocked"
    return "no_confirmed_identity_in_results"

def record(cache,artist,title,state,matched,attempt,source):
    items=state.get("replay_items",[])
    category=classify(artist,title,items,state.get("rejections",[]),matched)
    counts=cache.setdefault("__v273_diagnostics",{})
    row=counts.setdefault(str(source),{})
    row[category]=row.get(category,0)+1
    # Keep successful exact cases as regression evidence, alongside misses.
    if matched and state.get("request_kind")=="search" and state.get("reason")=="exact title":
        selected=state.get("selected")
        if not isinstance(selected,dict): return category
        if not any(x.get("uri")==selected.get("uri") for x in items): return category
        if not (identity(title)==identity(selected.get("name")) and len(selected.get("artists",[]))==1 and identity(artist)==identity(selected["artists"][0].get("name"))): return category
        rows=cache.setdefault("__v273_positive_replay",{})
        k=identity(artist)+"|"+identity(title)
        rows.pop(k,None)
        rows[k]={"artist":artist,"title":title,"attempt":attempt,"items":snapshot_candidates(items),"expected_uri":selected.get("uri"),"query":state.get("replay_query","")}
        while len(rows)>100: del rows[next(iter(rows))]
    return category
