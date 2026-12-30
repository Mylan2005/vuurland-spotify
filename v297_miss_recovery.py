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

# V306: recover encoding damage without interpreting arbitrary '?' as a wildcard.
def repair_mojibake(value):
    raw=str(value)
    if not any(marker in raw for marker in ("Ã","Â","â€","ðŸ")):
        return raw
    for codec in ("cp1252","latin1"):
        try:
            fixed=raw.encode(codec).decode("utf-8")
            if fixed.encode("utf-8").decode(codec)==raw and "\ufffd" not in fixed:
                return fixed
        except (UnicodeError,LookupError):
            continue
    return raw

def encoding_metadata(artist,title):
    a,t=repair_mojibake(artist),repair_mojibake(title)
    # Documented artist-wide spelling: official artist channel and MusicBrainz.
    # Do not replace question marks in other artist names or titles.
    if a.casefold() in {"chvrch?s","chvrch\ufffds","chvrchξs"}:
        a="CHVRCHES"
    return a,t

def _connector_words(title):
    t=str(title).strip()
    if _EDITION.search(t):
        return None
    if not re.search(r"\s(?:&|and)\s",t,re.I):
        return None
    t=re.sub(r"\s+&\s+"," and ",t)
    words=re.findall(r"[^\W_]+(?:['’][^\W_]+)?",t.casefold(),re.UNICODE)
    if len(words)<3 or words.count("and")!=1 or words[0]=="and" or words[-1]=="and":
        return None
    # Keep all words, order, and other punctuation; only normalize one connector.
    return " ".join(t.replace("’","'").casefold().split())

def connector_spelling_equal(left,right):
    a,b=_connector_words(left),_connector_words(right)
    return bool(a and a==b and str(left).casefold()!=str(right).casefold())

def encoding_query(artist,title,state,attempt,protected=False):
    if attempt<1 or protected:
        return None
    a,t=encoding_metadata(artist,title)
    if _EDITION.search(a+" "+t):
        return None
    def q(s): return '"'+str(s).replace('"',' ').strip()+'"'
    options=[]
    if _connector_words(t):
        alternate=re.sub(r"\s+&\s+"," and ",t) if " & " in t else re.sub(r"\s+and\s+"," & ",t,flags=re.I)
        options.append(f'artist:{q(a)} track:{q(alternate)}')
        options.append(f'{q(a)} {q(alternate)}')
    # Damaged unknown names: use intact fragments for retrieval, never acceptance.
    if re.search(r"(?<=\w)[?\ufffd](?=\w)",a) and len(identity(a))>=6 and len(identity(t))>=5:
        fragments=re.split(r"[?\ufffd]+",a)
        if all(f and f.strip() for f in fragments):
            fragment=max(fragments,key=len).strip()
            if len(fragment)>=4:
                options.append(f'track:{q(t)} {fragment}')
                options.append(f'{q(t)} {fragment}')
    seen={" ".join(str(x).casefold().split()) for x in state.get("queries",[])}
    return next((x for x in options if " ".join(x.casefold().split()) not in seen),None)

def encoding_retry_relevant(artist,title):
    return encoding_metadata(artist,title)!=(artist,title) or bool(encoding_query(artist,title,{},1))


# V310: exact independent release metadata; generic, bounded retrieval.
# Sources: thecure.com/clip/1015-saturday-night/; daftpunk.com/ram10/
# Qobuz Tehranto EP; MusicBrainz Intermix; Indiestyle Magnolia.
# Exact December 15 source observations. Independent release metadata:
# bigcrownrecords.com/store/lavender-buds-b-w-nettle-leaves/
# musicbrainz.org/release/207e1fac-f58d-46ce-a0bf-271036e30479
# highspire.bandcamp.com/album/aquatic-take-a-drive-with-me-ep-deluxe
# albumoftheyear.org/album/1306630-the-veldt-universe-boat.php
_DEC15 = {
    # Independent Apple Music / MusicBrainz release credit for Georgia.
    ("omd","georgia"):("Orchestral Manoeuvres In the Dark","Georgia"),
    ("el michels affair & clairo","lavender buds"):("El Michels Affair","Lavender Buds"),
    ("steve porcaro","steve hackett - the more we live - let go"):("Steve Porcaro & Steve Hackett","The More We Live - Let Go"),
    ("steve porcaro - steve hackett","the more we live - let go"):("Steve Porcaro & Steve Hackett","The More We Live - Let Go"),
    ("veldt","baby talk"):("The Veldt","Baby Talk"),
}
_DEC15_HINTS = {
    ("orchestral manoeuvres in the dark","georgia"):"Architecture & Morality",
    # Artist Bandcamp: exact title on the 2011 original release.
    ("the silence of a whisper","close your eyes and forget"):"The Past, The Future, The End",
    ("el michels affair","lavender buds"):"Lavender Buds b/w Nettle Leaves",
    ("steve porcaro & steve hackett","the more we live - let go"):"A Life in Yes: The Chris Squire Tribute",
    ("highspire","disappears"):"Aquatic & Take A Drive With Me EP (Deluxe)",
    ("the veldt","baby talk"):"Universe Boat",
}
_DEC15_MANU = ("manu shrine","sediment")

