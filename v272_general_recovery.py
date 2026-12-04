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

def punctuation_identity(value):
    # Slash versus space, and an isolated ampersand/and versus no connector.
    return identity(re.sub(r"\s+(?:&|and)\s+"," ",str(value),flags=re.I))

def connector_title(source,candidate):
    if re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session)\b",str(source)+" "+str(candidate),re.I): return False
    a,b=str(source).strip(),str(candidate).strip()
    if not (re.search(r"\s+(?:&|and)\s+",a,re.I) or re.search(r"\s+(?:&|and)\s+",b,re.I)): return False
    # Require exactly two complete words and the same order, not substring.
    clean=lambda t: re.sub(r"\s+(?:&|and)\s+"," ",t,flags=re.I).split()
    return len(clean(a))==len(clean(b))==2 and all(len(identity(w))>=3 for w in clean(a)) and punctuation_identity(a)==punctuation_identity(b)

def punctuation_artist(source,candidate):
    a,b=str(source).strip(),str(candidate).strip()
    return bool(("/" in a or "/" in b) and " / " not in a and " / " not in b
                and len(identity(a))>=8 and identity(a)==identity(b))

def plain_search(artist,title,state,attempt):
    if attempt<1 or re.search(r"\b(?:feat|featuring|ft|live|remix|mix|edit|demo|acoustic|version|session|instrumental)\b",artist+" "+title,re.I): return None
    if len(identity(artist))<5 or len(identity(title))<5: return None
    a=artist.replace('"',' ').strip()
    t=title.replace('"',' ').strip()
    options=[f'{a} {t}',f'{t} {a}',f'artist:"{a}" {t}',f'track:"{t}" {a}']
    return next((q for q in options if q not in set(state.get("queries",[]))|set(state.get("v272_queries",[]))),None)


def typography_queries(artist, title, state, attempt):
    """Search hints only: retain all numeric groups and meaningful words."""
    import unicodedata
    if attempt < 1:
        return None
    a, t = str(artist).strip(), str(title).strip()
    if re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental)\b", t, re.I):
        return None
    def clean(x):
        return "".join(c for c in unicodedata.normalize("NFKD", x) if not unicodedata.combining(c))
    plain = clean(t)
    joined = re.sub(r"(?<=\d)\s*[-–—]\s*(?=\d)", "-", plain)
    spaced = re.sub(r"(?<=\d)\s*[-–—]\s*(?=\d)", " ", plain)
    primary = re.split(r"\s+(?:&|and|feat\.?|ft\.?|featuring)\s+|\s*[,;]\s*", a, maxsplit=1, flags=re.I)[0]
    # Dotted artist initialisms and compact catalog typography are search
    # alternatives only; never change the candidate identity checks.
    compact_artist = re.sub(r"(?<![\w.])(?:[A-Za-z]\.){2,}[A-Za-z]\.?(?![\w.])",
                            lambda m: m[0].replace(".", ""), primary)
    connector_title = re.sub(r"\s+and\s+", " & ", joined, flags=re.I) if re.search(r"\s+and\s+", joined, re.I) else re.sub(r"\s+&\s+", " and ", joined)

    def q(x):
        return '"' + x.replace('"', ' ').strip() + '"'
    options = []
    if joined != t or spaced != t or primary != a or clean(a) != a:
        options = [f'artist:{q(primary)} track:{q(joined)}',
                   f'{q(primary)} {spaced}', f'{q(joined)} {clean(a)}']
    if compact_artist != primary:
        options.extend([f'artist:{q(compact_artist)} track:{q(joined)}', f'{compact_artist} {joined}'])
    if connector_title != joined:
        options.extend([f'artist:{q(primary)} track:{q(connector_title)}', f'{primary} {connector_title}'])
    if primary != a:
        options.extend([f'{primary} {joined}', f'track:{q(joined)} {primary}'])
    seen = set(state.get("queries", [])) | set(state.get("v272_queries", []))
    return next((x for x in options if x not in seen), None)


def bare_live_core(title):
    m = re.fullmatch(r"(.+?)\s*(?:\(live\)|\[live\]|\s+[-–—]\s+live)", str(title).strip(), re.I)
    return m[1].strip() if m and len(identity(m[1])) >= 5 else None

def long_title_reordered(source, candidate):
    """Require a distinctive common prefix and identical content words in the same order."""
    def words(t):
        return re.findall(r"[^\W_]+", str(t).casefold().replace("’", "'"), re.UNICODE)
    a,b = words(source),words(candidate)
    if min(len(a),len(b)) < 6 or min(len(identity(source)),len(identity(candidate))) < 20: return False
    if a == b or a[:2] != b[:2]: return False
    if re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|not|never|no)\b", str(source)+" "+str(candidate), re.I): return False
    # Only grammatical filler differences, never swap meaningful words or numbers.
    filler = {"a","an","the","all","in","it","this","that","of"}
    ac,bc = [w for w in a if w not in filler],[w for w in b if w not in filler]
    return len(ac)>=4 and ac==bc and abs(len(a)-len(b))<=2 and len(set(a)^set(b))<=3

def bare_live_fallback(source, candidate_version, attempt, exact_artist, complete_credits, candidate_core):
    core = bare_live_core(source)
    return bool(core and attempt >= 1 and exact_artist and complete_credits and candidate_version in (None,"remaster","original version","album version","single version") and identity(core)==identity(candidate_core))


def repeated_artist_tail(artist, title):
    m = re.fullmatch(r"(.+?)\s+[-–—]\s+(.+)", str(title).strip())
    if m and identity(artist) and identity(m[2]) == identity(artist) and len(identity(m[1])) >= 5:
        return m[1].strip()
    return title

def generic_alternate_core(title):
    m = re.fullmatch(r"(.+?)\s*\((?:early|alternative|alternate) version\)", str(title).strip(), re.I)
    if not m or len(identity(m[1])) < 4: return None
    if re.search(r"\b(?:live|remix|mix|demo|acoustic|instrumental|session|edit)\b", m[1], re.I): return None
    return m[1].strip()

def numbered_artist_hint(artist):
    m = re.fullmatch(r"(.{5,}?)\s+[1-9]", str(artist).strip())
    return m[1] if m else None

def alternate_fallback(title, candidate_version, attempt, exact_artist, complete_credits, candidate_core):
    core = generic_alternate_core(title)
    return bool(core and attempt >= 1 and exact_artist and complete_credits and candidate_version in (None,"remaster","original version","album version","single version") and identity(core)==identity(candidate_core))

def recovery_query(artist,title,state,attempt):
    if attempt < 1: return None
    core = generic_alternate_core(title)
    numbered = numbered_artist_hint(artist)
    if not core and not numbered and len(identity(artist)) > 2: return None
    a = str(numbered or artist).replace('"',' ').strip()
    t = str(core or title).replace('"',' ').strip()
    if not core and re.search(r"\b(?:live|remix|mix|demo|acoustic|instrumental|session|edit|version)\b", t, re.I): return None
    options = [f'artist:"{a}" track:"{t}"', f'"{t}" artist:"{a}"', f'{t} "{a}"']
    seen = set(state.get("queries", [])) | set(state.get("v272_queries", []))
    return next((q for q in options if q not in seen), None)
