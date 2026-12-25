"""V295: exhaustive observed-miss audit, one existing Spotify slot at a time.
No playlist writes, no extra Search calls, no direct cached-URI approval.
A miss means no safe match in the searches, not absence from Spotify.
"""
import re
import time
from v263_matcher_core import identity

AUDIT = "__v295_catalog_audit"
EVERY = 10  # Reserve existing slots; never increase the quota or request limit.
MAX_ATTEMPTS = 3
RECHECK_SECONDS = 7 * 86400
MAX_RECHECK_SECONDS = 28 * 86400

def recheck_delay(row):
    return min(MAX_RECHECK_SECONDS, RECHECK_SECONDS * 2 ** min(2, int(row.get('review_cycle', 0) or 0)))

def evidence_key(a,t):
    return identity(a)+"|"+identity(t)

def register(cache, queue, make_key):
    ledger = cache.setdefault(AUDIT, {"rows":{}, "slots":0})
    rows = ledger["rows"]
    observed = set()
    def add(item, archived=False):
        if not isinstance(item,dict):
            return
        a,t = item.get("artist"),item.get("title")
        if not isinstance(a,str) or not isinstance(t,str) or not a.strip() or not t.strip():
            return
        k = make_key(a,t)
        observed.add(k)
        row = rows.setdefault(k, {"artist":a,"title":t,"source":item.get("source") or "duyster",
                                  "attempts":0,"status":"pending","state":{}})
        if archived:
            row["archived"]=True
            if item.get("source"):
                row["source"]=item["source"]
        if item.get("failed_at"):
            row["failed_at"]=max(row.get("failed_at",0),item["failed_at"])
    for name in ("__v51_radio_unmatched","__v47_failed_tracks","__v50_duyster_unmatched"):
        for item in cache.get(name,{}).values():
            add(item,True)
    for item in queue:
        if isinstance(item,dict) and (item.get("_v34_search_variant") or item.get("_v270_retry")):
            add(item)
    # Stale ledger rows must not consume slots once the source failure is gone.
    for key, row in rows.items():
        row["observed"] = key in observed
    return ledger

def reopen_observed(ledger, cache, queue, make_key, allowed, now=None):
    """Continue rechecking observed, eligible misses, with bounded backoff.

    Existing queues and archives are untouched. A completed safe match is not
    reopened unless its confirmed recovery was consumed and a newer archived
    failure is observed. No search happens here.
    """
    now = time.time() if now is None else float(now)
    observed=set()
    for name in ("__v51_radio_unmatched","__v47_failed_tracks","__v50_duyster_unmatched"):
        observed.update(cache.get(name,{}))
    for item in queue:
        if isinstance(item,dict) and (item.get("_v34_search_variant") or item.get("_v270_retry")):
            observed.add(make_key(item.get("artist",""),item.get("title","")))
    reopened=0
    for key,row in ledger.get("rows",{}).items():
        if key not in observed:
            continue
        status = row.get("status")
        if status == "pending":
            if not row.get("v316_recheck") and allowed(key,row):
                row["v316_recheck"]=True
            continue
        if status == "safe_match":
            checked = float(row.get("last_checked_at", 0) or 0)
            if (not checked or row.get("recovery_consumed_at") != checked
                    or float(row.get("failed_at", 0) or 0) <= checked
                    or now < checked + RECHECK_SECONDS):
                continue
        elif status == "no_safe_match":
            # Legacy rows without a next-review time get one new review.
            if row.get("v316_recheck") and now < float(row.get("next_review_at", 0) or 0):
                continue
        else:
            continue
        if not allowed(key,row):
            continue
        row["v316_recheck"]=True
        row["v316_previous_attempts"]=row.get("attempts",0)
        row["review_cycle"]=int(row.get("review_cycle",0) or 0)+1
        row["status"]="pending"
        row["attempts"]=0
        row["state"]={}
        row.pop("next_review_at", None)
        reopened+=1
    return reopened

def choose(ledger, allowed=None):
    rows=ledger.get("rows",{})
    pending=[(k,v) for k,v in rows.items() if v.get("status")=="pending" and v.get("observed",True)]
    if not pending:
        return None
    ledger["slots"]=int(ledger.get("slots",0))+1
    if ledger["slots"] % EVERY:
        return None
    # Two first-pass slots, then one continuation slot. With arrivals at
    # every round neither first evaluations nor follow-up strategies starve.
    # Fall back to the other lane if preferred rows are unavailable.
    from v316_remaster import parts
    from v297_miss_recovery import dec25_retry_relevant
    def continuation(row):
        return bool(row.get("attempts") or row.get("last_checked_at"))
    prefer_continuation = (ledger["slots"] // EVERY) % 3 == 0
    pending.sort(key=lambda kv: (continuation(kv[1]) != prefer_continuation,
                                float(kv[1].get("last_checked_at",0) or 0),
                                int(kv[1].get("attempts",0) or 0),
                                not dec25_retry_relevant(kv[1].get("artist",""),kv[1].get("title","")),
                                not bool(parts(kv[1].get("title",""))),
                                float(kv[1].get("failed_at",0) or 0),kv[0]))
    return next((kv for kv in pending if allowed is None or allowed(*kv)),None)

def finish(row,uri,state,now=None):
    now = time.time() if now is None else float(now)
    row["attempts"]=int(row.get("attempts",0))+1
    row["last_checked_at"]=now
    row["reason"]=state.get("reason","no_safe_match")
    row["state"]={"queries":list(state.get("queries",[]))[-6:],
                  "request_kind":state.get("request_kind","search"),
                  "v272_queries":list(state.get("v272_queries",[]))[-16:]}
    # Do not persist new catalog snapshots, URI identities, albums or artist
    # credits for the recurring audit. The regular matcher validates afresh.
    if uri:
        row["status"]="safe_match"
        row.pop("next_review_at",None)
    elif row["attempts"]>=MAX_ATTEMPTS:
        row["status"]="no_safe_match"
        row["next_review_at"]=now+recheck_delay(row)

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
    # Actual Search history is authoritative, even after catalog locators.
    seen=set(state.get("v272_queries",state.get("queries",[])))
    if (state.get("v295_continuous_audit") and attempt >= 2
            and len(identity(title)) >= 12
            and not re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|instrumental|version|session|remaster\w*)\b", title, re.I)):
        # Title-only is a retrieval rescue, never an identity relaxation.
        # It can surface an exact recording when a radio artist credit is
        # differently indexed; full production artist/title guards still run.
        options.append(f'track:{q(title)}')
    return next((x for x in options if x not in seen),None)

def lookup(row, state, matcher):
    """Use exactly one production matcher invocation within the reserved slot."""
    state["v295_continuous_audit"]=True
    return matcher(row["artist"],row["title"],
                   search_variant=int(row.get("attempts",0)),matcher_state=state)
