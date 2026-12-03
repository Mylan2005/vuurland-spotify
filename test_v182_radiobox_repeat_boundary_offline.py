"""Regression: a repeated radio play must not hide fresher arrivals."""
import ast
import re
import v263_matcher_core as v263
import v271_general_metadata as v271
import v272_general_recovery as v272
from v256_station_hygiene import non_music_fragment as v256_non_music_fragment
from pathlib import Path
from vuurland_music_policy import global_music_reject_reason
from v252_unavailable_radio_x import skip_unavailable_radio_x_recording
from v253_unavailable_dkfm_edge import skip_unavailable_dkfm_edge_recording

source = Path("vuurland_sync.py").read_text(encoding="utf-8")
tree = ast.parse(source)
node = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
            and n.name == "v96_collect_live_plays")
ns = {
    "re": re, "v263": v263, "v271": v271, "v272": v272,
    "v256_non_music_fragment": v256_non_music_fragment,
    "RADIO_SOURCE_ORDER": ("vuurland", "mellow_mix", "radio_britannia", "big_sonic_heaven"),
    "_v47_key": lambda a, t: a.lower() + "|||" + t.lower(),
    "normalize_match": str.lower,
    "v101_radio_key": lambda a, t: (a.casefold(), t.casefold()),
    "V101_EXCLUDED_RADIO_TRACKS": set(),
    "global_music_reject_reason": global_music_reject_reason,
    "skip_unavailable_radio_x_recording": skip_unavailable_radio_x_recording,
    "skip_unavailable_dkfm_edge_recording": skip_unavailable_dkfm_edge_recording,
    "v110_correct_radio_artist": lambda a, sid: a,
    "is_confirmed_german_vocal": lambda a, t: False,
    "is_interview_fragment": lambda t: False,
    "radio_matches_playlist": lambda a, t, keys: (a.lower() + "|||" + t.lower()) in keys,
    "time": __import__("time"),
}
helpers = [n for n in tree.body if isinstance(n, ast.FunctionDef)
           and n.name in {"v261_station_jingle", "v276_non_music"}]
assert len(helpers) == 2
exec(compile(ast.Module(body=helpers + [node], type_ignores=[]), "<v96>", "exec"), ns)
collect = ns["v96_collect_live_plays"]
for sid in ns["RADIO_SOURCE_ORDER"]:
    cache = {"__playlist_keys": []}
    queue = []
    src = [{"id": sid, "name": sid, "tracks": [
        ("Artist", "A"), ("Artist", "B"), ("Artist", "C"), ("Artist", "D")]}]
    assert collect(src, cache, set(), queue) == 0
    # A repeats: the old first-match algorithm incorrectly stopped at index 0.
    src[0]["tracks"] = [
        ("Artist", "A"), ("Artist", "Fresh 2"), ("Artist", "Fresh 1"),
        ("Artist", "B"), ("Artist", "C"), ("Artist", "D")]
    assert collect(src, cache, set(), queue) == 2
    assert [x["title"] for x in queue] == ["Fresh 1", "Fresh 2"]
    assert collect(src, cache, set(), queue) == 0
print("✅ v182: radioherhalingen maskeren geen verse uitzendingen")
