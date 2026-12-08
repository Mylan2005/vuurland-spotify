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


# v281: exact, independently identified catalog credits; never a URI bypass.
_V281_CREDITS = {
    ("bon iver", "roslyn (with st. vincent)"): ("Bon Iver", "Rosyln (feat. St. Vincent)"),
    ("the ocean collective", "permian / the great dying"): ("The Ocean", "Permian: The Great Dying"),
    ("the hoops", "gemini"): ("Hoops", "Gemini"),
    ("hvob", "the lack of you (aut)"): ("HVOB", "The Lack Of You"),
    ("roedelius & story", "crisscrossing"): ("Roedelius & Tim Story", "Crisscrossing"),
    ("willow", "meet me at our spot (w/ the anxiety)"): ("THE ANXIETY feat. WILLOW & Tyler Cole", "Meet Me At Our Spot"),
    ("gorillaz", "orange county (feat. tony allen, bizarrap, kara jackson, anoushka shankar)"): ("Gorillaz", "Orange County (feat. Bizarrap, Kara Jackson and Anoushka Shankar)"),
}

def v281_metadata(artist, title):
    a, t = str(artist or "").strip(), str(title or "").strip()
    exact = _V281_CREDITS.get((a.casefold(), t.casefold()))
    if exact:
        return exact
    # Short complete feature labels in either bracket style; preserve guests.
    # An ellipsis is not evidence that a guest credit is complete.
    def feature(m):
        guest = m[2].strip()
        if (not guest or re.search(r"\.{3}|…|\b(?:live|remix|mix|demo|acoustic|version|instrumental|edit|session)\b", guest, re.I)
                or re.fullmatch(r"(?:major|minor|sharp|flat)(?:\s+.*)?", guest, re.I)):
            return m[0]
        return " (feat. " + guest + ")"
    # Separate patterns ensure closing brackets agree.
    for opener, closer in ((r"\(", r"\)"), (r"\[", r"\]")):
        p = r"\s*(" + opener + r")\s*(?:f\.?|ft\.?|w/)\s+([^\[\]()]+?)\s*" + closer + r"$"
        a, t = re.sub(p, feature, a, flags=re.I), re.sub(p, feature, t, flags=re.I)
    # Exact recording label equivalence: never turn a demo into studio.
    t = re.sub(r"\s*\(\s*demo\s+version\s*\)$", " (Demo)", t, flags=re.I)
    t = re.sub(r"\s+[-–—]\s+demo\s+version$", " - Demo", t, flags=re.I)
    # Formatting only, preserve both endpoints and the intervening range.
    t = re.sub(r"\b((?:19|20)\d{2})\s+[-–—]\s+((?:19|20)\d{2})\b", r"\1-\2", t)
    return a, t


def v281_search_options(artist, title):
    """Search hints only. Never remove constraints from candidate validation."""
    a, t = str(artist).strip(), str(title).strip()
    def q(v):
        return '"' + v.replace('"', ' ').strip() + '"'
    options = []
    # Truncated explicit guests can hurt retrieval; the source remains intact.
    m = re.fullmatch(r"(.+?)\s*[\(\[]\s*(?:f\.?|feat\.?|ft\.?|featuring|w/)\s+([^\[\]()]+(?:\.\.\.|…))\s*[\)\]]", t, re.I)
    if m and len(re.sub(r"\W", "", m[1])) >= 5:
        options.append(f"artist:{q(a)} track:{q(m[1])}")
    # Article changes are search-only, never an artist identity equivalence.
    if a.casefold().startswith("the ") and len(a[4:].strip()) >= 4:
        options.append(f"artist:{q(a[4:])} track:{q(t)}")
    # Country tag may be a genuine title; search without it but do not
    # approve the result unless the independent matcher confirms identity.
    m = re.fullmatch(r"(.+?)\s+\((?:AUT|BEL|GBR|USA|CAN|AUS|NZL|NLD|DEU|FRA)\)", t)
    if m and len(re.sub(r"\W", "", m[1])) >= 5:
        options.append(f"artist:{q(a)} track:{q(m[1])}")
    return options

def v281_retry_relevant(artist, title):
    a, t = str(artist or "").strip(), str(title or "").strip()
    return v281_metadata(a, t) != (a, t) or bool(v281_search_options(a, t))

# 2026-12-07 late report: complete track-specific credits, independently sourced.
# https://open.spotify.com/track/2ZXV2PQYA8wqo8Uku9JFkG
# https://www.beatport.com/track/bad-kingdom/10140567
# https://upcdownc.bandcamp.com/album/embers
# https://post-engineering.blogspot.com/2008/10/
_DEC7_CREDITS = {
    ("justice vs. simian", "we are your friends"): ("Justice feat. Simian", "We Are Your Friends - Justice Vs Simian"),
    ("may & robot koch", "bad kingdom"): ("May The Muse feat. Robot Koch", "Bad Kingdom"),
    ("upcdowncleftcrightcabc + start", "the creeping fear"): ("Upcdownc", "The Creeping Fear"),
}

