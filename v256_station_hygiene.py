"""v256: station-only announcements and bounded hard-rock cautions.

Do not infer metal from unknown artists, nor ban all of Muse, Biffy Clyro
or Royal Blood. Existing global exclusions handle known metal/nu-metal.
No Spotify requests are ever used for the station-specific filtering.
"""
import re


def non_music_fragment(source, artist, title):
    a = str(artist or "").strip().casefold()
    t = str(title or "").strip().casefold()
    if not a or not t:
        return True
    # Explicit station metadata, not ordinary musical titles containing
    # "radio", "news", "commercial" or "jingle".
    if re.fullmatch(r"(?:station[ -]*)?(?:jingles?|idents?|station[ -]*ids?)[ _-]*\d*[ _-]*", t):
        return True
    station_labels = r"(?:dkfm(?:[ -]*(?:edge|classic|shoegaze(?:[ -]*radio)?))?|indie[ -]*select|gri[ -]*balkon|wbru|radio[ -]*britannia|big[ -]*sonic[ -]*heaven|dark[ -]*edge(?:[ -]*radio)?|radio[ -]*x(?:[ -]*chilled)?|vuurland|studio[ -]*brussel|ego[ -]*fm(?:[ -]*(?:rnb|r&b|chillout))?|indie[ -]*x[ -]*fm|ignore[ -]*radio(?:[ -]*shoegaze)?|radio[ -]*paradise(?:[ -]*mellow[ -]*mix)?|dream[ -]*pop[ -]*radio|post[ -]*rock[ -]*nation(?:[ -]*radio)?|alternative[ -]*radio)"
    if re.fullmatch(station_labels + r"(?:\s*[-–—:/]\s*" + station_labels + r")?[ _–—:-]*(?:station[ -]*)?(?:jingles?|idents?|ids?|promos?|sweepers?)[ _-]*\d*[ _-]*", t):
        return True
    if re.fullmatch(station_labels, a) and re.fullmatch(r"(?:station[ -]*)?(?:jingles?|idents?|ids?|promos?|sweepers?)[ _-]*\d*[ _-]*", t):
        return True
    # Exact station credits and identifiers observed in the new RadioBox feeds.
    # Restrict to source-specific identities; never blacklist music containing
    # ordinary words such as radio, signal, lounge or alternative.
    new_station_labels = {
        "radio_phenix": {"phénix", "phenix", "radio phénix", "radio phenix"},
        "flux_lounge": {"fluxfm", "flux fm", "fluxlounge", "flux lounge"},
        "flux_alternative": {"fluxfm", "flux fm", "flux radio alternative", "flux alternative"},
        "signl": {"signl", "signl radio"},
        "nicecream_red": {"nicecream.fm", "nicecream.fm red", "nicecream red", "nicecream"},
    }
    labels = new_station_labels.get(source, set())
    if a in labels:
        # These are broadcasting pseudo-artist credits, not artist-name
        # substring matches. Restrict additional blocking to station metadata.
        if (t in labels or t in {"vivons la musique autrement", "fluxlounge", "flux lounge",
                                 "flux radio alternative", "flux alternative", "red"}
                or re.fullmatch(r"(?:station[ -]*)?(?:jingles?|idents?|ids?|promos?|sweepers?|liners?)[ _-]*\d*[ _-]*", t)
                or re.search(r"\b(?:jingle|ident|station id|sweeper|you.re listening to)\b", t)):
            return True
    if labels and (a in {"live365 ad break", "advertising", "advertisement", "commercial break", "station id"}
                   or t in {"live365 ad break", "silent beep 1500ms", "commercial break", "advertisement"}):
        return True
    if source == "radio_britannia":
        return a in {"daniel roggiano", "radio britannia"} and bool(re.search(
            r"\b(?:britannia|separador|apertura|estas escuchando|estás escuchando)\b", t
        )) or a == "daniel roggiano"
    if source != "wbru":
        return False
    # WBRU exposes these exact categories as pseudo-artists for spoken clips.
    if a in {"advertising", "advertisement", "commercial", "commercials",
             "tv", "television", "news", "movies", "technology",
             "possibly podcast", "podcast", "wkrp thanksgiving", "simpsons"}:
        return True
    if a in {"gabriella", "eileen", "ben and gabriella", "a, ben cunningham, eileen"} and re.search(
            r"@iamwbru|top indie is on|best of indie and alternative|you.re listening to .?bru", t):
        return True
    # Explicit programme/podcast credit, not a word in a musical song title.
    if re.search(r"\bpodcast(?:s)?$", a) and (len(t.split()) >= 7 or "?" in t):
        return True
    # Station IDs in seven source playlists arrive as 'artist - spoken text'.
    # Require clear broadcasting vocabulary, never a generic word 'radio',
    # 'new music', 'live' or a particular musical artist.
    broadcast = re.search(
        r"\b(?:wbru|whiskey bravo romeo uniform|dj\s+|"
        r"you're listening to|you.re listening to|"
        r"this is (?:the|your)?\s*wbru|"
        r"here.s new music (?:from|on) wbru|"
        r"best of indie and alternative|"
        r"new music on wbru|"
        r"wbru suggestion box|"
        r"retro lunch)\b", t
    )
    announcer = (
        a.startswith("dj ") or a.startswith("djs ") or a.startswith("dj,")
        or a in {"a&p", "blue", "gabriella", "carolyn fox", "rex and carolyn fox",
                 "seth", "tv", "news", "movies", "technology"}
        or "ben cunningham" in a or "sean fay wolfe" in a
        or "luci" in a and "jones" in a
    )
    return bool(broadcast) and (announcer or "wbru" in t)


def britannia_heavy_caution(artist, title):
    """Skip only exact extreme/punk-metal performances, not all guitar rock.

    The global music policy is the authority for blocked heavy artists;
    this hook does not guess from artist similarity or genres.
    """
    # No blanket bans on Muse's Stockholm Syndrome, Royal Blood or Biffy:
    # the user wants more Muse and likes some heavier alternative rock.
    return False