def dec15_retry_relevant(artist,title):
    k=(str(artist).strip().casefold(),str(title).strip().casefold())
    return k in _DEC15 or k in _DEC15_HINTS or k == _DEC15_MANU

# Dec 25 owner-reported radio misses, corroborated by independent releases.
# Artist Bandcamp: crawlacrossthesky.bandcamp.com/album/the-void-alone
# Killing Joke: Virgin/PIAS Wilful Days compilation, label release tracklist.
# Hawkwind: MusicBrainz Spacebrock (Hawk Records HAWKVP18CD).
# Lisa Papineau: lisapapineau.bandcamp.com/album/night-moves
# Swervedriver: swervedriver.com (October 2026), A&M Mezcal Head.
# Mandrake Memorial: Poppy PYS-40002 debut; AllMusic track list.
# Exact radio corrections, not artist-wide aliases or recording-ID claims.
_DEC25_CORRECTIONS={
    ("crawl across the sky","breathless iii: prosopon"):("Crawl Across the Sky","Breathless III: Prosópon"),
    ("killing joke","bonus: wilful days"):("Killing Joke","Wilful Days"),
    ("hawkwind (dave brock)","earth breath"):("Hawkwind","Earth Breath"),
    ("swervedriver","never lose that feeling / never learn"):("Swervedriver","Never Lose That Feeling/Never Learn"),
    # Artist Bandcamp: vicchesnutt.bandcamp.com/album/at-the-cut
    ("vic chesnutt","said the gramophone's best of 2009, flirted with you all my life"):("Vic Chesnutt","Flirted With You All My Life"),
    ("vic chesnutt","said the gramophone’s best of 2009, flirted with you all my life"):("Vic Chesnutt","Flirted With You All My Life"),
    # Takk track 9 is Andvari (6:40); Gong Endir is its documented alternate
    # name, not track 8 Gong. Artist: sigurros.com/music/takk/
    ("sigur ros","gong endir"):("Sigur Rós","Andvari"),
    ("sigur rós","gong endir"):("Sigur Rós","Andvari"),
    # DKFM advertises the independent Rave Down label compilation; the
    # artist's own February 2022 release confirms the entire title 19/91.
    # https://decayfm.com/new-tracks-weekend/new-tracks-weekend-september-9-11-2022/
    # https://staircaseparadox.wordpress.com/2022/02/
    ("rave down","staircase paradox - 19-91"):("Staircase Paradox","19/91"),
    # Dec 26: artist/label discographies independently verify these full titles.
    # seapowerband.com/news and official store, Andrew Bird artist Bandcamp,
    # Sony Music UK, Milky Chance official album, Domino 2025 reissue.
    ("british sea power","carrion"):("Sea Power","Carrion"),
    ("andrew bird","a nervous tic motion"):("Andrew Bird","A Nervous Tic Motion of the Head to the Left"),
    ("lizzy mcalpine","ceilings platz 88"):("Lizzy McAlpine","ceilings"),
    ("milky chance","living in a haze.ogg"):("Milky Chance","Living In A Haze"),
    ("franz ferdinand","evil and a heathen (album version)"):("Franz Ferdinand","Evil And A Heathen"),
    # Universal Music, Too Much Information.
    ("maxïmo park","brains cells"):("Maxïmo Park","Brain Cells"),
    ("maximo park","brains cells"):("Maxïmo Park","Brain Cells"),
}
_DEC25_ALBUMS={
    ("crawl across the sky","breathless iii: prosópon"):"The Void Alone",
    ("killing joke","wilful days"):"Wilful Days",
    ("mandrake memorial","house of mirrors"):"Mandrake Memorial",
    ("the mandrake memorial","house of mirrors"):"The Mandrake Memorial",
    ("hawkwind","earth breath"):"Spacebrock",
    ("lisa papineau","call me frenchy"):"Night Moves",
    ("swervedriver","never lose that feeling/never learn"):"Mezcal Head",
    ("vic chesnutt","flirted with you all my life"):"At The Cut",
    ("sigur rós","andvari"):"Takk...",
    ("sigur ros","andvari"):"Takk...",
    ("staircase paradox","19/91"):"19/91",
    ("sea power","carrion"):"The Decline of British Sea Power",
    ("andrew bird","a nervous tic motion of the head to the left"):"The Mysterious Production of Eggs",
    ("lizzy mcalpine","ceilings"):"five seconds flat",
    ("milky chance","living in a haze"):"Living In A Haze",
    ("franz ferdinand","evil and a heathen"):"You Could Have It So Much Better",
    ("maxïmo park","brain cells"):"Too Much Information",
    ("maximo park","brain cells"):"Too Much Information",
}
# Distinct edited/remixed versions reported later that evening. Independent
# metadata confirms the version labels, but not current Spotify availability.
# NME 2009-09-17 (Papillon named remix); ORB / ByteFM 2019 (Timebends edit).
_DEC25_VERSION_HINTS = {
    ("editors","papillonlamourlamorgueremix"): ("Papillon","Papillon","L'Amour La Morgue Remix"),
    ("deerhunter","timebendsedit"): ("Timebends","Timebends","Edit"),
    ("deerhunter","timebendsradioedit"): ("Timebends","Timebends","Radio Edit"),
}

