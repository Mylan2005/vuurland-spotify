"""Offline: Radio Robotic direction, empty album, punk exclusions and routing."""
import vuurland_sync as s
import v299_radio_robotic as r
from vuurland_music_policy import global_music_reject_reason
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
from unittest.mock import patch, Mock

html="""<table>
<tr><td>12:01</td><td>Fireflies - Still Corners - Fireflies 7-inch</td></tr>
<tr><td>12:00</td><td>The Wheel - PJ Harvey -</td></tr>
<tr><td>11:57</td><td>Rockaway Beach - Ramones -</td></tr>
<tr><td>11:54</td><td>Shadowplay - Joy Division - Unknown Pleasures</td></tr>
<tr><td>11:51</td><td>Fireflies - Still Corners - Fireflies 7-inch</td></tr>
<tr><td>11:50</td><td>Unknown - Ambiguous</td></tr>
<tr><td>11:49</td><td>Jingle - Radio Robotic -</td></tr>
<tr><td>Live</td><td>Unknown - Ambiguous</td></tr>
</table>"""
assert r.parse_history(html)==[("Still Corners","Fireflies"),("PJ Harvey","The Wheel"),("Joy Division","Shadowplay")]
for a in ("Ramones","The Ramones","Dead Boys","The Damned","Buzzcocks","Sex Pistols","The Clash"):
    assert global_music_reject_reason(a,"Song")
for a in ("Led Zeppelin","The Cure","Interpol","Fontaines D.C.","Joy Division","Editors","Amenra"):
    assert not global_music_reject_reason(a,"Song")
assert "radio_robotic" in s.RADIO_SOURCE_ORDER
assert ACTIVE_SOURCES["radio_robotic"]==BRONNEN["radio_robotic"]=="Radio Robotic"
with patch.object(s,"v145_fetch_radiobox_response",return_value=Mock(text=html)):
    assert s.get_radio_robotic_tracks()==r.parse_history(html)
with patch.object(s,"v145_fetch_radiobox_response",return_value=None):
    assert s.get_radio_robotic_tracks()==[]
print("Radio Robotic metadata orientation, punk policy and routing OK")
