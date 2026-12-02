"""V272: bounded evidence-driven retries and structural metadata rules."""
import re
from v263_matcher_core import identity

def non_music(artist,title):
    a=str(artist).strip().casefold()
    t=str(title).strip()
    if a in {"advertising","advertisement","commercial","commercials"}:
        return bool(re.search(r"\b(?:commercial|advertisement|advertising|tv spot|radio spot)\b",t,re.I))
    if a in {"news","news bulletin","news report"}:
        return bool(re.search(r"\b(?:news|bulletin|broadcast|report)\b",t,re.I))
    return False

def numbered_duplicate(artist,title):
    m=re.fullmatch(r"\s*(?:0[1-9]|[1-9]\d)\s+(.+)",str(title))
    if not m: return None
    a=str(artist).strip()
    tail=m[1]
    if not a or not tail.casefold().startswith(a.casefold()+" "): return None
    core=tail[len(a):].strip(" -–—:")
    return core if len(identity(core))>=5 else None

def complete_unseparated_guests(artist,credits):
    m=re.fullmatch(r"(.+?)\s+(?:feat\.?|ft\.?|featuring|with)\s+(.+)",str(artist),re.I)
    if not m or len(credits)<3 or identity(m[1])!=identity(credits[0]): return False
    # Compare complete credit sequence, never guess individual name boundaries.
    wanted=identity(re.sub(r"\s+(?:and|&)\s+"," ",m[2],flags=re.I))
    guests=[identity(x) for x in credits[1:]]
    return bool(all(guests) and len(set(guests))==len(guests) and wanted=="".join(guests))

def inch_form(title):
    m=re.fullmatch(r"(.+?)(?:\s*\(\s*|\s+[-–—]\s+)(7|12)\s*(?:[- ]?inch|[\"″])(?:\s+(?:version|mix|edit))?\s*\)?",str(title),re.I)
    return (identity(m[1]),m[2]) if m else None

def named_mix_core(title):
    m=re.fullmatch(r"(.+?)\s*(?:\(([^()]+)\)|\s+[-–—]\s+([^()]+))",str(title))
    if not m: return None
    label=m[2] or m[3]
    if not re.fullmatch(r".+\s+(?:remix|mix|edit)",label,re.I): return None
    if re.search(r"\b(?:live|acoustic|demo|instrumental|karaoke|session|take|sped|slowed)\b",label,re.I): return None
    return m[1].strip() if len(identity(m[1]))>=5 else None

def retry_query(artist,title,state,attempt):
    if attempt<1: return None
    core=numbered_duplicate(artist,title)
    if not core: return None
    a=str(artist).replace('"',' ')
    t=core.replace('"',' ')
    options=[f'artist:"{a}" track:"{t}"',f'"{t}" "{a}"',f'{a} {t}']
    return next((q for q in options if q not in state.get("queries",[])),None)

def remember_query(state,query):
    # Keep a bounded ledger across the existing retry cycle.
    history=state.setdefault("v272_queries",[])
    if query and query not in history: history.append(query)
    state["v272_queries"]=history[-16:]

def avoid_repeat(state,preferred,alternatives,attempt):
    if attempt<1: return preferred
    seen=set(state.get("v272_queries",[])) | set(state.get("queries",[]))
    return next((q for q in [preferred,*alternatives] if q and q not in seen),preferred)