def dec26_exact_studio(artist,title):
    return dec30_key(artist,title) in _DEC30_ALBUMS or (str(artist).strip().casefold(),str(title).strip().casefold()) in {
        ("sea power","carrion"), ("andrew bird","a nervous tic motion of the head to the left"),
        ("lizzy mcalpine","ceilings"), ("milky chance","living in a haze"),
        ("franz ferdinand","evil and a heathen"),
        ("maxïmo park","brain cells"), ("maximo park","brain cells"),
    }

def reviewed_version_key(artist,title):
    return identity(artist), identity(title)

def dec25_studio_retry_relevant(artist,title):
    key=(str(artist).strip().casefold(),str(title).strip().casefold())
    return key in _DEC25_CORRECTIONS or key in _DEC25_ALBUMS

def dec25_retry_relevant(artist,title):
    return dec25_studio_retry_relevant(artist,title) or reviewed_version_key(artist,title) in _DEC25_VERSION_HINTS

def reviewed_version_matches(artist,title,candidate):
    key=reviewed_version_key(artist,title)
    if key == ("staircaseparadox","1991") and str(title).strip() in {"19/91","19-91"}:
        from v316_remaster import parts
        raw = str(candidate).strip()
        p = parts(raw)
        return (p[0] if p else raw) in {"19/91","19-91"}
    if key not in _DEC25_VERSION_HINTS:
        return True
    # Exact title plus named mix/edit; no ordinary, other remix or live fallback.
    got=identity(candidate)
    if key[0]=="deerhunter":
        return got in {"timebendsedit","timebendsradioedit"}
    return got==key[1]

def blog_prefix_query_title(title):
    # A blog/list prefix is only a retrieval alternative in the general case.
    # Acceptance aliases are independently vetted, artist-specific entries above.
    m=re.fullmatch(r".{3,45}['’]s\s+Best of\s+(?:19|20)\d{2},\s+(.+)",str(title).strip(),re.I)
    return m[1].strip() if m and len(identity(m[1]))>=8 and not _EDITION.search(m[1]) else None

def bonus_track_query_title(title):
    # Explicit feed annotation is retrieval-only except for independently
    # documented exact corrections above. A real song titled Bonus is intact.
    m=re.fullmatch(r"(?:bonus(?: track)?):\s+(.+)",str(title).strip(),re.I)
    return m[1].strip() if m and len(identity(m[1]))>=6 and not _EDITION.search(m[1]) else None

def slash_query_title(title):
    t=str(title).strip()
    if t.count("/") != 1 or _EDITION.search(t):
        return None
    left,right=(part.strip() for part in t.split("/",1))
    if min(len(identity(left)),len(identity(right)))<6:
        return None
    # Both segments remain present; never reduce a medley to a single song.
    return left+"/"+right if t!=left+"/"+right else left+" / "+right

