"""Explicit remix preference and safe original-version fallback, offline."""
from pathlib import Path
from v243_remix_fallback import safe_remix_original_fallback as allowed

args = dict(requested_version="remix", candidate_version=None,
            search_variant=1, primary_artist_exact=True,
            all_credits_present=True, requested_base="Yet Again",
            candidate_base="Yet Again")
assert allowed(**args)
assert allowed(**{**args, "candidate_version": "remaster"})
assert allowed(**{**args, "requested_version": "mix"})
for change in (
    {"search_variant": 0},
    {"candidate_version": "remix"},
    {"candidate_version": "live"},
    {"candidate_version": "acoustic"},
    {"candidate_version": "karaoke"},
    {"primary_artist_exact": False},
    {"all_credits_present": False},
    {"candidate_base": "Yet Again Tomorrow"},
    {"requested_base": ""},
    {"requested_version": "live"},
):
    assert not allowed(**{**args, **change}), change
assert allowed(**{**args, "requested_base": "The World's End",
                  "candidate_base": "The Worlds End"})
source = Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
assert "v243_remix_original = safe_remix_original_fallback(" in source
assert 'elif wanted_family == "mix":' in source
assert '["ordinary", "remaster"] if v243_remix_original else []' in source
assert "if (not v243_remix_original and not v211_version_guard(" in source
assert "if wanted_family == \"mix\" and candidate_family != \"mix\" and not v243_remix_original:" in source
print("✅ v243: remix first, later exact studio fallback, no unrelated versions.")


# v243 follow-up: independently documented radio 12-inch notation and
# original-song fallback, only after the requested mix had a search chance.
from v243_remix_fallback import mix_parts, exact_mix_label, canonical_mix, original_mix_query
assert mix_parts("Afrika. Shox (12'' Remix)") == ("Afrika. Shox", "12 inch Remix")
assert exact_mix_label("Afrika Shox (12'' Remix)", 'Afrika Shox - 12" Remix')
assert not exact_mix_label("Afrika Shox (12'' Remix)", "Afrika Shox (VW Remix)")
assert not mix_parts("Synthetic Song (Live Remix)")
assert canonical_mix("Synthetic Song [Club Mix]") == "Synthetic Song (Club Mix)"
assert not original_mix_query("Leftfield","Afrika Shox (12 inch Remix)",{},0)
assert original_mix_query("Leftfield","Afrika Shox (12 inch Remix)",{},2) == 'artist:"Leftfield" track:"Afrika Shox"'
assert not allowed(**args,candidate_album="Live at the BBC")
assert not allowed(**args,candidate_album="The Remixes")
assert not allowed(**args,requested_title="Yet Again (Club Remix)",candidate_title="Yet Again Extended")
assert allowed(**args,requested_title="Yet Again (Club Remix)",candidate_title="Yet Again (2011 Remaster)")

import os,tempfile
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
    import vuurland_sync as live
    def candidate(title, ident, credit=None, album="Synthetic Album", playable=True):
        return {"name":title,"artists":[{"name":a} for a in (credit or ["Leftfield","Afrika Bambaataa"])],
                "uri":"spotify:track:"+ident,"id":ident,"album":{"name":album},"is_playable":playable}
    ordinary=candidate("Afrika Shox","synthetic-original")
    requested=candidate('Afrika Shox - 12" Remix',"synthetic-correct-remix")
    wrong_mix=candidate("Afrika Shox (VW Remix)","synthetic-wrong-remix")
    def check(attempt,items,expected):
        state={}
        with patch.object(live,"spotify_request",return_value={"tracks":{"items":items}}) as req, patch.object(live,"load_cache",return_value={}), redirect_stdout(StringIO()):
            found=live.find_spotify_track("Leftfield","Afrika. Shox (12'' Remix)",search_variant=attempt,matcher_state=state)
        assert found==expected, (attempt,expected,found,state.get("reason"),state.get("rejections"))
        req.assert_called_once()
        return req.call_args.kwargs
    check(0,[ordinary],None)
    check(0,[requested,ordinary],"spotify:track:synthetic-correct-remix")
    check(2,[ordinary,requested],"spotify:track:synthetic-correct-remix")
    query=check(2,[ordinary,wrong_mix],"spotify:track:synthetic-original")
    assert "Afrika Shox" in query["params"]["q"]
    check(2,[wrong_mix],None)
    for wrong in [
        candidate("Afrika Shox (Live)","synthetic-live"),
        candidate("Afrika Shox","synthetic-guest-missing",["Leftfield"]),
        candidate("Afrika Shox","synthetic-other-artist",["Other Artist","Afrika Bambaataa"]),
        candidate("Afrika Shox","synthetic-remix-album",album="The Remixes"),
        candidate("Afrika Shox","synthetic-not-playable",playable=False),
        candidate("Afrika Shox Extended","synthetic-wrong-title"),
    ]:
        check(2,[wrong],None)
    for attempt,credit,expected in [(0,["Synthetic Artist","Synthetic Guest"],None),(2,["Synthetic Artist","Synthetic Guest"],"spotify:track:synthetic-bare-original"),(2,["Synthetic Artist"],None)]:
        row={"name":"Synthetic Melody","artists":[{"name":a} for a in credit],"uri":"spotify:track:synthetic-bare-original","id":"synthetic-bare-original","album":{"name":"Synthetic Album"},"is_playable":True}
        with patch.object(live,"spotify_request",return_value={"tracks":{"items":[row]}}) as req, patch.object(live,"load_cache",return_value={}), redirect_stdout(StringIO()):
            found=live.find_spotify_track("Synthetic Artist feat. Synthetic Guest","Synthetic Melody Remix",search_variant=attempt)
        assert found==expected, (attempt, credit, found, expected)
        req.assert_called_once()
