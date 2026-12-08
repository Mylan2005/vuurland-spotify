"""Radio Caprice Post Metal: collect ICY track changes independently of Spotify."""
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse
import requests
from urllib3.exceptions import HTTPError

NAME = "Radio Caprice - Post Metal"
STATE = "__v282_caprice_cursor_ns"
DIRECTORY = "https://de1.api.radio-browser.info/json/stations/bynameexact/"
LEGACY = "http://79.120.39.202:9119/"
SPOOL_ENV = "VUURLAND_CAPRICE_SPOOL"
HEADERS = {"Icy-MetaData": "1", "User-Agent": "VuurlandRadioMetadata/1.0"}

class Plays(list):
    def __init__(self, rows=()):
        self.rows = sorted(rows, reverse=True)
        super().__init__((a, t) for _, a, t in self.rows)

def stream_urls(names=("Radio Caprice - Post Metal", "RadCap - Post Metal"), legacy=LEGACY):
    """Prefer a low-bandwidth exact-name public directory listing."""
    found = []
    for name in names:
        try:
            r = requests.get(DIRECTORY + requests.utils.quote(name), timeout=(4, 6),
                             headers={"User-Agent": HEADERS["User-Agent"]})
            r.raise_for_status()
            for item in r.json():
                if item.get("name", "").strip().casefold() != name.casefold():
                    continue
                u = item.get("url_resolved") or item.get("url") or ""
                parsed = urlparse(u)
                if parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username:
                    found.append((not bool(item.get("lastcheckok")), int(item.get("bitrate") or 999), u))
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            continue
    return list(dict.fromkeys([x[2] for x in sorted(found)] + ([legacy] if legacy else [])))

def parse_metadata(block):
    if not block:
        return None
    try:
        text = block.rstrip(b"\0").decode("utf-8")
    except UnicodeDecodeError:
        text = block.rstrip(b"\0").decode("cp1251", errors="replace")
    m = re.search(r"StreamTitle='(.*?)';", text, re.S)
    if not m:
        return None
    parts = re.split(r"\s+[-–—]\s+", m[1].strip(), maxsplit=1)
    if len(parts) != 2:
        return None
    a, t = (x.strip() for x in parts)
    if not a or not t or len(a) > 150 or len(t) > 300 or "\ufffd" in a+t:
        return None
    return a, t

def read_exact(raw, n):
    chunks = bytearray()
    while len(chunks) < n:
        part = raw.read(n-len(chunks))
        if not part:
            raise OSError("ICY stream ended")
        chunks.extend(part)
    return bytes(chunks)

def icy_tracks(url, *, deadline=None):
    """Read only one bounded ICY metadata block at a time; no audio saved."""
    with requests.get(url, headers=HEADERS, stream=True, timeout=(5, 12)) as r:
        r.raise_for_status()
        n = int(r.headers.get("icy-metaint", 0))
        if not 0 < n <= 1048576:
            raise ValueError("No ICY metadata interval")
        while deadline is None or time.monotonic() < deadline:
            read_exact(r.raw, n)
            size = read_exact(r.raw, 1)[0] * 16
            pair = parse_metadata(read_exact(r.raw, size))
            if pair:
                yield pair

def load_spool(path):
    rows = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    ts, a, t = json.loads(line)
                    if isinstance(ts, int) and ts > 0 and isinstance(a, str) and isinstance(t, str) and a and t:
                        rows.append((ts, a, t))
                except (ValueError, TypeError):
                    continue
    except FileNotFoundError:
        pass
    return Plays(rows)

def fetch_tracks():
    path = os.environ.get(SPOOL_ENV)
    if path:
        return load_spool(path)
    # A runner using the previous workflow still has a direct snapshot.
    for url in stream_urls()[:2]:
        try:
            tracks = icy_tracks(url, deadline=time.monotonic()+15)
            try:
                pair = next(tracks, None)
                if pair:
                    return Plays([(time.time_ns(), *pair)])
            finally:
                tracks.close()
        except (requests.RequestException, HTTPError, OSError, ValueError):
            continue
    return Plays()

def new_arrivals(tracks, current, cache, *, state=STATE):
    rows = getattr(tracks, "rows", [])
    if not rows or len(rows) != len(current):
        return []
    cursor = cache.get(state, 0)
    if not isinstance(cursor, int):
        cursor = 0
    pairs = [item for row, item in zip(rows, current) if row[0] > cursor]
    cache[state] = max(cursor, rows[0][0])
    # Existing collector reverses newest-first into chronological FIFO.
    return pairs

def monitor(path, *, urls=None, accept=None):
    """Run independently of slow Spotify calls, reconnect and journal transitions."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    last = None
    previous = load_spool(path)
    if previous.rows:
        last = previous.rows[0][1:]
    while True:
        for url in (urls or stream_urls)():
            try:
                for pair in icy_tracks(url, deadline=time.monotonic()+1800):
                    if pair == last or (accept is not None and not accept(*pair)):
                        continue
                    with path.open("a", encoding="utf-8") as f:
                        f.write(json.dumps([time.time_ns(), *pair], ensure_ascii=False)+"\n")
                        f.flush()
                        os.fsync(f.fileno())
                    last = pair
                    print(f"Caprice capture: {pair[0]} — {pair[1]}", flush=True)
            except (requests.RequestException, HTTPError, OSError, ValueError) as error:
                print(f"Caprice capture interrupted: {type(error).__name__}", flush=True)
            time.sleep(3)
        time.sleep(5)

if __name__ == "__main__":
    import sys
    monitor(sys.argv[1])
