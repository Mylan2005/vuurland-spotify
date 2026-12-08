from v269_candidate_pipeline import rank_candidates, ambiguous, snapshot_candidates, capture, replay_cases
a=(0,1,5,2.1,0,"uri-a","isrc-a","Song","Artist","exact title","ordinary")
b=(0,1,5,2.09,-1,"uri-b","isrc-b","Song","Artist","exact title","ordinary")
assert rank_candidates([b,a])==[a,b]
assert ambiguous(a,b,[],str)
assert not ambiguous(a,b[:6]+("isrc-a",)+b[7:],[],str)
raw={"id":"a","uri":"uri-a","name":"Song","artists":[{"name":"Artist","id":"a"}],"is_playable":False,"secret":"omit"}
items=snapshot_candidates([raw])
assert "secret" not in items[0] and items[0]["is_playable"] is False
cache={}
capture(cache,"Artist","Song",{"request_kind":"search","replay_items":items},False,0,"radio")
assert len(replay_cases(cache))==1
from v269_replay_offline import run
result=run(cache)
assert len(result)==1 and result[0]["outcome"]=="still_rejected",result
capture(cache,"Artist","Song",{},True,0,"radio")
assert not replay_cases(cache)
print("V269 ranking, capture and actual offline matcher replay tests passed")

# Previously successful historical fixture must reject after explicit user
# exclusion, without weakening positive assertions for any other recording.
import vuurland_sync as sync
from unittest.mock import patch
fixture={"artist":"Example Artist","title":"Example Song","attempt":0,
         "items":[],"expected_uri":"spotify:track:1234567890123456789012"}
history={"__v273_positive_replay":{"example":fixture}}
with patch.object(sync,"V101_EXCLUDED_RADIO_TRACKS",{("example artist","example song")}):
    result=run(history)
    assert result[0]["outcome"]=="explicitly_excluded",result
with patch.object(sync,"V101_EXCLUDED_RADIO_TRACKS",set()):
    try:
        run(history)
    except AssertionError as error:
        assert "positive replay regression" in str(error),error
    else:
        raise AssertionError("ordinary positive regression was not detected")
print("Historical positive replay respects explicit user exclusions only.")
