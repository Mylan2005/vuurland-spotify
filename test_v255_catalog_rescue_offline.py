"""v255: confirmed studio catalog queries and Search 5xx without global pause."""
from pathlib import Path
from v255_catalog_rescue import (
    catalog_metadata as metadata,
    safe_catalog_album_query as query,
    catalog_verified_retry as retry,
)
assert metadata("Martin Kohlstedt", "ELL (Christian Löffler Rework)") == (
    "Martin Kohlstedt", "ELL - Christian Loeffler Rework")
assert metadata("Elbow", "On a Day Like This") == ("Elbow", "One Day Like This")
assert metadata("Chicane vs. Natasha Bedingfield", "Bruised Water (Michael Woods Edit)") == (
    "Chicane feat. Natasha Bedingfield", "Bruised Water - Michael Woods Edit")
for artist, title, album in (
    ("Curve", "Chinese Burn", "Come Clean"),
    ("Palace Brothers", "You Will Miss Me When I Burn", "Days in the Wake"),
    ("Beady Eye", "For Anyone", "Different Gear, Still Speeding"),
):
    assert query(artist, title, 0) is None
    assert query(artist, title, 1) == f'"{artist}" "{title}" "{album}"'
    assert retry(artist, title)
for artist, title in (
    ("Curve", "Chinese Burn - Lunatic Calm Mix"),
    ("Curve", "Chinese Burn (Live)"),
    ("Other Band", "Chinese Burn"),
    ("Beady Eye", "For Anyone (Remix)"),
    ("Palace Brothers", "You Will Miss Me When I Burn (Live)"),
    ("Martin Kohlstedt", "ELL (Other Rework)"),
    ("Elbow", "One Day Like This"),
    ("Other Band", "On a Day Like This"),
    ("Chicane vs. Natasha Bedingfield", "Bruised Water (Original Radio Edit)"),
    ("Chicane vs. Natasha Bedingfield", "Bruised Water (Michael Woods Remix Dub)"),
    ("Chicane", "Bruised Water (Michael Woods Edit)"),
):
    assert metadata(artist, title) == (artist, title)
    assert query(artist, title, 1) is None
    assert not retry(artist, title)

src = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
matching = src[src.index("def find_spotify_track("):src.index("def add_tracks(")]
assert matching.index("v101_original_key = v101_radio_key(artist, title)") < matching.index("v255_catalog_metadata(artist, title)")
assert "query = v255_catalog_album_query(*v101_original_key, search_variant) or query" in matching
assert "v211_version_guard(" in matching
assert "has_unrequested_performance_modifiers(" in matching
assert "safe_remix_original_fallback(" in matching
api = src[src.index("def spotify_request("):src.index("\ndef get_playlist(",src.index("def spotify_request("))]
assert 'cache["__spotify_server_error_until"] = max(' not in api[api.index("if is_search:",api.index("if response.status_code in (500, 502, 503, 504):")):api.index("server_errors += 1")]
assert "Spotify Search HTTP" in api
sync = src[src.index("def sync("):]
assert "if v255_search_server_failure(error):" in sync
assert 'live_queue.append(live_queue.pop(0))' in sync
assert 'item["_v34_retry_at"] = int(time.time()) + 3600' in sync
r = Path(__file__).with_name("v203_matcher_upgrade_requeue.py").read_text(encoding="utf-8")
assert "v255_catalog_verified_retry" in r
assert '"v255_catalog_verified_retry"' in r
assert "_MIN_GAP = 6 * 3600" in r
print("✅ v255: albumgerichte bestaande retry, veilige matcher, Spotify Search 5xx zonder globale pauze.")

# 2026-12-05 regression cases: complete source metadata, no dropped versions.
for raw_artist, raw_title, artist, title in (
    ("COCTEAU TWINS", "Glass Candle Grenads", "Cocteau Twins", "Glass Candle Grenades"),
    ("RHYE", "A White Shade Of Pale", "Rhye", "A Whiter Shade Of Pale - Recorded at Spotify Studios NYC"),
    ("Kenny Beats", "11 Kenny Beats Last Words", "Kenny Beats", "Last Words"),
    ("Chris Carter's Chemistry Lessons Volume One", "Blissters", "Chris Carter", "Blissters"),
    ("SOLAL FEAT. SAM BUSH & MELONIE CANNON", "Psycho Girls & Psycow Boys (Haaksman & Haaksman Remix)", "Philippe Cohen Solal feat. Melanie Cannon & Sam Bush", "Psycho Girls & Psycow Boys (Haaksman & Haaksman Remix)"),
    ("Secrets of the third planet/S3P", "Здесь", "Secrets of the third Planet", "Здесь"),
    ("Other Band", "03 Other Band Distinctive Song (Live)", "Other Band", "Distinctive Song (Live)"),
):
    assert metadata(raw_artist, raw_title) == (artist, title), (raw_artist, raw_title)
    assert retry(raw_artist, raw_title)
