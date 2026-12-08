"""Offline JAM source route, metadata boundaries, freshness and no false music."""
from datetime import datetime
from unittest.mock import patch
import requests
import vuurland_sync as s
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
from v291_rtbf_jam import parse_history, fetch_tracks
html="""<h2>Titres récemment diffusés</h2>
<div><h3>How Does It Feel ?</h3><a>Selah Sue &amp; The Gallands</a><span>Maintenant</span></div>
<div><h3>Paradise</h3><a>Jordan Rakei</a><span>16:46</span></div>
<div><h3>Silent Beep 1500ms</h3><a>JAM</a><span>16:45</span></div>
<div><h3>JAM HOT - Les Coups De Coeur 01</h3><a>JAM</a><span>16:40</span></div>
<h2>Titres les plus diffusés</h2><h3>Weekly chart</h3><a>Not a live play</a><span>16:30</span>"""
now=datetime(2026,12,8,17,5)
assert parse_history(html,now)==[("Selah Sue & The Gallands","How Does It Feel ?"),("Jordan Rakei","Paradise")]
assert parse_history(html,datetime(2026,12,8,20,0))==[]
assert parse_history("<h2>Other</h2><h3>Song</h3><span>17:00</span>",now)==[]
with patch("v291_rtbf_jam.requests.get",side_effect=requests.Timeout):
    assert fetch_tracks()==[]
assert "rtbf_jam" in s.RADIO_SOURCE_ORDER
assert ACTIVE_SOURCES["rtbf_jam"]==BRONNEN["rtbf_jam"]=="RTBF JAM"
with patch("v291_rtbf_jam.fetch_tracks",return_value=[("Jordan Rakei","Paradise")]):
    assert s.get_rtbf_jam_tracks()==[("Jordan Rakei","Paradise")]
print("RTBF JAM: live section, jingle rejection, stale feed guard and routing OK")
