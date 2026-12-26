"""v243: user-approved studio/original fallback after a requested remix.

A Spotify Search result is never proof of availability; this function only
allows the original recording on a *later* existing search strategy and only
when artist credits and full base title already match. The normal matcher
still enforces region, language, duplicates, ambiguity, and track safety.
"""
import re
import unicodedata


def _identity(value):
    raw = unicodedata.normalize("NFKD", str(value or "").casefold())
    raw = "".join(c for c in raw if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", raw)


def safe_remix_original_fallback(*, requested_version, candidate_version,
                                 search_variant, primary_artist_exact,
                                 all_credits_present, requested_base,
                                 candidate_base, candidate_album="", requested_title="", candidate_title=""):
    """Permit original/remaster, not a different remix, after exact remix search."""
    if int(search_variant or 0) < 1:
        return False
    if requested_version not in {"mix", "remix"}:
        return False
    if candidate_version not in {None, "original version", "album version",
                                 "single version", "remaster"}:
        return False
    if _OTHER_ALBUM.search(str(candidate_album or "")):
        return False
    if not primary_artist_exact or not all_credits_present:
        return False
    explicit = mix_parts(requested_title)
    if explicit and candidate_title and not exact_ordinary_core(explicit[0], candidate_title):
        return False
    wanted = _identity(requested_base)
    found = _identity(candidate_base)
    return bool(wanted and len(wanted) >= 5 and wanted == found)


_MIX_SUFFIX = re.compile(r"^(.*?)(?:\s*\(([^()]*)\)|\s*\[([^\[\]]*)\]|\s+[-–—]\s+([^()\[\]]+))\s*$", re.I)
_UNRELATED_PERFORMANCE = re.compile(r"\b(?:live|acoustic|demo|instrumental|unplugged|karaoke|cover|tribute|session|bootleg|nightcore|slowed|sped\s+up|re[- ]?record\w*)\b", re.I)
_OTHER_ALBUM = re.compile(r"\b(?:live (?:at|from|in|on)|acoustic sessions?|demos?|remixes|remix (?:album|collection)|karaoke|bootleg|instrumental versions?)\b", re.I)


def mix_parts(title):
    """Recognize only a complete, explicitly delimited mix label."""
    raw = str(title or "").strip()
    m = _MIX_SUFFIX.fullmatch(raw)
    if not m:
        return None
    core = m[1].strip()
    label = next(x for x in m.groups()[1:] if x is not None).strip()
    if not core or not re.search(r"\b(?:remix|mix)$", label, re.I):
        return None
    # Do not silently flatten compound live/acoustic/demo versions.
    core_labels = " ".join(x or y for x,y in re.findall(r"\(([^()]*)\)|\[([^\[\]]*)\]",core))
    core_labels += " ".join(re.split(r"\s+[-–—]\s+",core)[1:])
    if _UNRELATED_PERFORMANCE.search(label) or _UNRELATED_PERFORMANCE.search(core_labels):
        return None
    normalized = re.sub(r"\b(7|12)\s*(?:''|’{2}|[\"″]|[- ]?inch\b)", r"\1 inch", label, flags=re.I)
    return core, normalized


def canonical_mix(title):
    p = mix_parts(title)
    if not p:
        return title
    core, label = p
    # Leave existing named remix queries intact except inch typography and
    # square brackets, which the legacy classifier does not always parse.
    if re.search(r"\b(?:7|12) inch\b", label, re.I) or str(title).strip().endswith("]"):
        return f"{core} ({label})"
    return title


def exact_mix_label(requested, candidate):
    wanted, got = mix_parts(requested), mix_parts(candidate)
    return bool(wanted and got and _identity(wanted[1]) == _identity(got[1]))


def original_mix_query(artist, title, state, attempt):
    """Reserve a later existing search for the full ordinary title."""
    p = mix_parts(title)
    if not p or attempt < 2:
        return None
    a = str(artist or "").replace('"', " ").strip()
    t = p[0].replace('"', " ").strip()
    if not a or not t:
        return None
    options = [f'artist:"{a}" track:"{t}"', f'"{t}" "{a}"', f'{a} "{t}"']
    actual_known = "v272_queries" in state or state.get("request_kind") == "locator"
    history = state.get("v272_queries", []) if actual_known else state.get("queries", [])
    key = lambda q: " ".join(str(q).casefold().split())
    seen = {key(q) for q in history}
    return next((q for q in options if key(q) not in seen), None)


def _credit_core(value):
    return re.sub(r"\s*\((?:feat\.?|ft\.?|featuring|with)\s+[^()]+\)\s*$","",str(value or "").strip(),flags=re.I).strip()


def exact_ordinary_core(requested_core, candidate_title):
    """No generic suffix stripping: the entire ordinary recording title agrees."""
    from v316_remaster import parts as remaster_parts
    raw = _credit_core(candidate_title)
    if p := remaster_parts(raw):
        raw = p[0]
    else:
        ordinary = re.fullmatch(r"(.*?)(?:\s*\((?:original|album|single) version\)|\s+[-–—]\s+(?:original|album|single) version)\s*",raw,re.I)
        if ordinary:
            raw = ordinary[1].strip()
    return bool(_identity(_credit_core(requested_core)) and _identity(_credit_core(requested_core)) == _identity(_credit_core(raw)))


# v327: the owner wants the ordinary recording as the last resort for
# every explicit recording-version request. Only peel recognized, delimited
# suffixes, never a song's subtitle, numbered movement, medley or composition.
_VERSION_SEGMENT = re.compile(r"^(.*?)(?:\s*\(([^()]*)\)|\s*\[([^\[\]]*)\]|\s+[-–—]\s+([^()\[\]]+))\s*$", re.I)
_VERSION_LABEL = re.compile(
    r"(?:(?:19|20)\d{2}\s+)?(?:live(?:\s+(?:at|from|in|on|op|acoustic|version|session|recording)\b.*)?"
    r"|(?:[^()\[\]]+\s+)?(?:remix|mix|edit|version|cut|session)"
    r"|acoustic|unplugged|stripped|instrumental|demo(?:\s+\d{4})?|alternate(?:\s+take\s*\d*)?"
    r"|take\s*\d+|mono|stereo|extended|remaster(?:ed)?(?:\s+version)?(?:\s+\d{4})?"
    r"|spotify\s+singles?|re[- ]?record(?:ed|ing)?|sped\s*up|slowed(?:\s*\+?\s*reverb)?|nightcore)",
    re.I,
)
_UNSAFE_LABEL = re.compile(r"\b(?:cover|tribute|karaoke|medley|reprise|part\s*\d+|movement|bootleg)\b", re.I)
_ALTERNATE_ALBUM = re.compile(r"\b(?:live|acoustic|unplugged|demos?|remixes?|karaoke|bootleg|tribute|covers|instrumental|session|nightcore|slowed|sped\s*up)\b",re.I)


def ordinary_version_parts(title):
    """Return full song core for an explicit alternate edition, not arbitrary text."""
    core = str(title or "").strip()
    labels = []
    # A year is radio release metadata only when a clear version suffix
    # precedes it; never drop a year that is genuinely part of the song title.
    year = re.fullmatch(r"(.*)\s*[\[(]((?:19|20)\d{2})[\])]\s*", core)
    if year:
        core = year[1].strip()
    while m := _VERSION_SEGMENT.fullmatch(core):
        label = next(x for x in m.groups()[1:] if x is not None).strip()
        if not label or _UNSAFE_LABEL.search(label) or not _VERSION_LABEL.fullmatch(label):
            break
        labels.append(label)
        core = m[1].strip()
    if not labels or not _identity(core):
        return None
    # Never strip one half of a compound concert/medley label.
    prior = _VERSION_SEGMENT.fullmatch(core)
    if prior and _UNSAFE_LABEL.search(next(x for x in prior.groups()[1:] if x is not None)):
        return None
    return core, tuple(reversed(labels))


def ordinary_version_query(artist,title,state,attempt):
    """Use only the last existing search slot, preserving actual query history."""
    p = ordinary_version_parts(title)
    if not p or attempt < 2:
        return None
    a = str(artist or "").replace('"', " ").strip()
    t = p[0].replace('"', " ").strip()
    if not a or not t:
        return None
    options = [f'artist:"{a}" track:"{t}"', f'"{t}" "{a}"', f'{a} "{t}"']
    history = state.get("v272_queries", []) if ("v272_queries" in state or state.get("request_kind") == "locator") else state.get("queries", [])
    key = lambda q: " ".join(str(q).casefold().split())
    seen = {key(q) for q in history}
    return next((q for q in options if key(q) not in seen), None)


def safe_version_original_fallback(*, requested_title, candidate_title, candidate_version,
                                   candidate_album, search_variant, primary_artist_exact,
                                   all_credits_present):
    p = ordinary_version_parts(requested_title)
    if (not p or search_variant < 2 or not primary_artist_exact or not all_credits_present
            or candidate_version not in (None,"ordinary","original version","album version","single version","remaster")
            or _ALTERNATE_ALBUM.search(str(candidate_album or ""))):
        return False
    return exact_ordinary_core(p[0], candidate_title)