for artist, title in (
    ("Kenny Beats", "11 Last Words"),
    ("Kenny Beats", "11 Kenny Beatsmore Last Words"),
    ("Kenny Beats", "1989 Kenny Beats Last Words"),
    ("Cocteau Twins", "Glass Candle Grenads (Live)"),
    ("Rhye", "A White Shade Of Pale (Remix)"),
    ("Solal", "Psycho Girls & Psycow Boys (Haaksman & Haaksman Remix)"),
    ("Marteria x Lambert x Stefan Marx", "Niemand bringt Marten um (Lambert Rework)"),
    ("Sloen & Swan Porter", "If We Meet Again Somehow (Instrumental version)"),
):
    assert metadata(artist, title) == (artist, title)
assert query("Kenny Beats", "11 Kenny Beats Last Words", 1) == '"Kenny Beats" "Last Words" "LOUIE"'
assert query("Cocteau Twins", "Glass Candle Grenads", 1) == '"Cocteau Twins" "Glass Candle Grenades" "Head Over Heels"'
assert query("Chris Carter's Chemistry Lessons Volume One", "Blissters", 1) == '"Chris Carter" "Blissters" "Chemistry Lessons Volume 1"'
assert query("Kenny Beats", "11 Kenny Beats Last Words", 0) is None
print("Dec 5 metadata regressions passed.")

from v255_catalog_rescue import final_search_hint
assert final_search_hint("Stimming x Lambert", "Edelweiss", {}, 1) == 'artist:"Stimming x Lambert" track:"Edelweiss"'
assert final_search_hint("Stan Forebee, Josh Jacobson & The Field Tapes", "Snowland Sunset (feat. Kennebec)", {}, 1) == 'artist:"Stan Forebee" track:"Snowland Sunset"'
assert final_search_hint("Cocteau Twins", "Glass Candle Grenads", {}, 1) == '"Cocteau Twins" "Glass Candle Grenades" "Head Over Heels"'
assert final_search_hint("Other Artist", "Distinctive Candle Grenads", {}, 2) == 'artist:"Other Artist" "Distinctive Candle"'
assert final_search_hint("Other Artist", "Distinctive Candle Grenads", {}, 1) is None
assert final_search_hint("Other Artist", "Distinctive Candle Grenads (Live)", {}, 2, protected=True) is None
assert final_search_hint("Stimming x Lambert", "Edelweiss", {"v272_queries": ['artist:"Stimming x Lambert" track:"Edelweiss"']}, 1) is None
assert final_search_hint("Other Artist", "Distinctive Candle Grenads", {}, 0) is None
assert matching.index("_v278_hint = v278_final_search_hint(") < matching.index("v272.remember_query(matcher_state, query)")
print("Dec 5 bounded final query regressions passed.")


# v281: source-independent normalization, bounded search only, and requeue.
from v255_catalog_rescue import v281_metadata, v281_retry_relevant
assert metadata("GusGus", "Blue Mug (Demo Version)") == ("GusGus", "Blue Mug (Demo)")
assert metadata("The Hoops", "Gemini") == ("Hoops", "Gemini")
assert metadata("HVOB", "The Lack Of You (AUT)") == ("HVOB", "The Lack Of You")
assert metadata("Roedelius & Story", "Crisscrossing") == ("Roedelius & Tim Story", "Crisscrossing")
assert metadata("WILLOW", "Meet Me At Our Spot (w/ THE ANXIETY)") == ("THE ANXIETY feat. WILLOW & Tyler Cole", "Meet Me At Our Spot")
assert metadata("Charli xcx", "Guess (f Billie Eilish)") == ("Charli xcx", "Guess (feat. Billie Eilish)")
assert metadata("Example", "Another Song [ft. Another Artist]") == ("Example", "Another Song (feat. Another Artist)")
assert metadata("Example", "Song (w/ Another Artist)") == ("Example", "Song (feat. Another Artist)")
assert metadata("Sundreamer & edapollo", "Vhs Tapes 1993 - 1996") == ("Sundreamer & edapollo", "Vhs Tapes 1993-1996")
for a, t in [
    ("Other Band", "Gemini (Live)"),
    ("Other Band", "Track (AUT)"),
    ("Other Band", "Track (F Minor)"),
    ("Other Band", "Track (f Artist...)"),
    ("Other Band", "Track (Named Remix)"),
    ("Other Band", "Track (Instrumental Version)"),
    ("Other Band", "Track (Demo Version Live)"),
]:
    assert v281_metadata(a, t) == (a, t), (a, t)