# Verified release titles are retrieval hints only, not evidence of availability.
# Buffalo Rodeo, Avalyn, Upcdownc and MANTIS: artists' Bandcamp releases.
# Glasvegas: https://open.spotify.com/album/03tIP9Yze8oqIQwfVoiFlg
# Stars: https://open.spotify.com/track/2WeaLw3AmG7Nih4EYagntB
# Stimming x Lambert: https://wordandsound.net/release/108048-KRY003-Stimming-x-Lambert--Exodus-Mini-LP180g-+MP3
_DEC7_ALBUMS = {
    ("buffalo rodeo", "compass"): "Home Videos",
    ("avalyn", "when we were nothing"): "When We Were Nothing",
    ("upcdownc", "the creeping fear"): "Embers",
    ("glasvegas", "please come back home"): "A Snowflake Fell (And It Felt Like A Kiss)",
    ("may the muse feat. robot koch", "bad kingdom"): "Gold",
    ("mantis", "malpurajo"): "Magnolia",
    ("stars", "from the night"): "No One Is Lost",
    ("stimming x lambert", "trauerweide"): "Exodus",
}

# Dec 8: exact translated radio title and verified release search hints.
# https://open.spotify.com/embed/artist/1Xl5hsislt88ijOD3EZsOY?theme=0
# https://open.spotify.com/embed/artist/17o6H1EQGD90TQxJ4pErIU
# https://varnishlapiscine.bandcamp.com/album/lets-talk
_DEC8_CREDITS = {
    # Explicit user confirmation, Dec 8; exact artist and source title only.
    ("hozier", "someone"): ("Hozier", "Someone New"),
    ("samaris", "i would come to be happy"): ("Samaris", "Ég Vildi Fegin Verða"),
}
_DEC8_ALBUMS = {
    ("hozier", "someone new"): "Hozier",
    ("samaris", "ég vildi fegin verða"): "Silkidrangar",
    ("varnish la piscine", "lets talk"): "LETS TALK",
}

# Dec 8 evening: verified releases, not proof of Spotify availability.
# https://www.metal-archives.com/albums/The_Ocean_Collective/Islands_-_Tides/55280
# https://open.spotify.com/track/3wiVjOemlYSXKWWaTcTm6n
# https://musicbrainz.org/release/d4589be6-2848-3f0b-8770-5498a4a419e6
_DEC8_EVENING_ALBUMS = {
    ("the ocean", "islands i"): "Islands / Tides",
    ("nerina pallot", "blood is blood"): "Dear Frustrated Superstar",
    ("william orbit", "bubble universe"): "Hello Waveforms",
}

def dec8_evening_retry_relevant(artist, title):
    key = (str(artist or "").strip().casefold(), str(title or "").strip().casefold())
    return key in _DEC8_EVENING_ALBUMS

def dec8_hozier_confirmed_retry(artist, title):
    return (str(artist or "").strip().casefold(), str(title or "").strip().casefold()) == ("hozier", "someone")

def dec8_retry_relevant(artist, title):
    key = (str(artist or "").strip().casefold(), str(title or "").strip().casefold())
    return key in _DEC8_CREDITS or key in _DEC8_ALBUMS

def dec7_retry_relevant(artist, title):
    key = (str(artist or "").strip().casefold(), str(title or "").strip().casefold())
    return key in _DEC7_CREDITS or key in _DEC7_ALBUMS

