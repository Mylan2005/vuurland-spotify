"""V295: exhaustive observed-miss audit, one existing Spotify slot at a time.
No playlist writes, no extra Search calls, no direct cached-URI approval.
A miss means no safe match in the searches, not absence from Spotify.
"""
import re
from v263_matcher_core import identity

AUDIT = "__v295_catalog_audit"
EVERY = 10
MAX_ATTEMPTS = 3

def evidence_key(a,t):
    return identity(a)+"|"+identity(t)

def register(cache, queue, make_key):
    if AUDIT in cache:
        return cache[AUDIT]
    rows = {}
    def add(item, archived=False):
        if not isinstance(item,dict):
            return
        a,t = item.get("artist"),item.get("title")
        if not isinstance(a,str) or not isinstance(t,str) or not a.strip() or not t.strip():
            return
        k = make_key(a,t)
        row = rows.setdefault(k, {"artist":a,"title":t,"source":item.get("source") or "duyster",
                                  "attempts":0,"status":"pending","state":{}})
        if archived:
            row["archived"]=True
    for name in ("__v51_radio_unmatched","__v47_failed_tracks","__v50_duyster_unmatched"):
        for item in cache.get(name,{}).values():
            add(item,True)
    for item in queue:
        if isinstance(item,dict) and (item.get("_v34_search_variant") or item.get("_v270_retry")):
            add(item)
    cache[AUDIT]={"rows":rows,"slots":0}
    return cache[AUDIT]

def choose(ledger):
    rows=ledger.get("rows",{})
    pending=[(k,v) for k,v in rows.items() if v.get("status")=="pending"]
    if not pending:
        return None
    ledger["slots"]=int(ledger.get("slots",0))+1
    if ledger["slots"] % EVERY:
        return None
    # First pass across the whole corpus before second and third passes.
    return min(pending,key=lambda kv: (int(kv[1].get("attempts",0)), kv[0]))

def finish(row,uri,state):
    row["attempts"]=int(row.get("attempts",0))+1
    row["reason"]=state.get("reason","no_safe_match")
    row["state"]={"queries":list(state.get("queries",[]))[-6:],
                  "request_kind":state.get("request_kind","search"),
                  "v272_queries":list(state.get("v272_queries",[]))[-16:]}
    row["candidates"]=[{"id":x.get("id"),"name":x.get("name"),
                        "artists":[a.get("name","") for a in x.get("artists",[])],
                        "playable":x.get("is_playable"),
                        "album":(x.get("album") or {}).get("name")}
                       for x in state.get("replay_items",[])[:5]]
    if uri:
        item=state.get("selected") or {}
        row["status"]="safe_match"
        row["uri"]=uri
        row["album"]=(item.get("album") or {}).get("name")
        row["catalog_title"]=item.get("name")
        row["catalog_artists"]=[a.get("name") for a in item.get("artists",[])]
    elif row["attempts"]>=MAX_ATTEMPTS:
        row["status"]="no_safe_match"

def counts(ledger):
    from collections import Counter
    return dict(Counter(x.get("status") for x in ledger.get("rows",{}).values()))

def verified_retry(cache,key):
    row=cache.get(AUDIT,{}).get("rows",{}).get(key,{})
    return row.get("status")=="safe_match" and bool(row.get("archived"))

def album_query(cache,artist,title,state,attempt):
    """Album evidence is search-only; all regular candidate guards remain."""
    if attempt<1:
        return None
    a,t=identity(artist),identity(title)
    def q(v):return '"'+str(v).replace('"',' ').strip()+'"'
    options=[]
    published={
        ("calexicoironwine","sixteenmaybeless"):("Calexico","16, Maybe Less","In The Reins"),
        ("redhousepainters","allmixedup"):("Red House Painters","All Mixed Up","Songs For A Blue Guitar"),
        ("visionsoftrees","sometimesitkills"):("Visions of Trees","Sometimes It Kills","Sometimes It Kills"),
        ("upcdownc","ourflowers"):("Upcdownc","Our Flowers","Less for Murder: 20 Years of Upcdownc"),
        ("joyzipper","ifimright"):("Joy Zipper","If I'm Right","The Stereo and God"),
    }
    if (a,t) in published:
        name,song,album=published[a,t]
        options.append(f'artist:{q(name)} track:{q(song)} album:{q(album)}')
    replay=cache.get("__v269_replay",{}).get(evidence_key(artist,title),{})
    for item in replay.get("items",[]):
        credits=[x.get("name","") for x in item.get("artists",[])]
        album=(item.get("album") or {}).get("name")
        if not credits or not album or identity(item.get("name"))!=t:
            continue
        if a not in {identity(credits[0]) if len(credits)==1 else "",identity(" ".join(credits))}:
            continue
        if item.get("is_playable") is False or (item.get("restrictions") or {}).get("reason")=="market":
            continue
        options.append(f'artist:{q(credits[0])} track:{q(item["name"])} album:{q(album)}')
    seen=set(state.get("queries",[]))
    return next((x for x in options if x not in seen),None)

def lookup(row, state, matcher):
    """Use exactly one production matcher invocation within the reserved slot."""
    return matcher(row["artist"],row["title"],
                   search_variant=int(row.get("attempts",0)),matcher_state=state)