_RELEASE_HINTS={
    # December 2026 releases, independently verified via label/artist listings.
    ("this is the kit","lamp post"):"Lamp Post",
    ("ólafur arnalds & nils frahm","time flies"):"Time Flies",
    ("ethel cain","punish ii"):"Punish II",
    ("bruit ≤","the machine is burning (live at gésu church, 2021)"):"Live Session Collection",
    ("strict border","zebra crossing (original mix)"):"Tehranto EP",
    # Owner-reported radio misses, independently confirmed release listings.
    # Erased Tapes ERATP044; Curle CURLE016 (independent release distributor);
    # Camouflage official discography 27/31; verified artist Bandcamp releases:
    # Remote Vision Machine Arcology, Whitelands Night-bound Eyes, Deerhoof
    # Miracle-Level, craw Celephais. Keep the requested edition/credits.
    ("kiasmos","thrown (original mix)"):"Thrown EP",
    ("efdemin","america (original mix)"):"America / The Pulse",
    ("camouflage","that smiling face (justin strauss remix)"):"That Smiling Face",
    ("remote vision","nullsec"):"Machine Arcology",
    ("whitelands feat. dottie","tell me about it"):"Night-bound Eyes Are Blind To The Day",
    ("deerhoof","my lovely cat!"):"Miracle-Level",
    ("craw","bouzo"):"Celephais",
    ("intermix","voices"):"Intermix",
    ("mantis","miasma"):"Magnolia",
    ("daft punk feat. julian casablancas & the voidz","infinity repeating (2013 demo)"):"Random Access Memories",
}
_CLOCK=re.compile(r"^([01]\d|2[0-3])([0-5]\d)\s+(.+)$")
_EDITION_SUFFIX=re.compile(r"^(.*?)\s*(?:\(([^()]*)\)|\[([^\[\]]*)\]|\s+[-–—]\s+(.+))$")
_TRUNCATED=re.compile(r"(?:/\s*)?(?:\.{3}|…)\s*[)\]]*\s*$")

# Dec 30: owner-supplied radio metadata corroborated by independent releases.
# No Spotify IDs, search results or availability assertions.
# Sources: sigurros.bandcamp.com/track/hopp-polla-2; Rad Cat Records'
# When The Morning Greets You; catsystemcorp.bandcamp.com/album/--8;
# n5md.com/discography/106/ML-Everyone-Looks-Like-Somebody-Else;
# Morc Tapes Internal Memo; Gothic Music Records America End Of Our Days;
# syupeojenjang.bandcamp.com/album/apocalypse; Mole Listening Pearls MOLE068;
# Atlantic Batman Forever OST; O.G. Bitch single (label distribution);
# Asaf Avidan/Telmavar The Reckoning and 2012 Wankelmut single;
# Hyperdub Untrue; Moshi Moshi Listen With(out) Piano and Piano.
_DEC30_CORRECTIONS = {
    ("nor elle", "sunsufin'"): ("Nor Elle", "Sunsurfin'"),
    ("nor elle", "sunsufin’"): ("Nor Elle", "Sunsurfin'"),
    ("mr. elevator & the brain hotel", "fuzz phantom"): ("Mr. Elevator", "Fuzz Phantom"),
    ("? ? corp.", "i?will?put?my?arms?around?you"): ("猫 シ Corp.", "I Will Put My Arms Around You"),
    ("sigur ros", "hopppolla"): ("Sigur Rós", "Hoppípolla"),
    ("sigur rós", "hopppolla"): ("Sigur Rós", "Hoppípolla"),
    ("esthero", "i love you (non-album track)"): ("Esthero", "I Love You"),
    ("avoid catoblepone", "clash"): ("Avoid Catoblépone", "Clash"),
    # Preserve both named musicians; move the complete mix label to a
    # conventional order, so the existing exact-mix and final ordinary
    # fallback validators apply. No other credit or version is changed.
    ("alexis taylor", "in the light of the room (blended mix - betsy taylor & alexis taylor)"):
        ("Alexis Taylor", "In The Light Of The Room (Betsy Taylor & Alexis Taylor Blended Mix)"),
    ("asaf avidan & the mojos", "one day/reckoning song (wankelmut remix)"):
        ("Asaf Avidan & The Mojos", "One Day / Reckoning Song (Wankelmut Remix)"),
}
_DEC30_ALBUMS = {
    ("after dusk", "the bitter love"): "End Of Our Days",
    ("days of fate", "final destination"): "Traffic",
    ("boduf songs", "internal memo"): "Internal Memo",
    ("syupeo jenjang", "dawn of the hypocrites"): "Apocalypse",
    ("nor elle", "sunsurfin'"): "Kombologi",
    ("ml", "(u r my) dentist"): "Everyone Looks Like Somebody Else",
    ("猫 シ corp.", "i will put my arms around you"): "Blue Dream",
    ("avoid catoblépone", "clash"): "Musiques De Chambre Froide",
    ("mr. elevator", "fuzz phantom"): "When The Morning Greets You",
    ("mazzy star", "tell me now"): "Batman Forever",
    ("sigur rós", "hoppípolla"): "Takk...",
    ("esthero", "i love you"): "O.G. Bitch",
}
_DEC30_ASAF = ("asaf avidan & the mojos", "one day / reckoning song (wankelmut remix)")
_DEC30_ALEXIS = ("alexis taylor", "in the light of the room (betsy taylor & alexis taylor blended mix)")
_DEC30_BURIAL = ("burial", "shell of light (shlohmo remix)")
_DEC30_PAID = ("paid & live feat. lauryn hill", "all my time")