def catalog_metadata(artist, title):
    a, t = str(artist or "").strip(), str(title or "").strip()
    exact = _DEC8_CREDITS.get((a.casefold(), t.casefold())) or _DEC7_CREDITS.get((a.casefold(), t.casefold()))
    if exact:
        return exact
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
    return v281_metadata(*v278_metadata(a, t))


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
    # Resolve exact source credits before using the independently known album.
    a2, t2 = _DEC8_CREDITS.get(key) or _DEC7_CREDITS.get(key, (artist, title))
    album = _ALBUMS.get(key) or _DEC8_EVENING_ALBUMS.get(key) or _DEC8_ALBUMS.get((a2.casefold(), t2.casefold())) or _DEC7_ALBUMS.get((a2.casefold(), t2.casefold()))
    if (a2, t2) != (artist, title):
        artist, title = a2, t2
    # Preserve the complete candidate credits in the validator, but use the
    # primary catalog artist for album retrieval with explicit guest credits.
    if (artist.casefold(), title.casefold()) in _DEC7_ALBUMS:
        artist = re.split(r'\s+feat\.\s+', artist, maxsplit=1, flags=re.I)[0]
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
        # Search-only spelling of explicit terminal chapter numbers II-X.
        # Avoid lone Roman I (pronoun) except the verified Islands I case.
        # Never change source identity or accept a different part.
        roman = {"I":"1","II":"2","III":"3","IV":"4","V":"5",
                 "VI":"6","VII":"7","VIII":"8","IX":"9","X":"10"}
        chapter = re.fullmatch(r"(.{5,})\s+(I|II|III|IV|V|VI|VII|VIII|IX|X)", t)
        if chapter and (chapter[2] != "I" or (a.casefold(),t.casefold()) == ("the ocean","islands i")) and not re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|feat|featuring|ft)\b", t, re.I):
            options.append(f"artist:{quote(a)} track:{quote(chapter[1] + ' ' + roman[chapter[2]])}")
        # Explicit truncation: search the distinctive visible prefix without
        # requiring Spotify to index the literal ellipsis. Keep every visible
        # word and leave the existing independent candidate guards intact.
        # Plain one-word titles are NEVER expanded by this general rule.
        truncated = re.fullmatch(r"(.+?)(?:\.{3}|…)", t)
        if truncated:
            prefix = truncated[1].strip()
            words = re.findall(r"[^\W_]+", prefix, re.UNICODE)
            if (len(words) >= 4 and len("".join(words)) >= 18
                    and not re.search(r"\b(?:feat|featuring|ft|with|live|remix|mix|edit|demo|acoustic|version|session|instrumental|remaster\w*)\b", a + " " + prefix, re.I)
                    and not re.search(r"[\[\]()]", prefix)):
                options.append(f"artist:{quote(a)} {quote(prefix)}")
                options.append(f"{quote(a)} {prefix}")
        options.extend(v281_search_options(a, t))
        # Search-only apostrophe variants for unambiguous English contractions.
        # Full artist/title/edition guards still decide the candidate identity.
        if not re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|feat|featuring|ft)\b", t, re.I):
            alternate = re.sub(r"(?<=\w)['’](?=\w)", "", t)
            if alternate == t:
                contractions = {"lets": "let's", "dont": "don't", "doesnt": "doesn't",
                                "cant": "can't", "wont": "won't", "isnt": "isn't"}
                alternate = re.sub(r"\b(?:lets|dont|doesnt|cant|wont|isnt)\b",
                                   lambda m: contractions[m[0].casefold()], t, flags=re.I)
            if alternate != t:
                options.append(f"artist:{quote(a)} track:{quote(alternate)}")
        # Explicit cross credits are sometimes a single catalog artist name.
        # Search the full literal artist before trying its individual parts.
        if re.search(r"\s+(?:x|×)\s+", a, re.I):
            options.append(f"artist:{quote(a)} track:{quote(t)}")
        # Search using the primary credit and bare song only where a terminal
        # guest label is explicit. The original guest remains mandatory in
        # the caller's independent candidate validator.
        guest = re.fullmatch(r"(.+?)\s*\((?:feat\.?|ft\.?|featuring|with)\s+[^()]+\)", t, re.I)
        if guest and len(re.sub(r"\W", "", guest[1])) >= 5:
            primary = re.split(r"\s*[,;]\s*|\s+(?:feat\.?|ft\.?|featuring|x|×|&)\s+", a, maxsplit=1, flags=re.I)[0]
            options.append(f"artist:{quote(primary)} track:{quote(guest[1])}")
        # A spaced slash can be a catalog subtitle separator. Search the
        # complete alternative only; do not strip either half or approve it.
        if re.fullmatch(r"[^/]+\s+/\s+[^/]+", t) and not re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|feat|featuring|ft|remaster\w*)\b", t, re.I):
            subtitle = re.sub(r"\s+/\s+", ": ", t)
            if all(len(re.sub(r"\W", "", p)) >= 3 for p in t.split("/")):
                options.append(f"artist:{quote(a)} track:{quote(subtitle)}")
        # Final attempt only: use a distinctive prefix to retrieve candidates
        # for minor source typos. Full title/artist/version acceptance is unchanged.
        words = t.split()
        if (attempt >= 2 and len(words) >= 3 and len(re.sub(r"\W", "", " ".join(words[:-1]))) >= 10
                and len(words[-1]) >= 4 and not re.search(r"\b(?:live|remix|mix|edit|demo|acoustic|version|session|instrumental|feat|featuring|ft|remaster\w*)\b", a + " " + t, re.I)):
            options.append(f"artist:{quote(a)} {quote(' '.join(words[:-1]))}")
    return next((q for q in options if q not in seen), None)
