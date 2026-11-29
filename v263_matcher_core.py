"""V263: conservative metadata, version fallback and search diagnostics."""
import re
import unicodedata

ORDINARY = {None, "ordinary", "original version", "album version", "single version", "remaster"}
LABELS = {"instrumental": "instrumental", "instrumental version": "instrumental",
          "instrumental mix": "instrumental", "original mix": "mix",
          "radio edit": "edit", "extended mix": "mix",
          "acoustic": "acoustic", "acoustic version": "acoustic",
          "unplugged": "unplugged"}
_SUFFIX = re.compile(r"(?:\s*\(([^()]*)\)|\s*\[([^\[\]]*)\]|\s*[,–—-]\s*([^,–—-]+))\s*$")
_WORDS = dict(zip("zero one two three four five six seven eight nine ten".split(), range(11)))

def identity(value):
    v = unicodedata.normalize("NFKD", str(value or "").casefold())
    return "".join(c for c in v if c.isalnum() and not unicodedata.combining(c))

def version_parts(value):
    raw = str(value or "").strip()
    core, labels = raw, []
    while True:
        m = _SUFFIX.search(core)
        if not m:
            break
        label = " ".join(next(x for x in m.groups() if x is not None).casefold().split())
        if label not in LABELS:
            break
        labels.append(label)
        core = core[:m.start()].strip()
    if not core or not labels or len(set(LABELS[x] for x in labels)) != 1:
        return raw, None, None
    if len(set(labels) - {"instrumental", "instrumental version", "instrumental mix"}) > 1:
        return raw, None, None
    # Do not drop compound performance requirements.
    if re.search(r"(?i)(?:\([^()]*|\[[^\[\]]*|[-–—]\s*)\b(?:live|demo|remix|karaoke|acoustic|instrumental|mix|unplugged|session|edit)\b", core):
        return raw, None, None
    return core, LABELS[labels[0]], labels[0]

def title_form(value):
    t = str(value or "").strip()
    m = re.fullmatch(r"(\d+)\s*\(([a-z]+)\)", t, re.I)
    if m and _WORDS.get(m[2].lower()) == int(m[1]):
        return m[2]
    return t

def metadata(artist, title):
    a, t = str(artist or "").strip(), title_form(title)
    m = re.fullmatch(r"(.+?)\s+mit\s+([\w.'-]+(?:\s+[\w.'-]+)+)", a, re.I)
    if m:
        a = m[1] + " feat. " + m[2]
    core, family, label = version_parts(t)
    if family:
        t = core + " (" + label.title() + ")"
    return a, t

def abbreviation_key(value):
    # Only explicitly delimited common catalog abbreviations.
    t = str(value or "").casefold()
    t = re.sub(r"\bapt\.(?=\s|$)", "apartment", t)
    return identity(t)

def equivalent_title(left, right):
    return bool(identity(left) and abbreviation_key(left) == abbreviation_key(right))

def fallback_allowed(family, candidate, attempt, artist_exact, full_credits, left, right):
    return bool(family in set(LABELS.values()) and candidate in ORDINARY
                and attempt >= 1 and artist_exact and full_credits
                and identity(left) and identity(left) == identity(right))

def version_query(artist, core, label, attempt):
    a = str(artist or "").replace('"', ' ').strip()
    t = str(core or "").replace('"', ' ').strip()
    if not a or not t or not label:
        return None
    if attempt == 0:
        return f'{a} "{t}" {label}'
    if attempt == 1:
        return f'artist:"{a}" track:"{t}"'
    return f'{a} "{t}"'

def learned_artist(cache, artist):
    entry = cache.get("__v263_artist_hints", {}).get(identity(artist), {})
    if not isinstance(entry, dict) or entry.get("conflict") or len(entry.get("songs", [])) < 2:
        return None
    return entry.get("name")

def learn_artist(cache, source, title, catalog, catalog_title):
    # Search hints only; no nickname/credit guesses, no acceptance override.
    if re.search(r"\b(?:feat|ft|featuring|mit)\b|[&,]", source, re.I) or "," in catalog:
        return
    if not identity(source) or identity(source) != identity(catalog) or not equivalent_title(title, catalog_title):
        return
    if source == catalog:
        return
    ledger = cache.setdefault("__v263_artist_hints", {})
    key = identity(source)
    if key not in ledger and len(ledger) >= 2000:
        return
    row = ledger.setdefault(key, {"name": catalog, "songs": []})
    if row["name"] != catalog:
        row["conflict"] = True
        return
    song = identity(title)
    if song not in row["songs"] and len(row["songs"]) < 3:
        row["songs"].append(song)

def jingle(artist, title):
    t = identity(title)
    a = identity(artist)
    return bool(re.fullmatch(r"(?:station)?jingles?\d*|stationid\d*|stationident\d*", t)
                or (a and re.fullmatch(re.escape(a) + r"(?:station)?(?:jingles?|stationid|ident)\d*", t)))

def retry_relevant(artist, title):
    return bool(version_parts(title)[1] or metadata(artist, title) != (artist, title)
                or re.search(r"\b(?:apartment|apt\.)\b", title, re.I)
                or re.search(r"(?i)\b(?:feat\.?|ft\.?|featuring)\s+", artist + " " + title))

def diagnostic(items, artist, title):
    if not items:
        return "geen_resultaten"
    primary = re.split(r"\s+(?:feat\.?|ft\.?|featuring)\s+", artist, maxsplit=1, flags=re.I)[0]
    hits = [x for x in items if any(identity(a.get("name")) == identity(primary) for a in x.get("artists", []))]
    if not hits:
        return "hoofdartiest_of_zoekranking"
    if all(x.get("is_playable") is False or (x.get("restrictions") or {}).get("reason") == "market" for x in hits):
        return "artiest_gevonden_niet_afspeelbaar"
    core = version_parts(title)[0]
    if any(equivalent_title(core, version_parts(x.get("name"))[0]) for x in hits):
        return "kerntitel_gevonden_credits_versie_of_guard"
    return "artiest_gevonden_titel_wijkt_af"
