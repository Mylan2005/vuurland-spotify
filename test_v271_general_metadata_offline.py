from v271_general_metadata import *
assert complete_credit("Band feat. Guest One & Guest",["Band","Guest One","Guest"])
assert not complete_credit("Band feat. Guest One & Guest",["Band","Guest One"])
assert complete_credit("Singer / Ensemble",["Singer","Ensemble"])
assert not complete_credit("Singer / Ensemble",["Ensemble","Singer"])
assert complete_credit("Project (Member A & Member B)",["Project","Member A","Member B"])
assert complete_credit("Band & Band with Guest",["Band & Band","Guest"])
assert not credit_groups("Band & Band")
assert exact_title_metadata("08 A Long Track Name","A Long Track Name",["Band"])
assert not exact_title_metadata("08 A Long Track Name","A Different Track Name",["Band"])
assert not title_hint("99 Problems")
assert exact_title_metadata("Sonata (Composer Name, 1810)","Sonata",["Pianist","Composer Name"])
assert not exact_title_metadata("Sonata (Composer Name, 1810)","Sonata",["Pianist"])
assert search_hint("Band / Ensemble","A Long Track Name",{},1)
assert not search_hint("Band / Ensemble","A Long Track Name (Live)",{},1)
assert radio_set("live @ Example Radio 1")
assert not radio_set("Live Forever")
print("V271 general metadata and strict credit tests passed")

assert short_feature("Margaret (f Bleachers)") == "Margaret (feat. Bleachers)"
assert short_feature("Track (f. Guest One & Guest Two)") == "Track (feat. Guest One & Guest Two)"
assert short_feature("Sonata (F minor)") == "Sonata (F minor)"
assert short_feature("Track (f Guest...)") == "Track (f Guest...)"
assert bonus_match_core("Serena Ryder", "The Funeral",
    "the funeral [Serena Ryder & The Beauties] - Bonus Version", ["Serena Ryder"]) == "the funeral"
assert bonus_match_core("Band", "A Song", "A Song (Bonus Track)", ["Band"]) == "A Song"
assert not bonus_match_core("Band", "A Song", "A Song [Other Artist] - Bonus Version", ["Band"])
assert not bonus_match_core("Band", "A Song", "A Song [Band & Live Session] - Bonus Version", ["Band"])
assert not bonus_match_core("Band", "A Song", "A Song (Live) - Bonus Track", ["Band"])
assert not bonus_match_core("Band", "A Song", "A Different Song - Bonus Track", ["Band"])
assert not bonus_match_core("Band", "A Song", "A Song - Bonus Track", ["Other Band"])

# Real production matcher against mocked catalog, no live API or state writes.
import os
from unittest.mock import patch
os.environ.setdefault("SPOTIFY_CLIENT_ID", "offline_test")
os.environ.setdefault("SPOTIFY_CLIENT_SECRET", "offline_test")
os.environ.setdefault("SPOTIFY_REFRESH_TOKEN", "offline_test")
import vuurland_sync as sync
def row(title, names, tag):
    return {"name":title,"artists":[{"name":n} for n in names],
            "uri":"spotify:track:V277"+tag,"id":"V277"+tag,
            "external_ids":{"isrc":"BEAAA26000"+tag},
            "album":{"name":"Test Deluxe"},"is_playable":True}
def check(a,t,items,expected):
    with patch.object(sync,"spotify_request",return_value={"tracks":{"items":items}}), patch.object(sync,"load_cache",return_value={}):
        assert sync.find_spotify_track(a,t) == expected, (a,t,expected)
good=row("Margaret (feat. Bleachers)",["Lana Del Rey","Bleachers"],"1")
wrong=row("Margaret",["Lana Del Rey"],"2")
check("Lana Del Rey","Margaret (f Bleachers)",[wrong,good],good["uri"])
check("Lana Del Rey","Margaret (f Bleachers)",[wrong],None)
bonus=row("the funeral [Serena Ryder & The Beauties] - Bonus Version",["Serena Ryder"],"3")
check("Serena Ryder","The Funeral",[bonus],bonus["uri"])
assert sync.radio_matches_playlist("Serena Ryder","The Funeral",sync.make_playlist_keys(bonus))
assert sync.radio_matches_playlist("Lana Del Rey","Margaret (f Bleachers)",sync.make_playlist_keys(good))
print("V277: short guest credits, exact bonus metadata, negative controls and dedupe passed")

