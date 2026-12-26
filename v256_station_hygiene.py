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
    # Exact station metadata in the public playlists; no genre/artist policy.
    if source in {"radio_art_ambient", "radio_art_ambient_piano"}:
        if a == "radio art" or (a == "download our free" and t == "mobile application"):
            return True
    if source == "nicecream_green" and a in {"nicecream.fm", "nicecream fm", "nicecream"}:
        return True
    if source == "radio_80s80s_darkwave" and (a in {"80s80s dark wave", "80s80s darkwave", "80s80s"} or t == "80s80s dark wave"):
        return True
    # IndieXL's published playlists also list complete radio programmes under
    # their presenters, which are not individual tracks. The same guard runs
    # for incoming rows, the queue and pre-match checks.
    if source == "radio_indiexl":
        if a in {"indiexl", "het radionieuws", "durf te ontdekken, luister indiexl"} or t == "durf te ontdekken, luister indiexl":
            return True
        if a == "peter dekkers" and re.fullmatch(r"indee2000\s*[ab]?", t):
            return True
        if a in {"rene paymans", "rené paymans"} and t in {"de platenkast", "de platenkast live"}:
            return True
    # Explicit non-music credits from the newly enabled laut.fm stations.
    if source in {"laut_fm_a_motionradio", "laut_fm_the_clash_of_music", "laut_fm_schneeweissfm"}:
        if re.search(r"\(radio\s+jingle\)\s*$", t):
            return True
        if a in {"laut.fm", "laut fm"} and t in {"nachrichten & wetter", "nachrichten und wetter", "nachrichten", "wetter", "werbung"}:
            return True
    # laut.fm station end-of-year bumpers: official/public metadata shows
    # the same "Danke <year>" marker under several station identities.
    # Match the exact station credit, not a genuine song named Danke.
    if re.fullmatch(r"danke\s+(?:19|20)\d{2}", t):
        if a in {"1000 e", "1000-e", "1000e"} and source in {None, "laut_fm_1000_e"}:
            return True
        if isinstance(source, str) and source.startswith("laut_fm_"):
            compact = lambda value: re.sub(r"[^a-z0-9]+", "", value.casefold())
            if compact(a) == compact(source[len("laut_fm_"):]):
                return True
    # Station-only credits verified in public radio listings.
    if source == "rosa_scotia_radio" and a == "rosa scotia radio":
        if re.fullmatch(r"station\s+id\s*\d*", t):
            return True
    if source == "laut_fm_rockthefolk" and a == "rtf":
        if t.startswith("das musikradio") or t in {"musik mit charakter", "so macht musik spaß"}:
            return True
    # v303: Morow's actual RadioBox station liners and promo credits.
    # No music genre, artist or recording-type bans are introduced here.
    if source == "morow_fm":
        if "jingle" in a or re.search(r"\bjingles?\b", t):
            return True
        if re.match(r"^liner(?:\b|[-_])", a) or re.match(r"^liner(?:\b|[-_])", t):
            return True
        if a in {"porcu", "pos", "mysteryhuis", "n m resonance", "nmresonance",
                 "upg long", "donate", "power 2", "pete trewavas", "sb2"}:
            if a == t or a in {"sb2", "mysteryhuis", "upg long", "donate", "power 2"}:
                return True
        if re.search(r"\bmor+ow\b", a) and (a == t or re.search(
                r"\b(?:radio|sing|edit|anthem|power play|shotgun|fresh music|short cut|listen|music|jingle)\b", a + " " + t)):
            return True
        if a == t and ("morow" in a or "prog radio" in a):
            return True
        if (a, t) in {("listen to", "morow"), ("john wetton morow", "john wetton morow")}:
            return True

    # Exact station credits and identifiers observed in the new RadioBox feeds.
    # Restrict to source-specific identities; never blacklist music containing
    # ordinary words such as radio, signal, lounge or alternative.
    new_station_labels = {
        "radio_phenix": {"phénix", "phenix", "radio phénix", "radio phenix"},
        "flux_lounge": {"fluxfm", "flux fm", "fluxlounge", "flux lounge"},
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