assert final_search_hint("Justice", "Flower in a Hurricane (f Tame Impala, SZA, King Gizzard...)", {}, 1) == 'artist:"Justice" track:"Flower in a Hurricane"'
assert final_search_hint("The Example", "Song", {}, 1) == 'artist:"Example" track:"Song"'
assert final_search_hint("The Example", "Song (Live)", {}, 1, protected=True) is None
assert final_search_hint("The Example", "Song", {"queries": ['artist:"Example" track:"Song"']}, 1) is None
assert v281_retry_relevant("GusGus", "Blue Mug (Demo Version)")
assert not v281_retry_relevant("Example", "Song (Live)")
assert '"v281_general_metadata_recovery"' in r
print("v281 general metadata regression cases passed.")

# Dec 7: exact verified catalog spelling and aliases, preserve versions and guest.
assert metadata("Bon Iver", "Roslyn (with St. Vincent)") == ("Bon Iver", "Rosyln (feat. St. Vincent)")
assert metadata("The Ocean Collective", "Permian / The Great Dying") == ("The Ocean", "Permian: The Great Dying")
from v203_matcher_upgrade_requeue import applicable_rules
for a, t in [("Bon Iver", "Roslyn (with St. Vincent)"), ("The Ocean Collective", "Permian / The Great Dying")]:
    assert retry(a, t)
    assert "v283_verified_dec7_metadata" in applicable_rules(a, t)
for a, t in [("Bon Iver", "Roslyn (with Other Artist)"), ("Other Artist", "Roslyn (with St. Vincent)"), ("The Ocean Collective", "Permian / The Great Dying (Live)"), ("Kokomo", "Rund um den Tegernsee")]:
    assert metadata(a, t) == (a, t)
    assert "v283_verified_dec7_metadata" not in applicable_rules(a, t)

assert final_search_hint("Example", "Another Song (with Guest Artist)", {}, 1) == 'artist:"Example" track:"Another Song"'
assert final_search_hint("Example", "Opening / Second Chapter", {}, 1) == 'artist:"Example" track:"Opening: Second Chapter"'
assert final_search_hint("Example", "Opening / Second Chapter (Live)", {}, 1) is None
assert final_search_hint("Example", "Opening / Second Chapter", {}, 1, protected=True) is None


# Dec 7 late report: exact artist/title repairs and album-focused search only.
from v255_catalog_rescue import dec7_retry_relevant
for a,t,ca,ct in [
    ("JUSTICE VS. SIMIAN","We Are Your Friends","Justice feat. Simian","We Are Your Friends - Justice Vs Simian"),
    ("May & Robot Koch","Bad Kingdom","May The Muse feat. Robot Koch","Bad Kingdom"),
    ("UpcDowncLeftcRightcAbc + Start","The Creeping Fear","Upcdownc","The Creeping Fear"),
]:
    assert metadata(a,t) == (ca,ct)
    assert dec7_retry_relevant(a,t)
    assert "dec7_late_catalog_recovery" in applicable_rules(a,t)
for a,t,sa,album in [
    ("Buffalo Rodeo","Compass","Buffalo Rodeo","Home Videos"),
    ("Avalyn","When We Were Nothing","Avalyn","When We Were Nothing"),
    ("UpcDowncLeftcRightcAbc + Start","The Creeping Fear","Upcdownc","Embers"),
    ("Glasvegas","Please Come Back Home","Glasvegas","A Snowflake Fell (And It Felt Like A Kiss)"),
    ("May & Robot Koch","Bad Kingdom","May The Muse","Gold"),
    ("Mantis","Malpurajo","Mantis","Magnolia"),
    ("Stars","From The Night","Stars","No One Is Lost"),
    ("Stimming x Lambert","Trauerweide","Stimming x Lambert","Exodus"),
]:
    assert query(a,t,0) is None
    assert query(a,t,1) == f'"{sa}" "{t}" "{album}"'
    assert "dec7_late_catalog_recovery" in applicable_rules(a,t)
for a,t in [
    ("Justice vs. Simian","We Are Your Friends (Live)"),
    ("May & Robot Koch","Bad Kingdom (Remix)"),
    ("Other Band","Compass"),
    ("Stars","From The Night (Acoustic)"),
    ("Mr. Probz","Waves (Robin Schulz )"),
]:
    assert metadata(a,t) == (a,t)
    assert not dec7_retry_relevant(a,t)
    assert query(a,t,1) is None
print("Dec 7 late report: exact corrections, album hints and scoped retries.")

