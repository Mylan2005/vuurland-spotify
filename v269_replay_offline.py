"""Replay actual observed misses in isolation, using the production matcher.
No live Spotify calls or state mutations. Unconfirmed misses are review cases,
not fabricated expected positives. Previously rejected unsafe tracks stay rejected.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch
from v269_candidate_pipeline import replay_cases

def run(cache):
    # Import with a disposable data directory and non-secret dummy client ID.
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "VUURLAND_DATA_DIR":tmp,"SPOTIFY_CLIENT_ID":"offline-replay"}):
        import vuurland_sync as sync
        reports=[]
        positives = list(cache.get("__v273_positive_replay", {}).values())[:100]
        for case in replay_cases(cache) + positives:
            items=case["items"]
            def fake_request(method, path, **kwargs):
                if method=="GET" and path=="/search":
                    return {"tracks":{"items":items}}
                if method=="GET" and path.startswith("/tracks/"):
                    return next((x for x in items if x.get("id")==path.rsplit("/",1)[-1]),{})
                raise AssertionError("Unexpected replay request")
            with patch.object(sync,"spotify_request",side_effect=fake_request), \
                 patch.object(sync,"load_cache",return_value={}), \
                 patch.object(sync,"save_cache",side_effect=AssertionError("replay attempted write")), \
                 patch("requests.sessions.Session.request",side_effect=AssertionError("network forbidden")), \
                 contextlib.redirect_stdout(io.StringIO()):
                state={}
                uri=sync.find_spotify_track(case["artist"],case["title"],
                    search_variant=int(case.get("attempt",0)),matcher_state=state)
            # A previously matched recording may be explicitly rejected later.
            # In that case the live matcher's rejection is the new expected
            # result; keep running the matcher and assert that it really blocks.
            explicitly_excluded = sync.v101_radio_key(case["artist"], case["title"]) in sync.V101_EXCLUDED_RADIO_TRACKS
            if explicitly_excluded:
                assert uri is None, ("excluded recording replay accepted", case["artist"], case["title"], uri)
            elif case.get("expected_uri"):
                expected = next((x for x in items if x.get("uri")==case["expected_uri"]), {})
                actual = next((x for x in items if x.get("uri")==uri), {})
                code = (expected.get("external_ids") or {}).get("isrc")
                same_recording = bool(code and code == (actual.get("external_ids") or {}).get("isrc"))
                assert uri == case["expected_uri"] or same_recording, ("positive replay regression", case["artist"], case["title"], uri)
            if uri:
                selected=next((x for x in items if x.get("uri")==uri),None)
                # Known catalog mappings can bypass search; don't treat these
                # as replay successes unless the captured candidate exists.
                if selected is None:
                    outcome="locator_not_in_snapshot"
                else:
                    assert selected.get("is_playable") is not False
                    assert (selected.get("restrictions") or {}).get("reason")!="market"
                    outcome="candidate_for_review"
            else:
                outcome="explicitly_excluded" if explicitly_excluded else "still_rejected"
            reports.append({"artist":case["artist"],"title":case["title"],
                            "outcome":outcome,"reason":state.get("reason")})
        return reports

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache",required=True)
    args=parser.parse_args()
    p=Path(args.cache)
    if not p.exists():
        print("V269 replay: no saved state; no historical fixtures yet.")
    else:
        cache=json.loads(p.read_text(encoding="utf-8"))
        results=run(cache)
        print("V269 replay:",json.dumps(results,ensure_ascii=False))
        print("V269 replay cases:",len(results))
