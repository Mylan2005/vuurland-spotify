"""v303: new source registration and station-only hygiene."""
import os
from unittest.mock import patch
os.environ.setdefault('SPOTIFY_CLIENT_ID', 'offline-test-not-a-real-client')
import vuurland_sync as s
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
from v256_station_hygiene import non_music_fragment

for sid, name in (("morow_fm", "Morow FM"), ("laut_fm_prog_fm", "laut.fm Prog FM")):
    assert sid in s.RADIO_SOURCE_ORDER
    assert ACTIVE_SOURCES[sid] == BRONNEN[sid] == name

jingles = [("Spockjingle", "Full Band"), ("Liner J", "Vera"), ("POS", "POS"),
           ("Morow Anthem", "Morow Anthem"), ("Pete Trewavas", "Pete Trewavas"),
           ("W MOROW This Morow F Edit", "W MOROW This Morow F Edit"),
           ("Steve Walsh", "Jingle Morow"), ("Listen to", "Morow")]
music = [("Pink Floyd", "Echoes"), ("Symphony X", "Paradise Lost"),
         ("Dream Theater", "Surrender To Reason"), ("Porcupine Tree", "Radioactive Toy"),
         ("Peter Gabriel", "Red Rain"), ("Camel", "Ice")]
for a,t in jingles:
    assert non_music_fragment("morow_fm",a,t), (a,t)
for a,t in music:
    assert not non_music_fragment("morow_fm",a,t), (a,t)
    assert not s.global_music_reject_reason(a,t), (a,t)
with patch.object(s,"get_radiobox_tracks",return_value=music+jingles) as get:
    assert s.get_morow_fm_tracks() == music
    get.assert_called_once_with("https://onlineradiobox.com/fr/morow/playlist/?lang=en", "Morow FM")
with patch.object(s,"get_laut_fm_station_tracks",return_value=music) as get:
    assert s.get_laut_fm_prog_fm_tracks() == music
    get.assert_called_once_with("prog_fm","laut.fm Prog FM")
print("v303: Morow FM and Prog FM routing, real music and station-only filter OK")

assert "soma_fluid" in s.RADIO_SOURCE_ORDER
assert ACTIVE_SOURCES["soma_fluid"] == BRONNEN["soma_fluid"] == "SomaFM Fluid"
from maak_muziekoverzicht import SOURCE_NAMES
assert SOURCE_NAMES["soma_fluid"] == "SomaFM Fluid"
assert "kexp_street_sounds" not in s.RADIO_SOURCE_ORDER
with patch.object(s,"get_somafm_tracks",return_value=[("Example","Track")]) as get:
    assert s.get_soma_fluid_tracks()==[("Example","Track")]
    get.assert_called_once_with("fluid","SomaFM Fluid")
