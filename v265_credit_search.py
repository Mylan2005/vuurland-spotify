"""Conservative source-independent credit parsing and search rescue."""
import re
import unicodedata

def key(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value or "").casefold()) if c.isalnum())

def credit_parts(value):
    return [p.strip() for p in re.split(r"\s*(?:;|,)\s*|\s+(?:and|&|feat\.?|ft\.?|featuring|w/)\s+", str(value or ""), flags=re.I) if p.strip()]

def exact_collaboration(source, credits):
    # A band with punctuation is not split unless every complete part
    # actually occurs as a separate Spotify artist, including the first.
    parts = credit_parts(source)
    keys = [key(x) for x in credits]
    requested = [key(x) for x in parts]
    return (len(requested) >= 2 and len(set(requested)) == len(requested)
            and all(requested) and bool(keys) and requested[0] == keys[0]
            and all(x in keys for x in requested))

def search_rescue(artist, title, state, default, attempt):
    if attempt < 1:
        return default
    def q(v):
        return '"' + str(v).replace('"', ' ').strip() + '"'
    parts = credit_parts(artist)
    t = str(title or "").strip()
    if not parts or not t:
        return default
    seen = state.get("queries", [])
    # Search hints only. Never authorize candidate identity.
    options = []
    if len(parts) > 1:
        options += [f'{q(parts[0])} {q(t)}', f'artist:{q(parts[0])} track:{q(t)}']
    options += [f'artist:{q(parts[0])} track:{q(t)}', f'{q(parts[0])} {t}', default]
    return next((x for x in options if x and x not in seen), default)

def optional_article_title(a, b):
    # At least one distinctive word; no arbitrary prefix removal.
    a,b = str(a).casefold().strip(),str(b).casefold().strip()
    for longer, shorter in ((a,b),(b,a)):
        if longer.startswith("the ") and longer[4:] == shorter and len(key(shorter)) >= 6:
            return True
    return False


def typo_title(a, b):
    # One insertion/deletion or adjacent swap, only with substantial context.
    a,b = key(a),key(b)
    if min(len(a),len(b)) < 14 or a == b:
        return False
    if len(a) == len(b):
        d = [i for i,(x,y) in enumerate(zip(a,b)) if x != y]
        return len(d)==2 and d[1]==d[0]+1 and a[d[0]:d[1]+1].isalpha() and a[d[0]:d[1]+1]==b[d[0]:d[1]+1][::-1]
    if abs(len(a)-len(b)) != 1:
        return False
    short,long = sorted((a,b),key=len)
    i = next((i for i,(x,y) in enumerate(zip(short,long)) if x!=y),len(short))
    return long[i].isalpha() and long[:i]+long[i+1:]==short

def diagnostics(artist,title,items):
    """Explain observed candidate evidence, not an invented rejection reason."""
    from v263_matcher_core import version_parts
    from v264_adaptive_matcher import title_equal
    rows = []
    for item in items[:10]:
        names = [a.get("name","") for a in item.get("artists",[]) if isinstance(a,dict)]
        primary = bool(names and key(artist)==key(names[0]))
        collab = exact_collaboration(artist,names)
        same_title = title_equal(version_parts(title)[0],version_parts(item.get("name",""))[0])
        playable = item.get("is_playable") is not False and (item.get("restrictions") or {}).get("reason")!="market"
        rows.append({"primary":primary or collab,"title":same_title,"playable":playable})
    if not rows: return "no_results"
    if any(x["primary"] and x["title"] and x["playable"] for x in rows): return "identity_found_other_guard"
    if any(x["primary"] and x["title"] for x in rows): return "market_unavailable"
    if any(x["primary"] for x in rows): return "artist_found_title_differs"
    if any(x["title"] for x in rows): return "title_found_credit_differs"
    return "neither_identity_found"

def learn_recording(cache,artist,title,track,confidence):
    # Only independently accepted exact-title/structural matches; no fuzzy
    # alias learning. IDs and ISRC remain search hints, not permission.
    if confidence not in {"exact title","exact core title"} or not isinstance(track,dict):
        return
    from v264_adaptive_matcher import ID,title_equal
    credits=track.get("artists",[])
    if len(credits)!=1 or len(credit_parts(artist))!=1 or not title_equal(title,track.get("name")):
        return
    c=credits[0]
    if not ID.fullmatch(str(c.get("id",""))): return
    ledger=cache.setdefault("__v265_identity_evidence",{})
    k=key(artist)
    if k not in ledger and len(ledger)>=4000: return
    row=ledger.setdefault(k,{"id":c["id"],"name":c.get("name",""),"songs":[]})
    if row["id"]!=c["id"]:
        row["conflict"]=True
        return
    song=key(title)
    if song not in row["songs"] and len(row["songs"])<3: row["songs"].append(song)
    if not row.get("conflict"):
        row["name"]=c.get("name","")
    isrc=str((track.get("external_ids") or {}).get("isrc","")).upper()
    if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{3}[0-9]{7}",isrc) and ID.fullmatch(str(track.get("id",""))):
        rec=cache.setdefault("__v265_recordings",{})
        rk=k+"|"+song
        if rk in rec or len(rec)<10000:
            old=rec.get(rk)
            if old and old.get("isrc")!=isrc: old["conflict"]=True
            elif not old: rec[rk]={"isrc":isrc,"id":track["id"]}

def learned_name(cache,artist):
    row=cache.get("__v265_identity_evidence",{}).get(key(artist),{})
    if not row.get("conflict") and len(row.get("songs",[]))>=2:
        return row.get("name")

def retry_relevant(artist,title):
    # Only unambiguous source metadata, not ordinary long titles or band
    # names containing ampersands. Candidate-based typo evidence is not
    # available in the historical parked register.
    if re.search(r"\b(?:remix|mix|live|acoustic|demo|edit|version|session|instrumental|remaster\w*)\b", title, re.I):
        return False
    return bool(len(credit_parts(artist)) >= 2 and
                (re.search(r";", artist) or
                 re.search(r"\s+(?:feat\.?|ft\.?|featuring|w/)\s+", artist, re.I)))


def featured_remix_queries(artist, title, state, attempt):
    parts = re.split(r"\s+(?:feat\.?|ft\.?|featuring|w/)\s+", str(artist).strip(), maxsplit=1, flags=re.I)
    if len(parts) != 2:
        return None
    core = re.sub(r"\s+remix$", "", str(title).strip(), flags=re.I)
    if not core:
        return None
    def q(v):
        return '"' + v.replace('"', ' ').strip() + '"'
    main, guests = parts
    options = [
        f'{q(main)} {q(core + " Remix")} {guests}',
        f'artist:{q(main)} {q(core)} remix',
        f'{q(core)} remix {q(guests)}',
        f'{q(main)} {q(core)}',
    ]
    seen = state.get("queries", [])
    order = options[attempt % len(options):] + options[:attempt % len(options)]
    return next((x for x in order if x not in seen), order[0])

def featured_remix_core(title):
    raw = re.sub(r"\s*\((?:feat\.?|ft\.?|featuring|with)\s+[^()]+\)\s*$",
                 "", str(title or ""), flags=re.I).strip()
    m = re.fullmatch(r"(.+?)(?:\s+remix|\s*[-–—]\s*remix|\s*\(remix\))", raw, re.I)
    if not m:
        return None
    core = m[1].strip()
    # Do not interpret additional performance qualifiers as a plain remix.
    if not core or re.search(r"\b(?:live|acoustic|demo|instrumental|edit|remix|mix|session)\b", core, re.I):
        return None
    return core
