"""Conservative source-independent metadata and complete-credit recovery."""
import re
from v265_credit_search import key

def radio_set(title):
    return bool(re.match(r"^\s*(?:live\s*[@:]|dj\s*set\b|radio\s*show\b)\s*.*\b(?:radio|broadcast|podcast|episode|show)\b",str(title),re.I))

def credit_groups(artist):
    raw=str(artist).strip()
    # Do not split ordinary band ampersands.
    parts=re.split(r"\s+(?:feat\.?|ft\.?|featuring|with|w/)\s+",raw,maxsplit=1,flags=re.I)
    if len(parts)==2:
        guests=re.split(r"\s+(?:&|and)\s+|\s*;\s*",parts[1])
        return [parts[0],*guests] if all(x.strip() for x in guests) else []
    if " / " in raw:
        return [x.strip() for x in raw.split(" / ") if x.strip()]
    m=re.fullmatch(r"(.+?)\s*\(([^()]+)\)",raw)
    if m and re.search(r"\s+(?:&|and)\s+",m[2],re.I):
        return [m[1],*re.split(r"\s+(?:&|and)\s+",m[2],flags=re.I)]
    return []

def complete_credit(artist,credits):
    groups=credit_groups(artist)
    names=[key(x) for x in credits]
    wanted=[key(x) for x in groups]
    return bool(len(wanted)>1 and len(set(wanted))==len(wanted) and names and
                wanted[0]==names[0] and all(x in names for x in wanted))

def title_hint(title):
    t=str(title).strip()
    # Only a two-digit, zero-padded track-index; no arbitrary number removal.
    m=re.fullmatch(r"0[1-9]\s+(.{12,})",t)
    if m: return m[1]
    # Composer attribution plus date: not a generic parenthesis remover.
    m=re.fullmatch(r"(.+?)\s*\(([^\W\d_]+(?:[ -][^\W\d_]+){1,5}),\s*(1[5-9]\d{2})\)",t)
    if m: return m[1]
    return None

def exact_title_metadata(source,candidate,credits):
    hint=title_hint(source)
    if not hint or key(hint)!=key(candidate): return False
    if re.match(r"^0[1-9]\s",str(source)): return True
    # Composer must be explicitly present in Spotify's artist metadata.
    composer=re.search(r"\(([^()]+),\s*1[5-9]\d{2}\)$",str(source))
    return bool(composer and key(composer[1]) in {key(x) for x in credits})

def single_label(title):
    return re.sub(r"(?i)(?:\s*\(\s*|\s+-\s+)(7|12)\s*(?:[- ]?inch|[\"″])\s*(?:version|mix|edit)?\s*\)?$",lambda m:" ("+m[1]+" inch version)",str(title))

def search_hint(artist,title,state,attempt):
    if attempt<1: return None
    groups=credit_groups(artist)
    t=title_hint(title) or str(title)
    if re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|instrumental|session)\b",t,re.I): return None
    def q(s): return '"'+s.replace('"',' ').strip()+'"'
    a=groups[0] if groups else str(artist)
    choices=[]
    if groups or t!=title: choices.append(f"artist:{q(a)} track:{q(t)}")
    if t.lower().startswith("the ") and len(key(t[4:]))>=6: choices.append(f"artist:{q(a)} track:{q(t[4:])}")
    return next((x for x in choices if x not in state.get("queries",[])),None)


def short_feature(value):
    """Expand only an explicitly bracketed, complete short feature credit."""
    raw = str(value or "")
    def expand(m):
        guest = m.group(1).strip()
        if not guest or re.fullmatch(r"(?:major|minor|sharp|flat)(?:\s+.*)?", guest, re.I):
            return m.group(0)
        if re.search(r"\.{3}|…|\b(?:live|remix|mix|demo|acoustic|version|instrumental|edit|session)\b", guest, re.I):
            return m.group(0)
        return " (feat. " + guest + ")"
    return re.sub(r"\s*\(\s*f\.?\s+([^()]+?)\s*\)\s*$", expand, raw, flags=re.I)


def bonus_core(title, primary_artist):
    """Only explicit terminal bonus labels and self-attributed ensemble credits.

    No arbitrary brackets, version words or title prefixes are discarded.
    A bracket must begin with the complete primary artist and a connector.
    """
    raw = str(title or "").strip()
    m = re.fullmatch(r"(.+?)\s*(?:\(\s*bonus\s+(?:track(?:\s+version)?|version)\s*\)|\[\s*bonus\s+(?:track(?:\s+version)?|version)\s*\]|\s+[-–—]\s+bonus\s+(?:track(?:\s+version)?|version))", raw, re.I)
    if not m:
        return None
    core = m[1].strip()
    bracket = re.fullmatch(r"(.+?)\s*\[([^\[\]]+)\]", core)
    if bracket:
        credit = bracket[2].strip()
        parts = re.split(r"\s+(?:&|and|with)\s+", credit, maxsplit=1, flags=re.I)
        if (len(parts) != 2 or not key(primary_artist) or key(parts[0]) != key(primary_artist)
                or not key(parts[1]) or re.search(r"\b(?:live|remix|mix|demo|acoustic|version|instrumental|edit|session|karaoke|cover|take|bootleg)\b", parts[1], re.I)):
            return None
        core = bracket[1].strip()
    if not core or "[" in core or "]" in core:
        return None
    return core


def bonus_match_core(source_artist, source_title, candidate_title, candidate_credits):
    """Exact title and exact primary catalog credit are mandatory."""
    if not candidate_credits or key(source_artist) != key(candidate_credits[0]):
        return None
    core = bonus_core(candidate_title, candidate_credits[0])
    if not core or key(core) != key(source_title):
        return None
    return core


def exact_joint_duo(source, credits):
    """Accept only a literal complete A x B catalog project, never a solo."""
    import unicodedata
    def literal(value):
        return " ".join(unicodedata.normalize("NFKC", str(value or "")).casefold().split())
    raw = literal(source)
    parts = re.split(r"\s+[x×]\s+", raw)
    return bool(len(parts) == 2 and all(len(p) >= 2 for p in parts)
                and parts[0] != parts[1] and len(credits) == 1
                and literal(credits[0]) == raw)
