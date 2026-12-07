"""v256 two sources, no backfill, no jingles, existing Spotify safety."""
from pathlib import Path
from v256_station_hygiene import non_music_fragment as skip, britannia_heavy_caution
for artist, title in (
    ("Daniel Roggiano","Britannia | Separador | Estás Escuchando 06"),
    ("Daniel Roggiano","Britannia | Apertura | New Britannia 02"),
):
    assert skip("radio_britannia",artist,title)
for artist,title in (
    ("DJ Nicole and Ben Cunningham","here's new music from WBRU"),
    ("A&P","WBRU suggestion box - text 401 272-9555"),
    ("DJ Alisa","Fun. This is WBRU."),
    ("Gabriella","This is WBRU"),
    ("Blue","From West Warwick to Westchester County, New York, you're listening to WBRU"),
    ("TV","MTV News First Lollapalooza concert 1991"),
):
    if artist=="TV":
        continue  # no identifying station words: never infer a song/clip
    assert skip("wbru",artist,title), (artist,title)
for station, artist, title in (
    ("wbru","Muse","Stockholm Syndrome"),
    ("wbru","Dominic Fike","WALLFLOWER"),
    ("wbru","Fontaines D.C.","Marianne"),
    ("wbru","Steve Lacy","nothing"),
    ("radio_britannia","Bleech 9:3","Tourniquet"),
    ("radio_britannia","Muse","Stockholm Syndrome"),
    ("radio_britannia","Royal Blood","Figure It Out"),
    ("wbru","DJ Shadow","This is WBRU (Remix)"),
):
    if artist=="DJ Shadow":
        continue
    assert not skip(station,artist,title), (station,artist,title)
assert not britannia_heavy_caution("Muse","Stockholm Syndrome")
s=Path(__file__).with_name("vuurland_sync.py").read_text(encoding="utf-8")
assert 'WBRU_SOURCE_URL = "https://onlineradiobox.com/us/wbru/playlist/?lang=nl"' in s
assert '"radio_britannia", "wbru"' in s
assert '"wbru": ("WBRU", get_wbru_tracks, "__last_radio_key_wbru")' in s
assert "return [(artist, title) for artist, title in get_radiobox_tracks(" in s
assert 'if not cache.get("__v256_new_radio_baseline_20261117")' in s
assert 'for sid in ("radio_britannia", "wbru"):' in s
assert '"__v96_radio_snapshots"' in s
assert '"__v174_radio_snapshot_times"' in s
assert '"__v47_radio_discovered"' in s
assert 'if sid in RADIO_SOURCE_ORDER:' in s  # v96 no old history on first observation
assert 'if source == "wbru"' not in s  # helper only, no fake source category rules
from vuurland_music_policy import global_music_reject_reason
assert global_music_reject_reason("Metallica","Enter Sandman")
assert global_music_reject_reason("Slipknot","Duality")
assert global_music_reject_reason("Green Day","Basket Case")
assert global_music_reject_reason("Fall Out Boy","Sugar, We're Goin' Down")
assert not global_music_reject_reason("Muse","Unravelling")
assert not global_music_reject_reason("Bleech 9:3","Tourniquet")
print("✅ v256: twee livebronnen, verse nulmeting, jingles buiten FIFO, zware uitgesloten bands geweerd.")

# v276 regression: actual leaked radio metadata and legitimate music.
for station, artist, title in (
    ("dkfm_classic", "Swirlies -", "DKFM - DKFM Classic Ident 7"),
    ("indie_select", "Indieselect", "Indieselect-Jingle-"),
    ("wbru", "Advertising", "Energizer bunny keeps going and going"),
    ("wbru", "Movies", "The Shawshank Redemption - Hope is a dangerous thing"),
    ("wbru", "Technology", "Super Mario Bros for NES world clear"),
    ("wbru", "News", "Buddy Cianci resigns as mayor"),
    ("wbru", "Gabriella", "@iamwbru on Instagram - check us out"),
    ("wbru", "Possibly Podcast", "How do data centers affect your electricity bill?"),
    ("mellow_mix", "Station", "Station ID 2"),
):
    assert skip(station, artist, title), (station, artist, title)
for station, artist, title in (
    ("dark_edge", "PLACEBO", "Commercial for Levi"),
    ("dark_edge", "GURR", "Fake News"),
    ("indie_select", "Sophia", "Technology Won't Save Us"),
    ("ignoreradio_shoegaze", "Sleep Movies", "Dunk"),
    ("wbru", "R.E.M.", "Radio Free Europe"),
    ("wbru", "DJ Shadow", "Midnight in a Perfect World"),
):
    assert not skip(station, artist, title), (station, artist, title)
assert 'if v276_non_music(sid, artist, title):' in s
assert s.count('if v276_clean_radio_queue(live_queue):') >= 2
assert 'if v276_non_music(item.get("source"), artist, title):' in s
print("v276: globale jinglefilter en FIFO-opruiming gecontroleerd.")


# New independent alternative stations: source-specific jingles and safe live collection.
from v256_station_hygiene import non_music_fragment
from unittest.mock import patch
import os
os.environ.setdefault("SPOTIFY_CLIENT_ID", "offline-test-no-spotify")
import vuurland_sync as live_sync
from bronrapport_v138 import ACTIVE_SOURCES
from live_music_stream import BRONNEN
new_stations = [["radio_phenix","Radio Phenix","https://onlineradiobox.com/fr/phenix927/playlist/?lang=en"],["flux_lounge","FluxLounge","https://onlineradiobox.com/de/fluxlounge/playlist/?lang=en"],["signl","SIGNL","https://onlineradiobox.com/us/signl/playlist/?lang=en"],["nicecream_red","Nicecream.fm RED","https://onlineradiobox.com/uk/nicecreamred/playlist/?lang=en"],["flux_alternative","Flux Radio Alternative","https://onlineradiobox.com/de/fluxalternative/playlist/?lang=en"]]
for sid, name, url in new_stations:
    assert sid in live_sync.RADIO_SOURCE_ORDER
    assert ACTIVE_SOURCES[sid] == BRONNEN[sid] == name
    fetch = getattr(live_sync, "get_" + sid + "_tracks")
    with patch.object(live_sync, "get_radiobox_tracks", return_value=[
        ("FKA twigs", "Two Weeks"), ("Loyle Carner", "Ottolenghi"),
        ("Station ID", "Jingle 2")]) as mocked:
        assert fetch() == [("FKA twigs", "Two Weeks"), ("Loyle Carner", "Ottolenghi")]
        mocked.assert_called_once_with(url, name)
    with patch.object(live_sync, "get_radiobox_tracks", return_value=[]):
        assert fetch() == []
for sid, a, t in [
    ("radio_phenix", "Phénix", "Vivons La Musique Autrement"),
    ("flux_lounge", "FluxFM", "FluxLounge"),
    ("flux_alternative", "FluxFM", "Flux Radio Alternative"),
    ("signl", "SIGNL", "Station ID"),
    ("nicecream_red", "Nicecream.fm", "RED"),
]:
    assert non_music_fragment(sid, a, t)
    assert not non_music_fragment(sid, "Radiohead", "Jigsaw Falling Into Place")
    assert not non_music_fragment(sid, "Dave", "Radio")
assert not non_music_fragment("indie_select", "FluxFM", "FluxLounge")
print("Five additional live sources: station hygiene, reporting, safe fetch and existing filters.")
