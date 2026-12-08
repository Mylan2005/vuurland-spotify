"""Offline source registration and read-only metadata test."""
from unittest.mock import patch
import vuurland_sync as s
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
import v290_caprice_indie_folk as folk
import v282_caprice_post_metal as cap
import requests
expected={"soma_folkfwd":"SomaFM Folk Forward","caprice_indie_folk":"Radio Caprice - Indie Folk","soma_n5md":"SomaFM n5MD"}
assert tuple(x for x in s.RADIO_SOURCE_ORDER if x in expected) == tuple(expected)
for key,name in expected.items():
    assert ACTIVE_SOURCES[key] == BRONNEN[key] == name
with patch.object(s,"get_somafm_tracks",return_value=[("Test","Song")]) as getter:
    assert s.get_soma_folkfwd_tracks()==[("Test","Song")]
    getter.assert_called_once_with("folkfwd","SomaFM Folk Forward")
    getter.reset_mock()
    assert s.get_soma_n5md_tracks()==[("Test","Song")]
    getter.assert_called_once_with("n5md","SomaFM n5MD")

import json
import tempfile
from pathlib import Path
assert folk.valid("Bon Iver","Blood Bank")
assert not folk.valid("Radio Caprice - Indie Folk","Jingle")
with patch.object(cap,"stream_urls",return_value=["http://example.test/"]) as getter:
    assert folk.stream_urls()==["http://example.test/"]
    getter.assert_called_once_with((folk.NAME,"RadCap - Indie Folk","Radio Caprice Indie Folk"),folk.LEGACY)
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/"folk.jsonl"
    path.write_text(json.dumps([10,"Bon Iver","Blood Bank"])+"\n"+json.dumps([20,"Fink","Looking Too Closely"])+"\n",encoding="utf-8")
    with patch.dict("os.environ",{folk.SPOOL_ENV:str(path)}):
        tracks=folk.fetch_tracks()
        assert tracks==[("Fink","Looking Too Closely"),("Bon Iver","Blood Bank")]
        current=[(a+"|||"+t,a,t) for a,t in tracks]
        state={cap.STATE:1000}
        assert folk.new_arrivals(tracks,current,state)==current
        assert state[folk.STATE]==20 and state[cap.STATE]==1000
        assert folk.new_arrivals(tracks,current,state)==[]
        assert folk.new_arrivals(cap.Plays(),[],state)==[]
with patch.dict("os.environ",{folk.SPOOL_ENV:""}),patch.object(folk,"stream_urls",return_value=["http://example.test/"]),patch.object(cap,"icy_tracks",side_effect=requests.Timeout):
    assert folk.fetch_tracks()==[]
with patch.object(cap,"monitor") as monitor:
    folk.monitor("folk.jsonl")
    monitor.assert_called_once_with("folk.jsonl",urls=folk.stream_urls,accept=folk.valid)
src=Path("vuurland_sync.py").read_text(encoding="utf-8")
assert 'arrivals = folk_arrivals(source["tracks"], current, cache)' in src
wf=Path(".github/workflows/vuurland.yml").read_text(encoding="utf-8")
assert "VUURLAND_CAPRICE_FOLK_SPOOL" in wf and "CAPRICE_FOLK_PID=$!" in wf
print("SomaFM routing and Caprice independent ICY recorder, separate FIFO cursor and failure guards passed.")
