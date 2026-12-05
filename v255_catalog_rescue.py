"""v255: documented Spotify catalog variants; no match or URI is auto-approved.

Only reuses an existing later search slot to target known source albums.
The existing normal matcher still checks artist, exact song, edition, market.
"""

import re

# Exact source/catalog pairs independently checked 2026-12-05. No track IDs
# are whitelisted, no guest is discarded, and no alternate recording is approved.
_V278_CORRECTIONS = {
    ("cocteau twins", "glass candle grenads"): ("Cocteau Twins", "Glass Candle Grenades"),
    ("rhye", "a white shade of pale"): ("Rhye", "A Whiter Shade Of Pale - Recorded at Spotify Studios NYC"),
    ("chris carter's chemistry lessons volume one", "blissters"): ("Chris Carter", "Blissters"),
    ("solal feat. sam bush & melonie cannon", "psycho girls & psycow boys (haaksman & haaksman remix)"): (
        "Philippe Cohen Solal feat. Melanie Cannon & Sam Bush", "Psycho Girls & Psycow Boys (Haaksman & Haaksman Remix)"),
    ("secrets of the third planet/s3p", "здесь"): ("Secrets of the third Planet", "Здесь"),
}


def repeated_track_index(artist, title):
    """Remove a bounded track index only when followed by the COMPLETE artist.

    Keep every character of the actual recording title, including editions.
    Never strip a lone number, an artist substring, or an arbitrary prefix.
    """
    a, t = str(artist or "").strip(), str(title or "").strip()
    if len(a) < 3:
        return None
    m = re.fullmatch(r"(?:0[1-9]|[1-9][0-9])\s+" + re.escape(a) + r"\s+(.+)", t, re.I)
    if not m:
        return None
    core = m[1].strip()
    return core if len(re.sub(r"\W", "", core)) >= 5 else None


def v278_metadata(artist, title):
    a, t = str(artist or "").strip(), str(title or "").strip()
    return _V278_CORRECTIONS.get((a.casefold(), t.casefold()), (a, repeated_track_index(a, t) or t))


def catalog_metadata(artist, title):
    a, t = str(artist or "").strip(), str(title or "").strip()
    if (a.casefold(), t.casefold()) == (
        "martin kohlstedt", "ell (christian löffler rework)"
    ):
        return a, "ELL - Christian Loeffler Rework"
    # Public Spotify track confirms the official title is One Day Like This,
    # never "On a Day Like This". No similar title is generalized.
    if (a.casefold(), t.casefold()) == ("elbow", "on a day like this"):
        return a, "One Day Like This"
    # Preserve the exact edit: this is not the original or extended remix.
    if (a.casefold(), t.casefold()) == (
        "chicane vs. natasha bedingfield", "bruised water (michael woods edit)"
    ):
        return "Chicane feat. Natasha Bedingfield", "Bruised Water - Michael Woods Edit"
    return v278_metadata(a, t)


# Spotify's album pages confirm these exact studio recordings.
_ALBUMS = {
    ("curve", "chinese burn"): "Come Clean",
    ("palace brothers", "you will miss me when i burn"): "Days in the Wake",
    ("beady eye", "for anyone"): "Different Gear, Still Speeding",
    ("cocteau twins", "glass candle grenades"): "Head Over Heels",
    ("kenny beats", "last words"): "LOUIE",
    ("chris carter", "blissters"): "Chemistry Lessons Volume 1",
    ("rhye", "a whiter shade of pale - recorded at spotify studios nyc"): "Spotify Singles",
}


def safe_catalog_album_query(artist, title, variant):
    if int(variant or 0) < 1:
        return None
    artist, title = v278_metadata(artist, title)
    key = (artist.casefold(), title.casefold())
    album = _ALBUMS.get(key)
    if not album:
        return None
    # Artist and song must still pass local full matcher. Single search call.
    a, t = (str(value or "").replace('"', ' ').strip() for value in (artist, title))
    return f'"{a}" "{t}" "{album}"'


def catalog_verified_retry(artist, title):
    a, t = str(artist or "").strip(), str(title or "").strip()
    return (a.casefold(), t.casefold()) in _ALBUMS or catalog_metadata(a, t) != (a, t)


def final_search_hint(artist, title, state, attempt, *, protected=False):
    """Spend an existing retry on a distinct search; never accept a candidate here."""
    if attempt < 1:
        return None
    a, t = str(artist).strip(), str(title).strip()
    seen = set(state.get("queries", [])) | set(state.get("v272_queries", []))
    def quote(v):
        return '"' + v.replace('"', ' ').strip() + '"'
    options = []
    album = safe_catalog_album_query(a, t, attempt)
    if album:
        options.append(album)
    if not protected:
        # Explicit cross credits are sometimes a single catalog artist name.
        # Search the full literal artist before trying its individual parts.
        if re.search(r"\s+(?:x|×)\s+", a, re.I):
            options.append(f"artist:{quote(a)} track:{quote(t)}")
        # Search using the primary credit and bare song only where a terminal
        # guest label is explicit. The original guest remains mandatory in
        # the caller's independent candidate validator.
        guest = re.fullmatch(r"(.+?)\s*\((?:feat\.?|ft\.?|featuring)\s+[^()]+\)", t, re.I)
        if guest and len(re.sub(r"\W", "", guest[1])) >= 5:
            primary = re.split(r"\s*[,;]\s*|\s+(?:feat\.?|ft\.?|featuring|x|×|&)\s+", a, maxsplit=1, flags=re.I)[0]
            options.append(f"artist:{quote(primary)} track:{quote(guest[1])}")
        # Final attempt only: use a distinctive prefix to retrieve candidates
        # for minor source typos. Full title/artist/version acceptance is unchanged.
        words = t.split()
        if (attempt >= 2 and len(words) >= 3 and len(re.sub(r"\W", "", " ".join(words[:-1]))) >= 10
                and len(words[-1]) >= 4 and not re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|feat|featuring|ft|remaster\w*)\b", a + " " + t, re.I)):
            options.append(f"artist:{quote(a)} {quote(' '.join(words[:-1]))}")
    return next((q for q in options if q not in seen), None)
