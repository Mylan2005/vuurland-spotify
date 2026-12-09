from unittest.mock import patch
import vuurland_sync as s
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
assert "eight_radio" in s.RADIO_SOURCE_ORDER
assert ACTIVE_SOURCES["eight_radio"] == BRONNEN["eight_radio"] == "8Radio"
with patch.object(s,"get_radiobox_tracks",return_value=[("Radiohead","Reckoner"),("8Radio.com","Sounds from a Green World"),("Led Zeppelin","Ramble On")]) as getter:
    assert s.get_eight_radio_tracks()==[("Radiohead","Reckoner"),("Led Zeppelin","Ramble On")]
    getter.assert_called_once_with("https://onlineradiobox.com/ie/8radio/playlist/?lang=en","8Radio")
with patch.object(s,"get_radiobox_tracks",return_value=[]):
    assert s.get_eight_radio_tracks()==[]
print("8Radio registration, programme metadata hygiene and routing OK")
