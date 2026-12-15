"""Independent radio metadata evidence for query-only matcher adaptation.

Learn alternate spellings from the public Duyster archive and already fetched
radio tracklists. No Spotify result, user playlist, cache, API call, model
training, acceptance rule or persistent learned state is involved.
"""
import csv
import re
import unicodedata
from pathlib import Path

ARCHIVE = Path(__file__).with_name("duyster_archief_uniek.csv")
_MAX_ROWS = 30000
_PROTECTED = re.compile(
    r"\b(?:feat|featuring|ft|with|remix|mix|live|acoustic|demo|instrumental|edit|version|session|remaster\w*|karaoke|cover|reprise)\b",
    re.I,
)
_INDEX = {}

def _clean(value):
    return " ".join(str(value).strip().split())

def _tokens(value):
    s = unicodedata.normalize("NFKD", value.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return tuple(re.findall(r"[^\W_]+", s, re.UNICODE))

def _identity(artist, title):
    a,t = _tokens(artist), _tokens(title)
    # Preserve complete ordered words and numeric tokens. No guessed
    # translations, title shortening, artist aliases or edit distance.
    if sum(map(len,a)) < 3 or sum(map(len,t)) < 5:
        return None
    if _PROTECTED.search(artist+" "+title) or re.search(r"[&;/×]",artist):
        return None
    return a,t

def _observe(index, artist, title, source):
    if not isinstance(artist,str) or not isinstance(title,str):
        return
    a,t = _clean(artist), _clean(title)
    if not a or not t or len(a)>150 or len(t)>300:
        return
    key = _identity(a,t)
    if key is None:
        return
    pair = (a,t)
    index.setdefault(key, {}).setdefault(pair,set()).add(source)

def refresh(sources, archive=ARCHIVE):
    """Refresh solely from independent public radio observations."""
    global _INDEX
    index = {}
    if archive is not None:
        try:
            with Path(archive).open(encoding="utf-8-sig",newline="") as stream:
                for n,row in enumerate(csv.DictReader(stream)):
                    if n >= _MAX_ROWS:
                        break
                    _observe(index,row.get("artist"),row.get("title"),"duyster")
        except (OSError, UnicodeError, csv.Error):
            # A missing archive does not prevent live-radio operation.
            pass
    for station in sources:
        if not isinstance(station,dict):
            continue
        sid = station.get("id")
        if not isinstance(sid,str) or not sid:
            continue
        for row in station.get("tracks",[]) or []:
            if isinstance(row,(tuple,list)) and len(row)>=2:
                _observe(index,row[0],row[1],sid)
    _INDEX = index
    return sum(len(variants)>1 for variants in index.values())

def _query_key(query):
    return " ".join(unicodedata.normalize("NFC",str(query)).casefold().split())

def query(artist,title,state,attempt,protected=False):
    """Use a different independently observed spelling on an existing retry."""
    if attempt < 1 or protected:
        return None
    a,t = _clean(artist),_clean(title)
    key = _identity(a,t)
    if key is None:
        return None
    variants = _INDEX.get(key,{})
    seen = {_query_key(q) for q in state.get("queries",[])}
    seen.update(_query_key(q) for q in state.get("v272_queries",[]))
    def quoted(s):
        return '"'+s.replace('"',' ').strip()+'"'
    for (other_a,other_t), stations in sorted(variants.items(),key=lambda item:(-len(item[1]),item[0])):
        # Case/spacing alone isn't a useful alternative.
        if (other_a.casefold(),other_t.casefold()) == (a.casefold(),t.casefold()):
            continue
        candidate = f"artist:{quoted(other_a)} track:{quoted(other_t)}"
        if _query_key(candidate) not in seen:
            return candidate
    return None
