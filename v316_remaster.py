"""Treat explicit pure remaster labels as mastering metadata, not performances.

All retrieval remains within the existing request slot. Acceptance requires
the complete primary artist, credits and song title; never change a recording
to a live performance, remix, demo or other alternate version.
"""
import re
import unicodedata

_LABEL = re.compile(r"(?:(19\d{2}|20\d{2})\s+)?(?:digital\s+)?remaster(?:ed)?(?:\s+version)?(?:\s+(19\d{2}|20\d{2}))?", re.I)
_SEGMENT = re.compile(r"^(.*)(?:\s+[-–—]\s+([^()\[\]]+)|\s*\(([^()]*)\)|\s*\[([^\[\]]*)\])$")
_OTHER = re.compile(r"\b(?:live|remix|mix|demo|acoustic|unplugged|instrumental|edit|version|session|take|alternate|alternative|karaoke|cover|tribute|re[- ]?record\w*|mono|stereo|reprise|slowed|sped up|nightcore|bootleg|extended|stripped)\b", re.I)

def parts(title):
    raw = str(title or "").strip()
    match = _SEGMENT.fullmatch(raw)
    if not match:
        return None
    core = re.sub(r"\s+[-–—]\s*$", "", match[1]).strip()
    label = next(x for x in match.groups()[1:] if x is not None).strip()
    m = _LABEL.fullmatch(label)
    if not core or not m or (m[1] and m[2] and m[1] != m[2]):
        return None
    # A compound edition must keep its performance label. Do not silently
    # turn a live remaster into a studio-remaster request.
    if any(_OTHER.search(x) for pair in re.findall(r"\(([^()]*)\)|\[([^\[\]]*)\]", core) for x in pair if x):
        return None
    if any(_OTHER.search(x) for x in re.split(r"\s+[-–—]\s+", core)[1:]):
        return None
    return core, m[1] or m[2]

def canonical(title):
    p = parts(title)
    if not p:
        return title
    core, year = p
    return f"{core} ({year+' ' if year else ''}Remaster)"

def _key(value):
    return " ".join(unicodedata.normalize("NFC",str(value)).casefold().split())

def query(artist,title,state,attempt):
    p = parts(title)
    if not p:
        return None
    a = str(artist).replace('"',' ').strip()
    core,year = p
    t = core.replace('"',' ').strip()
    if not a or not t:
        return None
    # Give the requested year its own first search; an unqualified search
    # can fill the result page with the original and other editions.
    core_query = f'artist:"{a}" track:"{t}"'
    mastering_query = f'{core_query} {year+" " if year else ""}remaster'
    options = [mastering_query, core_query, f'"{t}" "{a}"'] if year else [
        core_query, mastering_query, f'"{t}" "{a}"',
    ]
    # v272_queries is the final Search-only history. v264's shorter
    # queries list also records the proposed query during a /tracks locator
    # request, so treating it as executed can skip the requested mastering.
    actual_known = "v272_queries" in state or state.get("request_kind") == "locator"
    history = state.get("v272_queries", []) if actual_known else state.get("queries", [])
    seen = {_key(q) for q in history}
    # For older retry entries lacking execution history, preserve the
    # existing diversification. A known locator did not spend a Search.
    if not actual_known and not seen and attempt:
        options = options[min(attempt,2):]+options[:min(attempt,2)]
    return next((q for q in options if _key(q) not in seen),None)

def preference(requested,candidate,family,attempt,exact_artist,full_credits,exact_core,album=""):
    """0 same master, 1 alternate/unspecified master, 2 original, None unsafe."""
    p=parts(requested)
    if not p or not (exact_artist and full_credits and exact_core):
        return None
    # A mastering suffix can mask an alternate performance in album context.
    if re.search(r"\b(?:live (?:at|from|in|on)|acoustic sessions?|demos?|remixes|karaoke|bootleg|instrumental versions?)\b", str(album), re.I):
        return None
    c=parts(candidate)
    # With a requested year, try the distinct searches before settling
    # for a different master or an unlabelled original. The pipeline has
    # exactly three existing attempts; this does not add a request.
    fallback_attempt = 2 if p[1] else 1
    if family=="remaster" and c:
        if not p[1] or p[1]==c[1]:
            return 0
        return 1 if attempt>=fallback_attempt else None
    if family in (None,"ordinary","album version","original version","single version") and attempt>=fallback_attempt:
        return 2
    return None
