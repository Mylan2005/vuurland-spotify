"""Offline regressies voor bronoverstijgende muziekvoorkeuren."""
import ast
import json
from pathlib import Path
from vuurland_music_policy import global_music_reject_reason

for artist in (
    "Ed Sheeran", "Sam Smith", "Dua Lipa", "Avicii",
    "BLACKPINK", "BTS", "YOASOBI", "Jay Chou",
    "Lambrini Girls", "LAMBRINI GIRLS", "Band feat. Lambrini Girls",
    "Fat Dog", "FAT DOG", "Band feat. Fat Dog",
    "Beastie Boys", "BEASTIE BOYS", "The Beastie Boys",
    "Band feat. Beastie Boys", "Beastie Boys (feat. Guest)",
    "Muse feat. Sam Smith", "Kim Petras (feat. Sam Smith)",
):
    assert global_music_reject_reason(artist, "Testlied"), artist

for artist, title in (
    ("Sigur Rós", "Hoppípolla"),
    ("Cocteau Twins", "Heaven or Las Vegas"),
    ("Ólafur Arnalds", "Near Light"),
    ("Slowdive", "Sugar for the Pill"),
    ("The Japanese House", "Sunshine Baby"),
    ("Unknown Shoegaze Band", "Atmosphere"),
    ("Sam Smiths", "Different Band"),
    ("Lambrini Girls Tribute", "Different Band"),
    ("Fat Dog Tribute", "Different Band"),
    ("Beastie Boys Tribute", "Synthetic Test Title"),
    ("Fontaines D.C.", "Starburster"),
    ("Massive Attack & Portishead", "Unfinished"),
):
    assert global_music_reject_reason(artist, title) is None, artist

# Nieuwe gebruikerskeuzes gelden ook voor DKFM, Duyster, Vuurland en alle andere.
for artist, title in [
    ("Alternosfera", "Muta"), ("Firma", "Două suflete"),
    ("The Mono Jacks", "Drumul"), ("Kumm", "Morsa"),
    ("Byron", "Granița-n răniță"), ("Eyedrops", "Bicicleta"),
    ("Tones and I", "Any Other Track"), ("Disclosure", "Different Song"),
    ("Sam Smith", "Stay With Me"), ("Oakenfold", "Any Title"),
    ("Paul Oakenfold", "Another Track"), ("Kylie Minogue", "Another Track"),
    ("Band feat. Disclosure", "New Track"),
    ("Avicii", "Levels"),
]:
    assert global_music_reject_reason(artist, title), (artist, title)
for artist, title in [
    ("The Chemical Brothers", "Hey Boy Hey Girl"),
    ("The Chemical Brothers", "Galvanize"),
    ("Band feat. The Chemical Brothers", "Collaboration"),
    ("Unknown Shoegaze Artist", "Fresh Music"),
    ("Kumm", "English Song"),
]:
    assert global_music_reject_reason(artist, title) is None, (artist, title)

# Een specifiek afgewezen nummer mag nooit opnieuw via een van de
# radiobronnen of Duyster naar Spotify gaan; andere Eefje-tracks blijven.
user_exclusions = json.loads(
    Path(__file__).with_name("vuurland_user_exclusions.json").read_text(encoding="utf-8")
)
assert ["eefje de visser", "onomkeerbaar"] not in user_exclusions["pairs"]

source = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
tree = ast.parse(source)
functions = {x.name: x for x in tree.body if isinstance(x, ast.FunctionDef)}
collector = ast.get_source_segment(source, functions["v96_collect_live_plays"])
sync = ast.get_source_segment(source, functions["sync"])
assert 'v101_radio_key(artist, title) in V101_EXCLUDED_RADIO_TRACKS' in collector
assert 'sid != "dark_edge" and global_music_reject_reason(artist, title)' in collector
assert 'item.get("source") == "dark_edge" or not global_music_reject_reason(' in sync
assert 'global_music_reject_reason(artist, title)' in sync
assert 'None if item.get("source") == "dark_edge" else' in sync
assert "DUYSTER_ENQUEUE_INTERVAL_SECONDS = 120" in Path(__file__).with_name(
    "duyster_archive_fifo.py").read_text(encoding="utf-8")