def dec30_key(a,t):
    return str(a).strip().casefold(), str(t).strip().casefold()


def dec30_retry_relevant(a,t):
    k=dec30_key(a,t)
    return k in _DEC30_CORRECTIONS or k in _DEC30_ALBUMS or k in {
        _DEC30_ASAF,_DEC30_ALEXIS,_DEC30_BURIAL,_DEC30_PAID}


def dec30_query(artist,title,state,attempt):
    """Existing retry slots only; specific mix first, ordinary on final retry."""
    if attempt < 1:
        return None
    a,t=_DEC30_CORRECTIONS.get(dec30_key(artist,title),(str(artist).strip(),str(title).strip()))
    k=dec30_key(a,t)
    def q(v): return '"'+str(v).replace('"',' ').strip()+'"'
    options=[]
    if k==_DEC30_ASAF:
        options = ([f'artist:{q(a)} track:{q("Reckoning Song")} album:{q("The Reckoning")}']
                   if attempt>=2 else [f'artist:{q(a)} track:{q("Reckoning Song")} {q("Wankelmut")}'])
    elif k==_DEC30_ALEXIS:
        options = ([f'artist:{q(a)} track:{q("In The Light Of The Room")} album:{q("Piano")}']
                   if attempt>=2 else [f'artist:{q(a)} track:{q("In The Light Of The Room")} {q("Blended Mix")} {q("Betsy Taylor")}'])
    elif k==_DEC30_BURIAL:
        options=([f'artist:{q(a)} album:{q("Untrue")} track:{q("Shell of Light")}']
                 if attempt>=2 else [f'artist:{q(a)} track:{q("Shell of Light")} {q("Shlohmo Remix")}'])
    elif k==_DEC30_PAID:
        options=[f'artist:{q("Paid & Live")} track:{q(t)} {q("Lauryn Hill")}',
                 f'{q("Paid & Live")} {q(t)} {q("Lauryn Hill")}']
    elif k in _DEC30_ALBUMS:
        album=_DEC30_ALBUMS[k]
        options=[f'artist:{q(a)} album:{q(album)} track:{q(t)}',
                 f'{q(a)} {q(t)} {q(album)}']
    seen={" ".join(str(x).casefold().split()) for x in
          state.get("v272_queries",state.get("queries",[]))}
    return next((x for x in options if " ".join(x.casefold().split()) not in seen),None)


def _dec30_literal(s):
    # Unicode identity, preserving non-Latin characters; accent and
    # typography differences only. Never use '?' as a wildcard.
    import unicodedata
    value=unicodedata.normalize("NFKD",str(s).casefold())
    return "".join(c for c in value if c.isalnum())


def dec30_candidate_title(artist,title,candidate,credits,album,attempt):
    """Exact documented title aliases; the normal matcher still validates
    credit, edition, region, performance and deduplication. Never mutate item."""
    k=dec30_key(artist,title)
    raw=str(candidate).strip()
    ck=_dec30_literal(raw)
    names=[_dec30_literal(c) for c in credits]
    alb=_dec30_literal(album)
    if k==("mazzy star","tell me now") and names==["mazzystar"] and alb.startswith("batmanforever"):
        if ck=="tellmenowbatmanforeversoundtrack":
            return "Tell Me Now"
    if k==("esthero","i love you") and names==["esthero"] and alb.startswith("ogbitch"):
        if ck=="iloveyounonalbumtrack":
            return "I Love You"
    if k==_DEC30_ALEXIS and names in (["alexistaylor"],["alexistaylor","betsytaylor"]):
        if ck in {"inthelightoftheroomblendedmixbetsytayloralexistaylor",
                  "inthelightoftheroombetsytayloralexistaylorblendedmix"}:
            return title
    if k==_DEC30_ASAF and names in (
            ["asafavidanthemojos"], ["asafavidan","themojos"],
            ["asafavidanthemojos","wankelmut"], ["asafavidan","themojos","wankelmut"]):
        if ck in {"onedayreckoningsongwankelmutremix","reckoningsongonedaywankelmutremix"}:
            return title
        if ck in {"reckoningsong","reckoningsongoneday","onedayreckoningsong"} and attempt>=2 and alb=="thereckoning" and "wankelmut" not in names:
            return "One Day / Reckoning Song"
    return candidate


