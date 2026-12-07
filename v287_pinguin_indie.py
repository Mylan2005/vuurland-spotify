"""Pinguin Indie only; live ICY metadata, no audio storage and no historical import."""
from datetime import datetime
from zoneinfo import ZoneInfo
import re
import requests

NAME = "Pinguin Indie"
URL = "https://streams.pinguinradio.com/PinguinRadio192.mp3"
TZ = ZoneInfo("Europe/Brussels")

def blocked_slot(now=None):
    local = (now or datetime.now(TZ)).astimezone(TZ)
    minute = local.hour * 60 + local.minute
    # Official programme Friday 22-24; extra guard against schedule/stream delay,
    # including the Saturday 00-02 repeat on the separate metal station.
    return (local.weekday() == 4 and minute >= 21*60+55) or (local.weekday() == 5 and minute < 2*60+15)

def parse_metadata(data):
    if not isinstance(data, bytes):
        return []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    match = re.search(r"StreamTitle='(.*?)';", text, re.S)
    if not match or " - " not in match.group(1):
        return []
    artist, title = (s.strip() for s in match.group(1).split(" - ", 1))
    if not artist or not title or len(artist)>150 or len(title)>300:
        return []
    if re.match(r"^(?:pinguin|aardschok|pr graadmeter|musisum spotlight|\(c\))", artist, re.I):
        return []
    if re.search(r"\b(?:aardschok|pinguinsweep|pinguinpromo)\b", title, re.I):
        return []
    if artist.casefold() in {"hatebreed","insomnium","forbidden","hatesphere","darkest hour","tony iommi","prong","xentrix","cirith ungol","iron savior","yngwie malmsteen","beast in black","seventh wonder","mason hill","broken by the scream","bombus","disfear","wolf","rattlesnakes"}:
        return []
    return [(artist,title)]

def fetch_tracks():
    print(f"📻 {NAME} wordt gecontroleerd...")
    if blocked_slot():
        print(f"⏸️ {NAME}: Aardschok-tijdslot geblokkeerd; geen opname.")
        return []
    try:
        with requests.get(URL, headers={"Icy-MetaData":"1","User-Agent":"Vuurland radio metadata"}, stream=True, timeout=(4,8), allow_redirects=False) as response:
            response.raise_for_status()
            if response.status_code != 200:
                return []
            interval = int(response.headers.get("icy-metaint", "0"))
            if not 0 < interval <= 65536:
                return []
            # Read exactly one bounded metadata block and close immediately.
            if len(response.raw.read(interval)) != interval:
                return []
            length = response.raw.read(1)
            if len(length) != 1 or length[0] == 0:
                return []
            metadata = response.raw.read(length[0]*16)
            if len(metadata) != length[0]*16 or blocked_slot():
                return []
            tracks = parse_metadata(metadata)
            if tracks:
                print(f"📻 {NAME}: actuele Indie-stream metadata: {tracks[0][0]} — {tracks[0][1]}")
            return tracks
    except (requests.RequestException, OSError, ValueError) as error:
        print(f"⚠️ {NAME}: streammetadata niet beschikbaar ({type(error).__name__}); vorige stand behouden.")
        return []
    except Exception as error:
        # urllib3 raw read errors are not always wrapped by requests.
        print(f"⚠️ {NAME}: ongeldige streammetadata ({type(error).__name__}); vorige stand behouden.")
        return []

def new_arrivals(current, old, previous_at, polled_at):
    # First observation, long gap, and first observation after blocked slot:
    # establish baseline, never import an uncertain or historical song.
    if blocked_slot(datetime.fromtimestamp(polled_at, TZ)):
        return []
    if not isinstance(old, list) or not old or not previous_at or not 0 <= polled_at-float(previous_at) <= 240:
        return []
    return current[:1] if current and current[0][0] != old[0] else []

if __name__ == "__main__":
    tracks = fetch_tracks()
    if not tracks:
        raise SystemExit("No confirmed current Indie metadata")
    print(tracks)