assert "SPOTIFY_SEARCH_HTTP_LIMIT = 1" in source
assert "max_additions_per_round = 1" in source
print("✅ Andere bronnen: oude muziekuitsluitingen; Dark Edge alleen bronfilter; Duyster-tempo en Spotify-limieten intact.")

# v313: same targeted taste policy applies to the Dark Edge exception path.
from dark_edge_filter import dark_edge_reject_reason
for artist in (
    "Beastie Boys", "BEASTIE BOYS", "The Beastie Boys",
    "Band feat. Beastie Boys", "Beastie Boys (feat. Guest)",
    "De La Soul", "DE LA SOUL", "De La Soul feat. Guest",
    "De La Soul (feat. Guest)", "The Vandals", "Vandals",
    "Run-D.M.C.", "Run DMC", "RUN-DMC", "Public Enemy", "N.W.A.", "NWA",
):
    for reject in (global_music_reject_reason, dark_edge_reject_reason):
        assert reject(artist, "Synthetic Test Title"), artist
for artist in (
    "Sampha", "Loyle Carner", "FKA twigs", "Blood Orange", "Mk.gee",
    "Massive Attack", "Portishead", "Amenra", "The Chemical Brothers",
    "Gorillaz feat. De La Soul", "Gorillaz (feat. De La Soul)",
    "De La Soul Tribute", "Beastie Boys Tribute", "Unknown Atmospheric Artist",
):
    for reject in (global_music_reject_reason, dark_edge_reject_reason):
        assert reject(artist, "Synthetic Test Title") is None, artist
print("v313: targeted primary-artist exclusions, open discovery and cross-genre collaborations preserved.")

# Dec 25: the owner likes Drake's R&B, not all Drake rap. Apply the
# same exact primary-credit policy in Dark Edge and other sources.
for artist,title in (
    ("Drake","Marvins Room"),("Drake","Marvin's Room"),
    ("Drake","Jungle"),("Drake (feat. Majid Jordan)","Hold On, We're Going Home"),
    ("Drake, SZA","Slime You Out (feat. SZA)"),
    ("Drake","Fire & Desire"),("Drake","Bahamas Promises"),
    ("SZA feat. Drake","Synthetic Title"),("Drake Bell","Synthetic Title"),
    ("Tyler, The Creator","Synthetic Title"),("Loyle Carner","Synthetic Title"),
    ("NewDad","Synthetic Title"),("Bleech 9:3","Synthetic Title"),
):
    for reject in (global_music_reject_reason,dark_edge_reject_reason):
        assert reject(artist,title) is None,(artist,title)
for artist,title in (
    ("Drake","God's Plan"),("Drake & 21 Savage","Rich Flex"),
    ("Drake feat. SZA","Slime You Out (Live)"),
    ("Drake","Slime You Out feat. SZA Live"),
    ("Drake","Unknown Track"),("Drake","Jungle Remix"),
):
    for reject in (global_music_reject_reason,dark_edge_reject_reason):
        assert reject(artist,title),(artist,title)
print("Drake exact R&B track preference; other artists and Drake guest credits preserved.")

# Dec 25: atmospheric Travis Scott and Don Toliver only, no blanket
# trap expansion and no unrelated artist or featured-artist block.
for artist,title in (
    ("Travis Scott","ASTROTHUNDER"),("Travis Scott","SKELETONS"),
    ("Travis Scott","STOP TRYING TO BE GOD"),
    ("Travis Scott (feat. Don Toliver)","WHAT TO DO?"),
    ("Don Toliver","Swangin’ on Westheimer"),
    ("Don Toliver","Euphoria (feat. Travis Scott & Kaash Paige)"),
    ("Don Toliver","Drugs N Hella Melodies (feat. Kali Uchis)"),
    ("Don Toliver","No Idea"),("SZA feat. Travis Scott","Synthetic Title"),
    ("Travis Scott Tribute","Synthetic Title"),
):
    for reject in (global_music_reject_reason,dark_edge_reject_reason):
        assert reject(artist,title) is None,(artist,title)