# Confirmed truncated broadcast year: local history must catch the duplicate,
# while legitimate numeric song titles and other artists remain untouched.
waterboys = row("The Whole of the Moon - 2004 Remaster", ["The Waterboys"], "4")
waterboys_keys = sync.make_playlist_keys(waterboys)
assert sync.radio_matches_playlist("The Waterboys", "The Whole Of The Moon 198", waterboys_keys)
assert not sync.radio_matches_playlist("Other Band", "The Whole Of The Moon 198", waterboys_keys)
assert sync.v262_metadata("The Waterboys", "The Whole Of The Moon 198") == ("The Waterboys", "The Whole of the Moon")
assert sync.v262_metadata("Other Band", "The Whole Of The Moon 198")[1] == "The Whole Of The Moon 198"
assert sync.v262_metadata("Band", "198")[1] == "198"
assert sync.v262_metadata("The Waterboys", "The Whole Of The Moon 198 (Live)")[1] == "The Whole Of The Moon 198 (Live)"
print("V280: verified truncated year correction and historical dedupe")


# A Spotify project can be one literal combined artist, not two artist IDs.
assert exact_joint_duo("Stimming x Lambert", ["Stimming x Lambert"])
assert exact_joint_duo("  Artist A x Artist B ", ["artist a X artist b"])
assert not exact_joint_duo("Stimming x Lambert", ["Stimming"])
assert not exact_joint_duo("Stimming x Lambert", ["Lambert"])
assert not exact_joint_duo("Stimming x Lambert", ["Stimming x Lambert Tribute"])
assert not exact_joint_duo("Stimming x Lambert", ["Stimming x Lambert", "Other"])
assert not exact_joint_duo("Stimming x Lambert", ["Stimming & Lambert"])
joint = row("Trauerweide", ["Stimming x Lambert"], "5")
wrong_joint = row("Trauerweide", ["Stimming"], "6")
wrong_title = row("Another Track", ["Stimming x Lambert"], "7")
check("Stimming x Lambert", "Trauerweide", [wrong_joint, joint], joint["uri"])
check("Stimming x Lambert", "Trauerweide", [wrong_joint, wrong_title], None)
check("Stimming x Lambert", "Trauerweide", [row("Trauerweide - Live", ["Stimming x Lambert"], "8")], None)
assert sync.v81_catalog_locator("Oh Hiroshima", "Holding Rivers") == "2hePbgQ0agdXo3bVw5WI2u"
assert sync.v81_catalog_locator("Charli xcx", "Guess (f Billie Eilish)") == "0Do1AZJJ03M0g8MmzUXLYf"
assert not sync.v81_catalog_locator("Charli xcx", "Guess")
from v203_matcher_upgrade_requeue import applicable_rules
assert "dec7_exact_joint_catalog_retry" in applicable_rules("Stimming x Lambert", "Trauerweide")
assert "dec7_exact_joint_catalog_retry" in applicable_rules("Oh Hiroshima", "Holding Rivers")
assert "dec7_exact_joint_catalog_retry" in applicable_rules("Charli xcx", "Guess (f Billie Eilish)")
assert "dec7_exact_joint_catalog_retry" not in applicable_rules("Charli xcx", "Guess")
print("Dec 7 combined duo, verified locator and scoped retry regression tests")


# Exercise verified locators through the actual matcher (GET /tracks, not Search).
def check_locator(a, t, catalog_id, catalog_title, credits, expected):
    candidate = row(catalog_title, credits, "9")
    candidate.update(id=catalog_id, uri="spotify:track:" + catalog_id)
    with patch.object(sync, "spotify_request", return_value=candidate) as request, patch.object(sync, "load_cache", return_value={}):
        result = sync.find_spotify_track(a, t)
        assert result == (candidate["uri"] if expected else None), (a, t, result)
        request.assert_called_once_with("GET", "/tracks/" + catalog_id, params={"market": "from_token"})
check_locator("Oh Hiroshima", "Holding Rivers", "2hePbgQ0agdXo3bVw5WI2u", "Holding Rivers", ["Oh Hiroshima"], True)
check_locator("Charli xcx", "Guess (f Billie Eilish)", "0Do1AZJJ03M0g8MmzUXLYf", "Guess featuring billie eilish", ["Charli xcx", "Billie Eilish"], True)
check_locator("Charli xcx", "Guess (f Billie Eilish)", "0Do1AZJJ03M0g8MmzUXLYf", "Guess", ["Charli xcx"], False)

# General short-title rescue, not a Charli-specific exception.
featured = row("Stay featuring Guest Name", ["Example Band", "Guest Name"], "10")
check("Example Band", "Stay (f Guest Name)", [featured], featured["uri"])
check("Example Band", "Stay (f Guest Name)", [row("Stay featuring Other Guest", ["Example Band", "Other Guest"], "11")], None)
check("Example Band", "Stay (f Guest Name)", [row("Away featuring Guest Name", ["Example Band", "Guest Name"], "12")], None)