print("✅ Requested mix first; verified ordinary fallback on later search, no substitute live/wrong remix/credit.")


# v327: generic explicit edition requests use a same-song ordinary fallback
# on the last already budgeted search, not an extra request.
from v243_remix_fallback import ordinary_version_parts, ordinary_version_query, safe_version_original_fallback
for label in ("Radio Edit", "Extended Version", "Live at Synthetic Hall 2019",
              "Acoustic", "Instrumental", "Demo", "Mono", "Stereo", "Piano Version",
              "Alternate Take 2", "2011 Remaster", "Club Remix", "Special Version",
              "Live Acoustic", "Remix Edit", "Session"):
    assert ordinary_version_parts("Synthetic Melody ("+label+")")[0]=="Synthetic Melody",label
assert ordinary_version_parts("Synthetic Melody [Instrumental] (1990)")[0]=="Synthetic Melody"
assert ordinary_version_parts("Synthetic Melody (Live) (2019 Remaster)")[0]=="Synthetic Melody"
for title in ("Synthetic Melody (Alternate Universe)", "RYD / DARK RED", "Synthetic Melody (Reprise)",
              "Synthetic Melody (Cover Version)", "Synthetic Melody (Medley)", "Synthetic Melody (1990)"):
    assert not ordinary_version_parts(title),title
assert ordinary_version_query("Synthetic Artist","Synthetic Melody (Radio Edit)",{},2)=='artist:"Synthetic Artist" track:"Synthetic Melody"'
assert ordinary_version_query("Synthetic Artist","Synthetic Melody (Radio Edit)",{},1) is None
params=dict(requested_title="Synthetic Melody (Radio Edit)",candidate_title="Synthetic Melody",
            candidate_version=None,candidate_album="Synthetic Album",search_variant=2,
            primary_artist_exact=True,all_credits_present=True)
assert safe_version_original_fallback(**params)
for wrong in ({"search_variant":1},{"candidate_title":"Synthetic Melody Extended"},
              {"candidate_title":"Synthetic Melody Part II"},{"candidate_version":"live"},
              {"candidate_album":"Live at Synthetic Hall"},{"candidate_album":"Acoustic Sessions"},
              {"primary_artist_exact":False},{"all_credits_present":False}):
    assert not safe_version_original_fallback(**{**params,**wrong}),wrong

with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline"}):
    def v327_candidate(title, ident, credit=None, album="Synthetic Album", playable=True):
        return {"name":title,"artists":[{"name":a} for a in (credit or ["Synthetic Artist"])],
                "uri":"spotify:track:"+ident,"id":ident,"album":{"name":album},"is_playable":playable}
    def v327_check(title,attempt,items,expected,artist="Synthetic Artist"):
        state={}
        with patch.object(live,"spotify_request",return_value={"tracks":{"items":items}}) as req, patch.object(live,"load_cache",return_value={}), redirect_stdout(StringIO()):
            found=live.find_spotify_track(artist,title,search_variant=attempt,matcher_state=state)
        assert found==expected,(title,attempt,expected,found,state.get("reason"),state.get("rejections"))
        req.assert_called_once()
        return req.call_args.kwargs
    ordinary=v327_candidate("Synthetic Melody","ordinary")
    for label in ("Radio Edit","Extended Version","Live at Synthetic Hall 2019","Demo","Mono","Stereo","Piano Version","Special Version"):
        title="Synthetic Melody ("+label+")"
        query=v327_check(title,2,[ordinary],"spotify:track:ordinary")
        assert "Synthetic Melody" in query["params"]["q"],(label,query)
    named=v327_candidate("Synthetic Melody (Special Version)","named")
    v327_check("Synthetic Melody (Special Version)",2,[ordinary,named],"spotify:track:named")
    edit=v327_candidate("Synthetic Melody (Radio Edit)","edit")
    v327_check("Synthetic Melody (Radio Edit)",2,[ordinary,edit],"spotify:track:edit")
    for wrong in (v327_candidate("Synthetic Melody","wrong-artist",["Other Artist"]),
                  v327_candidate("Synthetic Melody Part II","wrong-title"),
                  v327_candidate("Synthetic Melody","wrong-album",album="Live at Synthetic Hall"),
                  v327_candidate("Synthetic Melody","unplayable",playable=False)):
        v327_check("Synthetic Melody (Special Version)",2,[wrong],None)
    v327_check("Synthetic Melody (Special Version)",2,[ordinary],None,artist="Synthetic Artist feat. Synthetic Guest")
print("✅ Explicit alternate versions can use the exact ordinary recording on the final existing search.")
