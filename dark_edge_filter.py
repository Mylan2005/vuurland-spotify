"""Dark Edge-bronfilter: laat onbekende ontdekkingen toe, zonder extra Spotify-calls.

Geen gesloten lijst met goedgekeurde artiesten. De 35 resterende
gebruikersafkeuringen (zonder The Chemical Brothers) en zeven verboden
artiesten inclusief Avicii gelden nu voor alle bronnen. Dit is geen audio-taaldetectie:
RadioBox levert alleen artiest en titel; Duitstalige zang wordt apart tegengehouden.
"""
import re
import unicodedata

# Exacte volledige artiest of expliciete gast; nooit een substringfilter.
# Zes uitgesloten pop-/danceartiesten plus Avicii; Chemical Brothers welkom.
# Via vuurland_music_policy ook van kracht voor alle andere bronnen.
DARK_EDGE_BLOCKED_ARTISTS = frozenset({
    "avicii", "disclosure", "tones and i",
    "sam smith", "dua lipa", "oakenfold", "paul oakenfold", "kylie minogue",
    "lambrini girls",
    # Explicit user preference, 2026-12-05; inherited by all other sources.
    "fat dog",
    # Expliciete gebruikersuitsluiting, 2026-12-24: alle bronnen.
    "beastie boys", "the beastie boys",
    "the prodigy",  # Owner feedback: all future source additions, not the distinct rapper Prodigy.
})

# v313: owner feedback 2026-12-15. Small, explicit taste exclusions across
# every source, including the two anchor programmes. No inferred genre,
# artist popularity, language or nationality; no blanket hip-hop ban.
# De La Soul is directly rejected by the owner; the other exact identities
# implement the requested stricter classic-rap/punk policy.
# A guest credit on a different main artist is NOT sufficient to reject.
TASTE_CORE_EXCLUDED_PRIMARY = frozenset({
    "de la soul",
    "the vandals", "vandals",
    "run d m c", "run dmc", "rundmc",
    "public enemy",
    "n w a", "nwa",
    "dyscordia",  # Owner correction: melodic/power metal act does not fit.
})


# Gebruikerskeuzes uit de zes weekoverzichten (11-11-2026): 35 verboden tracks.
# The Chemical Brothers - Hey Boy Hey Girl is uitdrukkelijk WEL toegestaan.
# Bewaar artiest én titel; geen algemeen genreverbod of landfilter.
# Schrijfvarianten (accenten, leestekens, spatiering) worden genormaliseerd.
DARK_EDGE_USER_BLOCKED_TRACKS = (
    ("Alexandru Andrieș", "Cea mai frumoasa zi"),
    ("Byron", "Granița-n răniță"),
    ("Eyedrops", "Culori Uitate"),
    ("Eyedrops", "Păstrează-mi calmul"),
    ("Firma", "Două suflete"),
    ("Grimus", "Privește-mă"),
    ("Jurjak", "Inima de piatră"),
    ("Jurjak", "Vântul"),
    ("Kumm", "Să Nu Spui Nimănui"),
    ("Omul cu Șobolani", "(dez)Orientat"),
    ("Omul cu Șobolani vs. Michi", "Dezorientat"),
    ("Robin and the Backstabbers", "Muzica în cântece"),
    ("Robin and the Backstabbers", "Sat După Sat"),
    ("Robin and the Backstabbers", "Soare Cu Dinți"),
    ("Robin and the Backstabbers", "Vânătoarea Regală"),
    ("Snails", "Nu-mi pasă"),
    ("Șuie Paparude", "Cea mai bună zi"),
    ("The Mono Jacks", "Un sfert de secundă"),
    ("Toulouse Lautrec", "Te spun"),
    ("Travka", "Soare răsare"),
    ("Urma", "Cine iubește și lasă"),
    ("Vita de Vie", "Haihui"),
    ("Vita de Vie", "Varză"),
    ("Gojira & Planet H feat. Robin", "Regele Verii"),
    ("Alternosfera", "Muta"),
    ("Ana Coman", "Contratimp"),
    ("Eyedrops", "Bicicleta"),
    ("Kumm", "Morsa"),
    ("The Mono Jacks", "Drumul"),
    ("Disclosure feat. Eliza Doolittle", "You & Me (Flume remix)"),
    ("Tones and I", "Dance Monkey"),
    ("Sam Smith", "Too Good at Goodbyes"),
    ("Dua Lipa", "Be The One"),
    ("Oakenfold", "Starry Eyed Surprise"),
    ("Kylie Minogue", "I Believe in You (Mylo Vocal Mix)"),
)


# Bevestigd Roemeenstalige opnames blijven geweerd.
DARK_EDGE_BLOCKED_RECORDINGS = frozenset({
    # Confirmed German-language recording observed 2026-12-08; no artist-wide ban.
    ("peter fox", "alles neu"),
    ("travka", "distante"),
    ("grimus", "priveste-ma"),
})

