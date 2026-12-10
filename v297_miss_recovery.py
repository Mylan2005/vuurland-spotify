"""V297: independently verified artist renames and precise catalog typography."""
import re
from v263_matcher_core import identity

# Documented artist-wide renames; preserve any explicitly named guests.
RENAMES={
    "easy life":"hard life", # ITV, 2024-06-12; Universal Music
    "ohmme":"Finom", # WBEZ, 2024-05-24
    "jakob ogawa":"Jakob", # artist's former name, You Might Be Sleeping
}
# Short/ambiguous artist names must NEVER be mapped across their whole catalog.
EXACT={
    ("q","garage rooftop"):("Q Marsden","Garage Rooftop"),
    ("q","take me where your heart is"):("Q Marsden","Take Me Where Your Heart Is"),
    ("adorable","crash site"):("Adorable","Crash Sight"),
    ("yaya bay","alright"):("Yaya Bey","alright"),
}

def metadata(artist,title):
    a,t=str(artist).strip(),str(title).strip()
    if (a.casefold(),t.casefold()) in EXACT:
        a,t=EXACT[a.casefold(),t.casefold()]
    else:
        m=re.fullmatch(r"(.+?)(\s+(?:feat\.?|ft\.?|featuring)\s+.+)?",a,re.I)
        if m and m[1].casefold() in RENAMES:
            a=RENAMES[m[1].casefold()]+(m[2] or "")
    return a,version_typography(t)

def version_typography(title):
    # Spotify sometimes emits "Song - [Alternative Version]". Only normalize
    # delimiter syntax; keep the complete specific version label intact.
    return re.sub(r"\s+[-–—]\s+\[([^\[\]()]+?\s+version)\]\s*$",r" (\1)",str(title),flags=re.I)

def track_index(title):
    # Retrieval-only: explicit zero-padded ordinal plus dot; never remove a
    # year, decimal, part, or ordinary leading number from validation.
    m=re.fullmatch(r"0[1-9]\.\s+(.{4,})",str(title).strip())
    return m[1] if m else None

def query(artist,title,state,attempt):
    core=track_index(title)
    if attempt<1 or not core:
        return None
    a=artist.replace('"',' ').strip()
    t=core.replace('"',' ').strip()
    q=f'artist:"{a}" track:"{t}"'
    return q if q not in state.get("queries",[]) else None

def retry_relevant(artist,title):
    return metadata(artist,title)!=(artist,title) or bool(track_index(title))

# V304: conservative radio metadata cleanup and retrieval for lengthy titles.
# Only verified name corrections are acceptance aliases; never learn from a
# single fuzzy candidate. The original source key remains in the queue.
def _one_edit(a,b):
    if min(len(a),len(b)) < 6 or abs(len(a)-len(b)) > 1:
        return False
    if len(a)==len(b):
        diffs=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
        return len(diffs)==1 or (len(diffs)==2 and diffs[1]==diffs[0]+1
            and a[diffs[0]]==b[diffs[1]] and a[diffs[1]]==b[diffs[0]])
    if len(a)>len(b):
        a,b=b,a
    return any(b[:i]+b[i+1:]==a for i in range(len(b)))

_EDITION = re.compile(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|remaster\w*|feat|featuring|ft|karaoke|cover|tribute|medley|part|pt|take|reprise)\b",re.I)

def duplicate_prefix(artist,title):
    # A redundant artist field separated by a spaced dash. Exact name or
    # one typographical edit on a sufficiently long name; no guest removal.
    a,t=str(artist).strip(),str(title).strip()
    if re.search(r"\b(?:feat|ft|featuring|with|vs)\b|[&,;/]",a,re.I):
        return None
    m=re.fullmatch(r"(.+?)\s+[-–—]\s+(.+)",t)
    if not m or _EDITION.search(m[1]) or len(identity(m[2]))<5:
        return None
    x,y=identity(a),identity(m[1])
    if len(x)>=5 and (x==y or _one_edit(x,y)):
        return m[2].strip()
    return None

def radio_metadata(artist,title):
    a,t=str(artist).strip(),str(title).strip()
    # Official Willowbank track listing corroborates this exact correction.
    if (a.casefold(),t.casefold())==("yumi zooma","december"):
        a="Yumi Zouma"
    return a,duplicate_prefix(a,t) or t

def _long_phrase(title):
    t=str(title).strip()
    words=re.findall(r"[^\W_]+(?:['’][^\W_]+)?",t,re.UNICODE)
    if len(words)<10 or len(t)<65 or _EDITION.search(t):
        return None
    # Short search phrase ONLY. The full title remains the acceptance target.
    return " ".join(words[:8])

def _comma_clauses(title):
    t=str(title).strip()
    if t.count(",")!=1 or _EDITION.search(t):
        return None
    left,right=(x.strip() for x in t.split(",",1))
    if min(len(left.split()),len(right.split()))<3 or min(len(identity(left)),len(identity(right)))<9:
        return None
    # Two substantial clauses; only retrieval, no title-equivalence override.
    return left,right

def radio_query(artist,title,state,attempt,protected=False):
    if attempt<1 or protected:
        return None
    a,t=radio_metadata(artist,title)
    if _EDITION.search(a+" "+t):
        return None
    def q(s): return '"'+str(s).replace('"',' ').strip()+'"'
    options=[]
    phrase=_long_phrase(t)
    if phrase:
        options.extend([f'artist:{q(a)} {q(phrase)}', f'{q(a)} {phrase}',
                        f'artist:{q(a)} track:{q(phrase)}'])
    clauses=_comma_clauses(t)
    if clauses:
        left,right=clauses
        options.extend([f'artist:{q(a)} {q(left)} {q(right)}',
                        f'artist:{q(a)} track:{q(left+" & "+right)}',
                        f'artist:{q(a)} {q(left)}'])
    if duplicate_prefix(artist,title):
        options.append(f'artist:{q(a)} track:{q(t)}')
    seen={" ".join(str(x).casefold().split()) for x in state.get("queries",[])}
    return next((x for x in options if " ".join(x.casefold().split()) not in seen),None)

def radio_retry_relevant(artist,title):
    return radio_metadata(artist,title)!=(artist,title) or bool(_long_phrase(title) or _comma_clauses(title))