def dec30_ordinary_candidate_allowed(artist,title,credits,album):
    """Especially ambiguous artist/track names require exact independent
    release context; leave all unrelated recordings unchanged."""
    k=dec30_key(artist,title)
    if k not in _DEC30_ALBUMS:
        return True
    names=[_dec30_literal(c) for c in credits]
    if names!=[_dec30_literal(artist)]:
        return False
    if k in {("ml","(u r my) dentist"),("after dusk","the bitter love"),
             ("猫 シ corp.","i will put my arms around you")}:
        return _dec30_literal(album)==_dec30_literal(_DEC30_ALBUMS[k])
    if k==("mazzy star","tell me now"):
        return _dec30_literal(album).startswith("batmanforever")
    if k==("esthero","i love you"):
        return _dec30_literal(album).startswith("ogbitch")
    return True


def release_metadata(artist,title):
    a,t=str(artist).strip(),str(title).strip()
    # Lavender Buds is released under El Michels Affair alone; the label
    # confirms Clairo's vocal performance on this exact recording.
    a,t=_DEC15.get((a.casefold(),t.casefold()),(a,t))
    a,t=_DEC25_CORRECTIONS.get((a.casefold(),t.casefold()),(a,t))
    a,t=_DEC30_CORRECTIONS.get(dec30_key(a,t),(a,t))
    # Factory FAC 293: the England New Order credit is the documented
    # New Order single; preserve the exact named Subbuteo Mix and remove only
    # the observed release-year annotation. Do not equate alternate mixes.
    if (a.casefold(),t.casefold()) == ("england new order","world in motion (subbuteo mix) (1990)"):
        a,t="New Order","World In Motion (Subbuteo Mix)"
    # Projekt confirms the exact instrumental mix on the remastered Ardor.
    # https://www.projekt.com/store/product/pro00205/
    if (a.casefold(),t.casefold()) == ("love spirals downwards","i could find it (instrumental)"):
        t="I Could Find It (Instrumental Mix)"
    # Hard Hands/Columbia 1999 single credits both Leftfield and Afrika
    # Bambaataa. The radio 12-inch label does NOT identify which named remix.
    # https://released.co.uk/collections/electro/products/leftfield-bambaataa-afrika-shox-12-uk
    if a.casefold()=="leftfield" and identity(t) in {"afrikashox12remix", "afrikashox12inchremix"}:
        a,t="Leftfield feat. Afrika Bambaataa","Afrika Shox (12 inch Remix)"
    # Duyster 838's "Punish It" is the likely misprint of the 2 Dec 2026
    # single "Punish II", not the original 2024 "Punish".
    if (a.casefold(),t.casefold())==("ethel cain","punish it"):
        t="Punish II"
    if (a.casefold(),t.casefold())==("the cure","1015 saturday night"):
        t="10:15 Saturday Night"
    if (a.casefold(),t.casefold())==("daft punk & the voidz","infinity repeating (2013 demo)"):
        a="Daft Punk feat. Julian Casablancas & The Voidz"
    # Explicit bracket labels are typography, never remove an edition.
    m=_EDITION_SUFFIX.fullmatch(t)
    if m and m[3] and re.fullmatch(r"(?:radio edit|single edit|original mix|extended mix|(?:19|20)\d{2} demo)",m[3].strip(),re.I):
        t=m[1].strip()+" ("+m[3].strip()+")"
    return a,t

def radio_album_annotation(title):
    """Radio delivery suffix, not a generic parenthesis/year stripper.

    Only explicit (Album), or a release year followed by Album "quoted name".
    Keep all other title text, including a real parenthesized subtitle.
    """
    raw=str(title or "").strip()
    m=re.fullmatch(r'(.+?)\s+\(((?:19|20)\d{2})\)\s+Album\s+["“]([^"“”]{1,100})["”]\s*',raw,re.I)
    if m:
        core,album=m[1].strip(),m[3].strip()
    else:
        m=re.fullmatch(r'(.+?)\s+\(Album\)\s*',raw,re.I)
        if not m:
            return None
        core,album=m[1].strip(),""
    if (len(identity(core))<5 or _EDITION.search(core)
            or re.search(r'[/\\]|\b(?:part|pt|movement|medley|feat|ft|featuring)\b',core,re.I)
            or (album and not identity(album))):
        return None
    return core,album


def radio_album_query(artist,info,state,attempt):
    if not info or attempt<1:
        return None
    core,album=info
    def q(v): return '"'+str(v).replace('"',' ').strip()+'"'
    options=[]
    if album:
        options.append(f'artist:{q(artist)} album:{q(album)} track:{q(core)}')
    options.extend([f'artist:{q(artist)} track:{q(core)}',f'{q(artist)} {q(core)}'])
    seen={" ".join(str(x).casefold().split()) for x in state.get("v272_queries",state.get("queries",[]))}
    return next((x for x in options if " ".join(x.casefold().split()) not in seen),None)