_ROMANIAN_TITLE_PATTERNS = (
    r"\b(?:culori\s+uitate|floare\s+de\s+maidan|povestea|iubirea|iubesc|dragostea|noaptea|sufletul|pastreaza|dezorientat|zilele|ploile|vantul)\b",
    r"\b(?:cea|cel)\s+mai\b",
    r"\bpriveste\s+ma\b",
    r"\b(?:nu|sa)\s+(?:mai|stiu|vreau|pot|pleci|iubesti)\b",
    r"\b(?:te|ma)\s+(?:iubesc|iubesti|astept|doare)\b",
    r"\b(?:inima|ochii|sufletul|viata|iubirea)\s+(?:mea|ta|noastra|tai)\b",
    r"\b(?:fara|langa|pana)\s+(?:tine|mine|noi|sfarsit)\b",
    r"\b(?:sat\s+dupa\s+sat|ploile\s+nu\s+vin|vantul)\b",
)


def _key(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return " ".join(value.split())


def _song_key(value):
    # Titelvergelijking; verwijder zero-width tekens en onschuldige interpunctie.
    value = _key(str(value).replace("\u200b", "").replace("\ufeff", ""))
    return " ".join(re.findall(r"[^\W_]+", value, flags=re.UNICODE))


# Owner preference, 25 Dec: Drake's singing-led R&B, not his whole
# hip-hop catalog. Exact title list, no genre guessing from an artist name.
_DRAKE_RNB_TRACKS = frozenset({
    "marvins room", "jungle", "hold on were going home", "feel no ways",
    "fire and desire", "teenage fever", "passionfruit", "find your love",
    "shot for me", "doing it wrong", "trust issues", "girls love beyonce",
    "days in the east", "not you too", "liability", "bahamas promises",
    "tried our best", "slime you out", "members only", "since way back",
    "ceces interlude", "brias interlude", "my side", "the motion",
})

def drake_primary_credit(artist):
    a = _key(artist)
    # Exact first credit with an explicit collaborator separator; not
    # another artist named Drake Bell and not a guest on someone else's song.
    return a == "drake" or bool(re.match(
        r"^drake(?:\s*(?:&|,|/)\s*|\s+(?:and|x|feat\.?|ft\.?|featuring|with)\s+|\s*\(\s*(?:feat\.?|ft\.?)\s+).+", a))

def drake_rnb_track_allowed(artist,title):
    if not drake_primary_credit(artist):
        return False
    raw=_key(title)
    if re.search(r"\b(?:live|remix|mix|demo|acoustic|instrumental|edit|version)\b",raw):
        return False
    # Only a final explicit guest credit may be removed; a live, remix or
    # other performance suffix is never treated as the original.
    raw=re.sub(r"\s*\(\s*(?:feat\.?|ft\.?|featuring)\s+[^()]+\)\s*$","",raw)
    raw=re.sub(r"\s+(?:feat\.?|ft\.?|featuring)\s+[^()]+$","",raw)
    raw=raw.replace("’","").replace("'","").replace("&"," and ")
    return _song_key(raw) in _DRAKE_RNB_TRACKS


# Owner-approved atmospheric side of these two artists, not a way to
# enable the whole trap catalog. Exact title identities only.
_MELODIC_TRAVIS = frozenset({
    "astrothunder", "skeletons", "stop trying to be god", "coffee bean",
    "rip screw", "drugs you should try it", "impossible", "what to do",
    "parasail", "telekinesis",
})
_MELODIC_DON = frozenset({
    "swangin on westheimer", "euphoria", "no idea", "drugs n hella melodies",
    "drugs and hella melodies", "you", "company", "company pt 2",
    "company pt 3", "xscape",
})

def melodic_primary_credit(artist):
    a=_key(artist)
    for name in ("travis scott","don toliver"):
        if a==name or re.match(
                r"^"+re.escape(name)+r"(?:\s*(?:&|,|/)\s*|\s+(?:and|x|feat\.?|ft\.?|featuring|with)\s+|\s*\(\s*(?:feat\.?|ft\.?)\s+).+",a):
            return name
    return None

def melodic_track_allowed(artist,title):
    primary=melodic_primary_credit(artist)
    if not primary:
        return False
    raw=_key(title)
    if re.search(r"\b(?:live|remix|mix|demo|acoustic|instrumental|edit|version)\b",raw):
        return False
    raw=re.sub(r"\s*\(\s*(?:feat\.?|ft\.?|featuring)\s+[^()]+\)\s*$","",raw)
    raw=re.sub(r"\s+(?:feat\.?|ft\.?|featuring)\s+[^()]+$","",raw)
    raw=raw.replace("’","").replace("'","").replace("&"," and ")
    return _song_key(raw) in (_MELODIC_TRAVIS if primary=="travis scott" else _MELODIC_DON)



# Owner review, 25 Dec: the older all-or-nothing artist exclusions were too
# broad for mellow alternative rock, melodic post-hardcore and electronica.
# Only these reviewed title identities are exceptions, not entire catalogs.
_REVIEWED_ALTERNATIVE_TRACKS = {
    "blink-182": frozenset(["adams song","i miss you","stay together for the kids","down","always","asthenia","not now","all of this","after midnight","even if she falls"]),
    "turnstile": frozenset(["alien love call","underwater boi","mystery","new heart design","lonely dezires","never enough","i care","seein stars","look out for me","slowdive"]),
    "green day": frozenset(["boulevard of broken dreams","wake me up when september ends","good riddance time of your life","21 guns","macys day parade","last night on earth","whatsername","restless heart syndrome"]),
    "the clash": frozenset(["london calling","the guns of brixton","straight to hell","lost in the supermarket","train in vain","spanish bombs","the magnificent seven"]),
    "linkin park": frozenset(["shadow of the day","leave out all the rest","breaking the habit","my december","waiting for the end","roads untraveled","the messenger","one more light","numb","in the end","iridescent"]),
    "disclosure": frozenset(["help me lose my mind","white noise","magnets","holding on","nocturnal","when a fire starts to burn","f for you"]),
    "sprints": frozenset(["literary mind","shadow of a doubt","a wreck a mess","ticking"]),
    "a place to bury strangers": frozenset(["keep slipping away","in your heart","i live my life to stand in the shadow of your heart","i lived my life to stand in the shadow of your heart","everything always goes wrong"]),
}
# Known collaborator credits for the reviewed recordings only. An unknown
# guest never grants permission to bypass an artist exclusion.
_REVIEWED_ALTERNATIVE_GUESTS = {
    ("blink-182", "all of this"): {"robert smith"},
    ("turnstile", "alien love call"): {"blood orange"},
    ("turnstile", "lonely dezires"): {"blood orange"},
    ("disclosure", "help me lose my mind"): {"london grammar"},
    ("disclosure", "white noise"): {"alunageorge"},
    ("disclosure", "magnets"): {"lorde"},
    ("disclosure", "holding on"): {"gregory porter"},
    ("disclosure", "nocturnal"): {"the weeknd"},
}
_REVIEWED_CREDIT_SEPARATOR = r"\s*\(\s*(?:feat\.?|ft\.?|featuring|with)\s+|\s+(?:feat\.?|ft\.?|featuring|with|x|and)\s+|\s*(?:&|,|/)\s*"


def _reviewed_credit_parts(artist):
    return [p.strip(" ()[]") for p in re.split(_REVIEWED_CREDIT_SEPARATOR, _key(artist)) if p.strip(" ()[]")]


def reviewed_alternative_primary(artist):
    parts = _reviewed_credit_parts(artist)
    if not parts:
        return None
    primary = {"blink 182": "blink-182", "blink182": "blink-182"}.get(parts[0], parts[0])
    return primary if primary in _REVIEWED_ALTERNATIVE_TRACKS else None


def reviewed_alternative_allowed(artist, title):
    primary = reviewed_alternative_primary(artist)
    if primary is None:
        return False
    raw = _key(title)
    # A named remaster is the same recording for taste purposes. Never
    # strip live, remix, cover, demo, edit or arbitrary version labels.
    raw = re.sub(r"(?:\s*[\[(]\s*(?:(?:19|20)\d{2}\s+)?remaster(?:ed)?(?:\s+(?:version|(?:19|20)\d{2}))?\s*[\])]\s*$|\s+[-–—]\s+(?:(?:19|20)\d{2}\s+)?remaster(?:ed)?(?:\s+(?:version|(?:19|20)\d{2}))?\s*$)", "", raw)
    title_guests = []
    guest = re.search(r"\s*\(\s*(?:feat\.?|ft\.?|featuring|with)\s+([^()]+)\)\s*$|\s+(?:feat\.?|ft\.?|featuring|with)\s+(.+)$", raw)
    if guest:
        title_guests = [p.strip(" ()[]") for p in re.split(_REVIEWED_CREDIT_SEPARATOR, next(g for g in guest.groups() if g is not None))]
        raw = raw[:guest.start()].strip()
    key = _song_key(raw.replace("'", "").replace("’", ""))
    if key not in _REVIEWED_ALTERNATIVE_TRACKS[primary]:
        return False
    guests = _reviewed_credit_parts(artist)[1:] + title_guests
    return all(g in _REVIEWED_ALTERNATIVE_GUESTS.get((primary, key), set()) for g in guests)


DARK_EDGE_USER_BLOCKED_KEYS = frozenset(
    (_song_key(artist), _song_key(title))
    for artist, title in DARK_EDGE_USER_BLOCKED_TRACKS
)


def _is_user_blocked_track(artist, title):
    a, t = _song_key(artist), _song_key(title)
    if (a, t) in DARK_EDGE_USER_BLOCKED_KEYS:
        return True
    # Met of zonder een expliciete versieaanduiding zoals (Live)/(Remaster).
    # Alleen voor de exacte uitgesloten track; geen andere liedjes blokkeren.
    if a == "grimus" and re.match(r"^priveste ma(?:\b|$)", t):
        return True
    if a in ("omul cu sobolani", "omul cu sobolani vs michi") and re.match(
        r"^(?:dez orientat|dezorientat)(?:\b|$)", t
    ):
        return True
    return False


def dark_edge_reject_reason(artist, title):
    """None = bronacceptatie; overige globale taal-/muziekregels gelden later."""
    a = _key(artist)
    t = _key(title)
    if not a or not t:
        return "lege artiest/titel"
    # Keep whole band identities intact, and interpret only explicit guest
    # markers as a primary artist boundary. Never guess based on substrings.
    primary = re.split(
        r"\s*\(\s*(?:feat\.?|ft\.?|featuring|with)\s+|\s+(?:feat\.?|ft\.?|featuring|with)\s+",
        a, maxsplit=1, flags=re.I,
    )[0].strip()
    reviewed = reviewed_alternative_primary(artist)
    if reviewed and not reviewed_alternative_allowed(artist, title):
        return "gebruikersvoorkeur: alleen geselecteerde alternatieve opnames"
    if drake_primary_credit(artist) and not drake_rnb_track_allowed(artist,title):
        return "gebruikersvoorkeur: Drake alleen geselecteerde R&B-opnames"
    if melodic_primary_credit(artist) and not melodic_track_allowed(artist,title):
        return "gebruikersvoorkeur: Travis Scott/Don Toliver alleen geselecteerde sfeervolle opnames"
    if _song_key(primary) in TASTE_CORE_EXCLUDED_PRIMARY:
        return "geblokkeerde dance-/EDM-, punk-/metalartiest of persoonlijke uitzondering"
    if _song_key(artist) == "brutus" and re.match(r"^all along(?:$| (?:live|remaster(?:ed)?|radio edit|album version)(?:\b|$))", _song_key(title)):
        return "gebruikerskeuze: expliciet uitgesloten opname"
    if _is_user_blocked_track(artist, title):
        return "gebruikerskeuze: expliciet uitgesloten opname"


    # Oudere opnames met accentverschillen en een Live-suffix eveneens weren.
    normalized_title = " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())
    if a == "grimus" and re.match(r"^priveste\s+ma(?:\b|$)", normalized_title):
        return "bevestigd Roemeenstalige opname"
    if (a, t) in DARK_EDGE_BLOCKED_RECORDINGS:
        return "expliciet uitgesloten opname"
    if a == "peter fox" and re.match(r"^alles neu(?:\s*\(|\s+[-–—]\s+)", t):
        return "bevestigd Duitstalige opname"

    # Explicit feat./ft./featuring/with, also within parentheses.
    # 'Sam Smiths' is not 'Sam Smith' and may safely pass.
    credits = re.sub(r"\(\s*(?=(?:feat\.?|ft\.?|featuring|with)\s+)", " ", a)
    credited = [
        part.strip(" ()[]") for part in re.split(
            r"\s+(?:feat\.?|ft\.?|featuring|with)\s+|\s*(?:&|,)\s*", credits
        ) if part.strip(" ()[]")
    ]
    if (a in DARK_EDGE_BLOCKED_ARTISTS and a != reviewed) or any(
        name in DARK_EDGE_BLOCKED_ARTISTS and not (i == 0 and name == reviewed)
        for i, name in enumerate(credited)
    ):
        # Behoud het bestaande redenlabel: Duysters archiefpoort en offline
        # regressies herkennen dit letterlijk. Geen Duyster-gedrag wijzigen.
        return "geblokkeerde dance-/EDM-, punk-/metalartiest of persoonlijke uitzondering"

    normalized_title = unicodedata.normalize("NFKD", str(title).casefold())
    normalized_title = "".join(c for c in normalized_title if not unicodedata.combining(c))
    words = " ".join(re.sub(r"[^a-z0-9]+", " ", normalized_title).split())
    if any(re.search(pattern, words) for pattern in _ROMANIAN_TITLE_PATTERNS):
        return "herkenbaar Roemeenstalige titel"

    # Onbekende alternatieve artiesten mogen voortaan door deze bronpoort.
    # De centrale matcher/playlistfilters bepalen later of een nummer geschikt is.
    return None
