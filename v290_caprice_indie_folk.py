"""Radio Caprice Indie Folk, independent ICY monitor and FIFO cursor.

No dependency on third-party web history. Shares the Post Metal recorder.
Never writes audio or calls Spotify. First observation is a live snapshot.
"""
import os
import re
import time
import requests
from urllib3.exceptions import HTTPError
import v282_caprice_post_metal as cap

NAME = "Radio Caprice - Indie Folk"
STATE = "__v292_caprice_indie_folk_cursor_ns"
SPOOL_ENV = "VUURLAND_CAPRICE_FOLK_SPOOL"
# Historical exact station stream from the broadcaster playlist directory;
# prefer fresh exact-name Radio Browser results before this fallback.
LEGACY = "http://79.111.14.76:9117/"

def stream_urls():
    return cap.stream_urls((NAME, "RadCap - Indie Folk", "Radio Caprice Indie Folk"), LEGACY)

def valid(artist, title):
    a,t = artist.strip().casefold(),title.strip().casefold()
    return bool(a and t and not re.match(r"^(?:radio\s*caprice|radcap|station\s*id|jingle|advertisement)\b", a)
                and t not in {"jingle","station id","advertisement"})

def fetch_tracks():
    path = os.environ.get(SPOOL_ENV)
    if path:
        return cap.load_spool(path)
    # Safe compatibility with the current runner until it is restarted.
    for url in stream_urls()[:2]:
        try:
            tracks = cap.icy_tracks(url, deadline=time.monotonic()+15)
            try:
                pair = next(tracks, None)
                if pair and valid(*pair):
                    return cap.Plays([(time.time_ns(), *pair)])
            finally:
                tracks.close()
        except (requests.RequestException, HTTPError, OSError, ValueError):
            continue
    return cap.Plays()

def new_arrivals(tracks, current, cache):
    return cap.new_arrivals(tracks, current, cache, state=STATE)

def monitor(path):
    cap.monitor(path, urls=stream_urls, accept=valid)

if __name__ == "__main__":
    import sys
    monitor(sys.argv[1])