# Dec 8 verified metadata; no guessed title for numbered radio placeholders.
from v255_catalog_rescue import dec8_retry_relevant
from dark_edge_filter import dark_edge_reject_reason
from vuurland_music_policy import global_music_reject_reason
assert metadata("Samaris", "I Would Come To Be Happy") == ("Samaris", "Ég Vildi Fegin Verða")
assert query("Samaris", "I Would Come To Be Happy", 1) == '"Samaris" "Ég Vildi Fegin Verða" "Silkidrangar"'
assert query("Varnish La Piscine", "LETS TALK", 1) == '"Varnish La Piscine" "LETS TALK" "LETS TALK"'
for a, t in [("Samaris", "I Would Come To Be Happy"), ("Varnish La Piscine", "LETS TALK")]:
    assert dec8_retry_relevant(a, t)
    assert "dec8_exact_catalog_recovery" in applicable_rules(a, t)
assert metadata("Moon Wiring Club", "Track 03") == ("Moon Wiring Club", "Track 03")
assert not dec8_retry_relevant("Moon Wiring Club", "Track 03")
assert metadata("Samaris", "I Would Come To Be Happy (Live)") == ("Samaris", "I Would Come To Be Happy (Live)")
assert final_search_hint("Example", "Dont Go", {}, 1) == 'artist:"Example" track:"don\'t Go"'
assert final_search_hint("Example", "Dont Go (Live)", {}, 1, protected=True) is None
assert dark_edge_reject_reason("PETER FOX", "Alles neu")
assert global_music_reject_reason("Peter Fox", "Alles neu (Remaster)")
assert not dark_edge_reject_reason("Other Artist", "Alles neu")
print("Dec 8 exact catalog metadata, search typography and German recording guard passed.")

# Dec 8 evening: verified exact release hints and guarded chapter retrieval.
from v255_catalog_rescue import dec8_evening_retry_relevant
for a,t,album in [
    ("The Ocean","Islands I","Islands / Tides"),
    ("Nerina Pallot","Blood Is Blood","Dear Frustrated Superstar"),
    ("William Orbit","Bubble Universe","Hello Waveforms"),
]:
    assert query(a,t,0) is None
    assert query(a,t,1)==f'"{a}" "{t}" "{album}"'
    assert dec8_evening_retry_relevant(a,t)
    assert "dec8_evening_verified_release" in applicable_rules(a,t)
for a,t in [("The Ocean","Islands II"),("William Orbit","Bubble Universe (Instrumental)"),("Nerina Pallot","Blood Is Blood (Live)")]:
    assert metadata(a,t)==(a,t)
    assert not dec8_evening_retry_relevant(a,t)
    assert query(a,t,1) is None
assert final_search_hint("The Ocean","Islands I",{"queries":['"The Ocean" "Islands I" "Islands / Tides"']},2)=='artist:"The Ocean" track:"Islands 1"'
assert final_search_hint("Example","Long Chapter III",{},1)=='artist:"Example" track:"Long Chapter 3"'
assert final_search_hint("Example","Who Am I",{},1) is None
assert final_search_hint("Example","Long Chapter III",{},1,protected=True) is None
assert '("nerina pallot", "blood is blood"): "3wiVjOemlYSXKWWaTcTm6n"' in src
print("Dec 8 evening: exact albums, Spotify locator and chapter retrieval guards passed.")

# Exact user-confirmed correction; no general guessing of short titles.
assert metadata("HOZIER","Someone")==("Hozier","Someone New")
assert query("Hozier","Someone",1)=='"Hozier" "Someone New" "Hozier"'
assert "dec8_hozier_user_confirmed_title" in applicable_rules("Hozier","Someone")
for a,t in [("Other Artist","Someone"),("Hozier","Someone (Live)"),("Hozier","Someone (Remix)"),("Hozier","Someone Else")]:
    assert metadata(a,t)==(a,t)
    assert "dec8_hozier_user_confirmed_title" not in applicable_rules(a,t)
    assert query(a,t,1) is None
q1='artist:"Example Artist" "A Distinctive Long Song"'
q2='"Example Artist" A Distinctive Long Song'
assert final_search_hint("Example Artist","A Distinctive Long Song…",{},1)==q1
assert final_search_hint("Example Artist","A Distinctive Long Song...",{"queries":[q1]},2)==q2
assert final_search_hint("Example Artist","A Distinctive Long Song",{},1) is None
assert final_search_hint("Example Artist","Someone...",{},1) is None
assert final_search_hint("Example Artist","A Distinctive Long Song (Live)...",{},1) is None
assert final_search_hint("Example Artist","A Distinctive Long Song…",{},1,protected=True) is None
print("Confirmed Hozier correction and bounded explicit truncation searches passed.")