for artist,title in (
    ("Travis Scott","MELTDOWN"),("Travis Scott","ASTROTHUNDER (Live)"),
    ("Don Toliver","Unknown Track"),("Don Toliver","No Idea (Remix)"),
    ("Don Toliver","Euphoria feat. Guest Live"),
):
    for reject in (global_music_reject_reason,dark_edge_reject_reason):
        assert reject(artist,title),(artist,title)
print("Selective atmospheric artist tracks only; unrelated artist/guest credits unaffected.")


# Dec 25: selective reconsideration, exact identities only. Amenra, Tool and
# the broader atmospheric post-metal scene do not require exceptions.
for artist, title in (
    ("Blink-182", "Adam's Song"), ("Blink 182", "I Miss You"),
    ("blink-182", "Adam’s Song (2011 Remastered Version)"),
    ("Blink-182 feat. Robert Smith", "All of This"),
    ("Turnstile & Blood Orange", "Alien Love Call"),
    ("Turnstile", "ALIEN LOVE CALL (feat. Blood Orange)"),
    ("Turnstile", "Underwater Boi"), ("Turnstile", "Seein' Stars"),
    ("Green Day", "Boulevard of Broken Dreams"), ("Green Day", "Good Riddance (Time of Your Life)"),
    ("The Clash", "The Guns of Brixton"), ("Linkin Park", "My December"),
    ("Disclosure feat. London Grammar", "Help Me Lose My Mind"),
    ("Disclosure, AlunaGeorge", "White Noise"),
    ("Disclosure", "Magnets (feat. Lorde)"), ("SPRINTS", "Literary Mind"),
    ("A Place to Bury Strangers", "Keep Slipping Away"),
    ("Amenra", "Synthetic Atmospheric Track"), ("Tool", "Synthetic Progressive Track"),
    ("Cult of Luna", "Synthetic Atmospheric Track"), ("Russian Circles", "Synthetic Atmospheric Track"),
    ("ISIS", "Synthetic Atmospheric Track"), ("Pelican", "Synthetic Atmospheric Track"),
    ("Unknown Post-Metal Artist", "Synthetic Track"),
):
    for reject in (global_music_reject_reason, dark_edge_reject_reason):
        assert reject(artist, title) is None, (artist, title, reject(artist, title))
for artist, title in (
    ("Blink-182", "Unreviewed Track"), ("Turnstile", "Unreviewed Track"),
    ("Turnstile", "Alien Love Call (Live)"), ("Turnstile", "Alien Love Call (Other Remix)"),
    ("Turnstile & Slayer", "Alien Love Call"), ("Turnstile feat. Slayer", "Alien Love Call"),
    ("Turnstile", "Alien Love Call (feat. Slayer)"), ("Disclosure feat. Sam Smith", "Latch"),
    ("Disclosure feat. Eliza Doolittle", "You & Me (Flume remix)"),
    ("Disclosure", "Help Me Lose My Mind (Live)"), ("SPRINTS", "Unreviewed Track"),
    ("A Place to Bury Strangers", "Unreviewed Track"),
    ("Green Day", "Boulevard of Broken Dreams (Demo)"),
    ("Linkin Park", "Unreviewed Track"), ("The Clash", "Unreviewed Track"),
    ("Other Band feat. Disclosure", "Magnets"),
    ("Lambrini Girls", "Synthetic Track"), ("Fat Dog", "Synthetic Track"),
):
    for reject in (global_music_reject_reason, dark_edge_reject_reason):
        assert reject(artist, title), (artist, title)
for artist in ("Metallica", "Cannibal Corpse", "Slayer", "Napalm Death", "Rammstein", "Lorna Shore"):
    assert global_music_reject_reason(artist, "Synthetic Track"), artist
print("Selective alternative recordings; post-metal discovery intact, personal exclusions preserved.")

# Owner correction: no Dyscordia or All Along; do not ban all Brutus.
for reject in (global_music_reject_reason, dark_edge_reject_reason):
    assert reject("Dyscordia", "Synthetic Track")
    assert reject("Brutus", "All Along")
    assert reject("Brutus", "All Along (Live)")
    assert reject("Brutus", "Synthetic Different Track") is None
    assert reject("STAKE", "Synthetic Track") is None
    assert reject("Psychonaut", "Synthetic Track") is None