def radio_album_context_matches(info,album):
    if not info or not info[1]:
        return True
    from v316_remaster import parts
    raw=str(album or "").strip()
    p=parts(raw)
    return identity(p[0] if p else raw)==identity(info[1])


def radio_delivery_title(title):
    """Late search rescue for explicit delivery artifacts, never arbitrary truncation."""
    raw=str(title or "").strip()
    if info := radio_album_annotation(raw):
        return info[0]
    # Very clear file extension attached to a multiword title; no compound
    # recording, feature or performance qualifier is removed by this helper.
    m=re.fullmatch(r"(.{5,})\.(?:ogg|mp3|flac|wav|m4a|aac)",raw,re.I)
    if m and len(m[1].split())>=2 and len(identity(m[1]))>=8:
        core=m[1].strip()
    else:
        # German radio chart positions: explicit Platz followed by 1–3 digits.
        m=re.fullmatch(r"(.{4,}?)\s+Platz\s+[1-9]\d{0,2}",raw,re.I)
        if not m:
            return None
        core=m[1].strip()
    if not core or _EDITION.search(core) or re.search(r"[/\\\[\]()]|\b(?:part|pt|movement|medley|feat|ft|featuring)\b",core,re.I):
        return None
    return core


def clock_query_title(title):
    m=_CLOCK.fullmatch(str(title).strip())
    if not m or len(m[3].split())<2 or _EDITION.search(m[3]):
        return None
    return m[1]+":"+m[2]+" "+m[3]

def _truncated_prefix(title):
    t=str(title).strip()
    m=_TRUNCATED.search(t)
    if not m:
        return None
    prefix=t[:m.start()].strip()
    words=re.findall(r"[^\W_]+",prefix,re.UNICODE)
    if len(words)<8 or len(identity(prefix))<40 or _EDITION.search(prefix):
        return None
    return prefix

def slash_truncated_equal(left,right):
    # Explicit slash-ellipsis can interrupt the last word. Do not equate
    # a short prefix, an unmarked title, or a differently labelled recording.
    t=str(left).strip()
    if not re.search(r"/\s*(?:\.{3}|…)\s*$",t):
        return False
    prefix=_truncated_prefix(t)
    if not prefix or _EDITION.search(str(right)):
        return False
    a=re.findall(r"[^\W_]+",prefix.casefold(),re.UNICODE)
    b=re.findall(r"[^\W_]+",str(right).casefold(),re.UNICODE)
    return bool(len(b)>len(a) and len(a[-1])>=4 and a[:-1]==b[:len(a)-1] and b[len(a)-1].startswith(a[-1]))

def is_ardor_instrumental(artist,title):
    return identity(artist) == "lovespiralsdownwards" and identity(title) in {
        "icouldfinditinstrumental","icouldfinditinstrumentalmix"}


def ardor_documented_original(artist,title,candidate,album,version,attempt):
    """Projekt and the band document this alternate title for the vocal take."""
    if not is_ardor_instrumental(artist,title) or attempt < 2:
        return False
    if version not in (None,"ordinary","remaster","original version","album version","single version"):
        return False
    from v316_remaster import parts
    raw=str(candidate).strip()
    p=parts(raw)
    if p:
        raw=p[0]
    return (raw.casefold()=="i could find it only by chance"
            and identity(album) in {"ardor","ardorremasteredreissue","ardorremastered"})


