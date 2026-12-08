"""Offline source registration and read-only metadata test."""
from unittest.mock import patch
import vuurland_sync as s
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
from v290_caprice_indie_folk import parse_history, fetch_tracks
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
html="""<h2>Recently played on Radio Caprice - Indie Folk</h2><table>
<tr><th>Time</th><th>Artist</th><th>Song</th></tr>
<tr><td>8:20 PM</td><td>Bon Iver</td><td>Blood Bank</td></tr>
<tr><td>8:15 PM</td><td>Radio Caprice</td><td>Jingle</td></tr>
<tr><td>8:10 PM</td><td>Fink</td><td>Looking Too Closely</td></tr>
<tr><td>8:05 PM</td><td>Bon Iver</td><td>Blood Bank</td></tr>
</table>"""
assert parse_history(html)==[("Bon Iver","Blood Bank"),("Fink","Looking Too Closely")]
assert parse_history("<p>Stream unavailable right now</p>"+html)==[]
assert parse_history("<table><tr><td>8:00 PM</td><td>Wrong</td><td>Song</td></tr></table>")==[]
with patch("v290_caprice_indie_folk.requests.get",side_effect=requests.Timeout):
    assert fetch_tracks()==[]
print("Three new sources: routing, SomaFM channel IDs, Caprice metadata and fail-closed checks passed.")
