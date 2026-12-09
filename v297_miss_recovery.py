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