def release_query(artist,title,state,attempt,protected=False):
    if attempt<1:
        return None
    a,t=release_metadata(artist,title)
    if hint := dec30_query(a,t,state,attempt):
        return hint
    def q(v): return '"'+str(v).replace('"',' ').strip()+'"'
    options=[]
    if (a.casefold(), t.casefold()) == ("new order","world in motion (subbuteo mix)"):
        options.extend([f'artist:{q(a)} track:{q("World In Motion")} {q("Subbuteo Mix")}',
                        f'artist:{q(a)} album:{q("World In Motion")} track:{q(t)}'])
    if is_ardor_instrumental(a,t):
        options.extend([f'artist:{q(a)} album:{q("Ardor")} track:{q("I Could Find It")} instrumental',
                        f'artist:{q(a)} album:{q("Ardor")} track:{q("I Could Find It")}'])
    key=(a.casefold(),t.casefold())
    reviewed_version=_DEC25_VERSION_HINTS.get(reviewed_version_key(a,t))
    album=_DEC25_ALBUMS.get(key) or _DEC15_HINTS.get(key) or _RELEASE_HINTS.get(key) or (reviewed_version[0] if reviewed_version else None)
    if album:
        options.append(f'artist:{q(a.split(" feat. ")[0])} album:{q(album)} track:{q(t)}')
    # Album queries are retrieval hints, never a waiver of version gates.
    if key in _DEC25_ALBUMS:
        if key in {("mandrake memorial","house of mirrors"),("the mandrake memorial","house of mirrors")}:
            other = "The Mandrake Memorial" if a.casefold()=="mandrake memorial" else "Mandrake Memorial"
            options.append(f'artist:{q(other)} track:{q(t)}')
        if key == ("killing joke","wilful days"):
            options.append(f'artist:{q(a)} track:{q(t)} album:{q("Fire Dances")}')
        options.extend([f'artist:{q(a)} track:{q(t)}',f'{q(a)} {q(t)}'])
    if reviewed_version:
        _,core,version=reviewed_version
        options.extend([f'artist:{q(a)} track:{q(core)} {q(version)}',
                        f'{q(a)} {q(core)} {q(version)}',
                        f'artist:{q(a)} track:{q(core+" - "+version)}'])
        if a.casefold()=="deerhunter":
            options.extend([f'artist:{q(a)} track:{q(core)} {q("Radio Edit")}',
                            f'{q(a)} {q(core)} {q("Edit")}'])
    if not protected:
        if album_query := radio_album_query(a,radio_album_annotation(t),state,attempt):
            options.insert(0,album_query)
        for alternative in (radio_delivery_title(t),bonus_track_query_title(t),slash_query_title(t),blog_prefix_query_title(t)):
            if alternative:
                options.extend([f'artist:{q(a)} track:{q(alternative)}',f'{q(a)} {q(alternative)}'])
    if key in _DEC15_HINTS:
        primary=a.split(" & ")[0]
        if primary != a:
            options.append(f'artist:{q(primary)} track:{q(t)}')
        if key == ("highspire","disappears"):
            # 2026 deluxe uses "disappears"; 2010 original uses "it disappears".
            # Keep the requested title for acceptance; the alternate is retrieval only.
            options.append(f'artist:{q(a)} track:{q(t)}')
            options.append(f'artist:{q(a)} {q("it disappears")}')
        else:
            options.append(f'artist:{q(primary)} track:{q(t)}')
            options.append(f'{q(primary)} {q(t)}')
    if key == _DEC15_MANU:
        # Public tracklist corroborates the exact artist/title, not a release ID.
        options.extend([f'artist:{q(a)} track:{q(t)}',f'{q(a)} {q(t)}',f'track:{q(t)} {q(a)}'])
    # Retrieval only: retain both co-artists and the exact live version in
    # the normal acceptance target, even when the query uses shorter fields.
    if (a.casefold(),t.casefold())==("ólafur arnalds & nils frahm","time flies"):
        options.extend([f'artist:{q("Ólafur Arnalds")} track:{q(t)}',
                        f'artist:{q("Nils Frahm")} track:{q(t)}'])
    if (a.casefold(),t.casefold())==("bruit ≤","the machine is burning (live at gésu church, 2021)"):
        options.extend([f'artist:{q("BRUIT")} track:{q("The Machine Is Burning")} {q("Live at Gésu Church")}',
                        f'{q("BRUIT")} {q("The Machine Is Burning")} {q("Live at Gésu Church")}'])

    # Search only for alternative time notation; unknown 4-digit numbers
    # are not rewritten or accepted as a clock without other evidence.
    clock=clock_query_title(t)
    if clock and not protected:
        options.append(f'artist:{q(a)} track:{q(clock)}')
        options.append(f'{q(a)} {q(clock)}')
    prefix=_truncated_prefix(t)
    if prefix and not protected:
        short=" ".join(re.findall(r"[^\W_]+",prefix,re.UNICODE)[:8])
        options.extend([f'artist:{q(a)} {q(short)}',f'{q(a)} {short}'])
    m=_EDITION_SUFFIX.fullmatch(t)
    if m:
        label=next((x for x in m.groups()[1:] if x is not None),"").strip()
        core=m[1].strip()
        if re.fullmatch(r"(?:edit|radio edit|single edit|original mix|extended mix|(?:19|20)\d{2} demo)",label,re.I) and len(identity(core))>=4 and not _EDITION.search(core):
            main=a.split(" feat. ")[0]
            options.extend([f'artist:{q(main)} track:{q(core)} {q(label)}',
                            f'{q(main)} {q(core)} {label}',
                            f'artist:{q(main)} track:{q(core)}'])
    seen={" ".join(str(x).casefold().split()) for x in state.get("v272_queries",state.get("queries",[]))}
    return next((x for x in options if " ".join(x.casefold().split()) not in seen),None)

def release_retry_relevant(artist,title):
    return release_metadata(artist,title)!=(artist,title) or bool(release_query(artist,title,{},1))
