from v273_evidence_learning import *
from v269_replay_offline import run
cache={}
def track(title):
    return {"id":"A"*22,"uri":"spotify:track:"+"A"*22,"name":title,"artists":[{"name":"Sample/Artist","id":"B"*22}],"is_playable":True,"album":{"name":"Album"}}
learn(cache,"Sample Artist","Alpha Omega",track("Alpha & Omega"),"structural title")
assert learned(cache,"Sample Artist") is None
learn(cache,"Sample Artist","Other Song",track("Other Song"),"exact title")
assert learned(cache,"Sample Artist")=="Sample/Artist"
assert plan(cache,"Sample Artist","Other Song",{},0)
assert classify("Sample Artist","Alpha Omega",[track("Alpha & Omega")],[],False)=="identity_candidate_needs_guard_review"
assert classify("Sample Artist","Alpha Omega",[dict(track("Alpha & Omega"),is_playable=False)],[],False)=="observed_exact_candidates_market_blocked"
assert classify("Sample Artist","Alpha Omega",[],[],False)=="no_search_results"
case=track("Alpha & Omega")
cache={"__v269_replay":{"case":{"artist":"Sample Artist","title":"Alpha Omega","items":[case],"attempt":1}}}
result=run(cache)
assert result[0]["outcome"]=="candidate_for_review",result
case=track("Other Song")
cache={"__v273_positive_replay":{"case":{"artist":"Sample Artist","title":"Other Song","items":[case],"attempt":0,"expected_uri":case["uri"]}}}
assert run(cache)[0]["outcome"]=="candidate_for_review"
print("V273 evidence learning and end-to-end combined metadata regression tests passed")
