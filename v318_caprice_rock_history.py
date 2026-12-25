"""Radio Caprice's own public HTML playback history; no stream or Spotify access."""
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from html.parser import HTMLParser
from urllib.error import URLError, HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

BASE = "https://radcap.ru/playback-history/"
STATIONS = {
    "caprice_dream_pop": ("Radio Caprice - Dream Pop", "3/dreampop-ph.php", "DREAM POP"),
    "caprice_shoegaze": ("Radio Caprice - Shoegazing", "4/shoegaze-ph.php", "SHOEGAZING"),
    "caprice_post_rock": ("Radio Caprice - Post Rock", "3/postrock-ph.php", "POST ROCK"),
    "caprice_post_punk": ("Radio Caprice - Post Punk", "2/postpunk-ph.php", "POST-PUNK / NO WAVE"),
    "caprice_trip_hop": ("Radio Caprice - Trip-Hop", "3/triphop-ph.php", "TRIP-HOP"),
    "caprice_chillwave": ("Radio Caprice - Chillwave / Vaporwave", "4/chillwave-ph.php", "CHILLWAVE / HYPNAGOGIC POP / GLO-FI / DREAM BEAT / VAPORWAVE"),
    "caprice_indie_rock": ("Radio Caprice - Indie Rock", "2/indierock-ph.php", "INDIE ROCK"),
    "caprice_indie_electronic": ("Radio Caprice - Indie Electronic", "4/indieelectronic-ph.php", "INDIE ELECTRONIC / NEW RAVE"),
    "caprice_darkwave": ("Radio Caprice - Dark Wave", "3/darkwave-ph.php", "DARK WAVE"),
    "caprice_math_rock": ("Radio Caprice - Math Rock", "2/mathrock-ph.php", "MATH ROCK"),
    "caprice_psychedelic_rock": ("Radio Caprice - Psychedelic Rock", "4/psychedelicrock-ph.php", "PSYCHEDELIC ROCK"),
    "caprice_space_rock": ("Radio Caprice - Space Rock", "4/spacerock-ph.php", "SPACE ROCK"),
    "caprice_britpop": ("Radio Caprice - Britpop", "2/britpop-ph.php", "BRITPOP"),
    "caprice_new_wave": ("Radio Caprice - New Wave / Cold Wave", "2/newwave-ph.php", "NEW WAVE / COLD WAVE"),
    "caprice_chamber_pop": ("Radio Caprice - Chamber Pop", "3/chamberpop-ph.php", "CHAMBER / BAROQUE / POP / ROCK"),
    "caprice_idm_ambient": ("Radio Caprice - IDM Ambient", "5/idmambient-ph.php", "IDM AMBIENT"),
    "caprice_downtempo": ("Radio Caprice - Downtempo", "1/downtempo-ph.php", "DOWNTEMPO / DOWNBEAT"),
    "caprice_art_rock": ("Radio Caprice - Art Rock", "2/artrock-ph.php", "ART ROCK"),
    "caprice_gothic_rock": ("Radio Caprice - Gothic Rock", "3/gothicrock-ph.php", "GOTHIC ROCK"),
    "caprice_synthpop": ("Radio Caprice - Synthpop", "1/synthpop-ph.php", "SYNTHPOP / ELECTROPOP / TECHNOPOP"),
    "caprice_slowcore": ("Radio Caprice - Slowcore / Sadcore", "5/slowcore-ph.php", "SLOWCORE / SADCORE"),
    "caprice_indie_twee": ("Radio Caprice - Indie / Twee Pop", "4/indietweepop-ph.php", "INDIE / TWEE POP"),
    "caprice_abstract_hiphop": ("Radio Caprice - Abstract Hip-Hop", "3/abstracthiphop-ph.php", "ABSTRACT HIP-HOP"),
}
MAX_BYTES = 128 * 1024
MAX_OVERLAP_AGE = 12 * 3600
SPOOL_ENV = "VUURLAND_CAPRICE_HISTORY_SPOOL_DIR"
POLL_SECONDS = 60


class Plays(list):
    """Newest first (station-local clock, artist, title)."""
    def __init__(self, rows=()):
        self.rows = list(rows)
        super().__init__((a, t) for _, a, t in self.rows)


class _HistoryParser(HTMLParser):
    """Handle the station's intentionally loose HTML (unclosed td tags)."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.row = None
        self.in_cell = False
        self.in_title = False
        self.title = ""
        self.rows = []

    def _end_row(self):
        if self.row and len(self.row) >= 2:
            stamp, song = (" ".join(cell.split()) for cell in self.row[:2])
            if re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d:[0-5]\d", stamp):
                pair = re.split(r"\s+[-–—]\s+", song, maxsplit=1)
                if len(pair) == 2:
                    a, t = (value.strip() for value in pair)
                    if a and t and len(a) <= 150 and len(t) <= 300 and "\ufffd" not in a+t:
                        self.rows.append((stamp.zfill(8), a, t))
        self.row = None
        self.in_cell = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "table":
            if self.depth:
                self.depth += 1
            elif dict(attrs).get("id") == "list-history":
                self.depth = 1
        if self.depth != 2:
            return
        if tag == "tr":
            self._end_row()
            self.row = []
        elif tag == "td" and self.row is not None:
            self.row.append("")
            self.in_cell = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if self.depth == 2:
            if tag == "tr" or tag == "table":
                self._end_row()
            elif tag == "td":
                self.in_cell = False
        if tag == "table" and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.depth == 2 and self.row and self.in_cell:
            self.row[-1] += data


def parse_html(html, sid):
    parser = _HistoryParser()
    parser.feed(html)
    parser.close()
    expected = "Channel: RADCAP - " + STATIONS[sid][2] + " - Playback History"
    if " ".join(parser.title.split()).casefold() != expected.casefold():
        return Plays()
    # Do not sort clock-only values: the broadcaster supplies newest first,
    # including across midnight. A repeated song at a different time is a new play.
    return Plays(list(dict.fromkeys(parser.rows))[:20])


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _read_history_body(path):
    # The official site currently redirects its HTTPS history pages to the
    # identical HTTP URL. Only allow that exact public metadata endpoint.
    # No authentication, cookies, stream URLs, or arbitrary redirects.
    https_url = BASE + path
    http_url = "http://radcap.ru/playback-history/" + path
    opener = build_opener(_NoRedirect())
    headers = {"Accept": "text/html", "User-Agent": "VuurlandRadioMetadata/1.0"}
    try:
        response = opener.open(Request(https_url, headers=headers), timeout=8)
    except HTTPError as error:
        allowed = error.code in (301, 302, 307, 308) and error.headers.get("Location") == http_url
        error.close()
        if not allowed:
            raise
        response = opener.open(Request(http_url, headers=headers), timeout=8)
    with response:
        if response.headers.get_content_type() != "text/html":
            return None
        return response.read(MAX_BYTES + 1)


def fetch_history(sid):
    name, path, _ = STATIONS[sid]
    print(f"📻 {name} wordt gecontroleerd...")
    try:
        body = _read_history_body(path)
        if body is None:
            return Plays()
        if len(body) > MAX_BYTES:
            return Plays()
        tracks = parse_html(body.decode("utf-8-sig", errors="replace"), sid)
        print(f"📻 {name}: {len(tracks)} geldige metadata-plays.")
        return tracks
    except (URLError, OSError, UnicodeError, ValueError) as error:
        print(f"⚠️ {name}: historie niet beschikbaar ({type(error).__name__}); cursor behouden.")
        return Plays()



class JournalPlays(Plays):
    """Newest-first recorded plays with a monotonically increasing capture ID."""
    def __init__(self, records=()):
        records = sorted(records, key=lambda row: row[0], reverse=True)
        self.records = records
        self.event_ids = [record[0] for record in records]
        self.initial = [record[4] for record in records]
        super().__init__((clock, a, t) for _, clock, a, t, _ in records)


def journal_path(root, sid):
    if sid not in STATIONS:
        raise ValueError("Unknown station")
    return Path(root) / (sid + ".jsonl")


def load_journal(path):
    records = {}
    try:
        with Path(path).open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                    ident, clock, artist, title, initial = record
                    if (type(ident) is int and ident > 0
                            and isinstance(clock, str)
                            and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d", clock)
                            and isinstance(artist, str) and 0 < len(artist) <= 150
                            and isinstance(title, str) and 0 < len(title) <= 300
                            and type(initial) is bool):
                        records[ident] = tuple(record)
                except (ValueError, TypeError):
                    continue
    except OSError:
        pass
    return JournalPlays(records.values())


def record_observation(sid, path, tracks, *, now_ns=None):
    """Record all newly observed plays, even while the Spotify round is busy.

    On startup retain one labelled history snapshot, not an unconditional
    backfill: ingestion uses a previous exact-play anchor if available.
    Thereafter append only newer plays, in chronological order.
    """
    rows = getattr(tracks, "rows", [])
    if not rows:
        return 0
    now_ns = time.time_ns() if now_ns is None else now_ns
    old = load_journal(path)
    initial = not old.records
    if initial:
        arrivals = rows
    else:
        try:
            boundary = rows.index(old.rows[0])
            arrivals = rows[:boundary]
        except ValueError:
            print(f"⚠️ {STATIONS[sid][0]}: historie-anker verdwenen; alleen huidige play als nieuwe nulmeting.", flush=True)
            arrivals = rows[:1]
    if not arrivals:
        return 0
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    last_id = old.event_ids[0] if old.event_ids else 0
    ident = max(now_ns, last_id + 1)
    # Write complete JSON lines. If an abrupt stop left a partial final line,
    # separate it so the next valid observation remains readable.
    with path.open("ab+") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                handle.write(b"\n")
        for clock, artist, title in reversed(arrivals):
            record = [ident, clock, artist, title, initial]
            handle.write((json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8"))
            ident += 1
        handle.flush()
        os.fsync(handle.fileno())
    return len(arrivals)


def fetch_tracks(sid):
    """The sync reads its local spool; direct history only for an older runner."""
    root = os.environ.get(SPOOL_ENV)
    if not root:
        return fetch_history(sid)
    name = STATIONS[sid][0]
    print(f"📻 {name} wordt gecontroleerd...")
    tracks = load_journal(journal_path(root, sid))
    print(f"📻 {name}: {len(tracks)} metadata-plays in lokale recorder.")
    return tracks


def _journal_arrivals(sid, tracks, current, cache, now):
    ids = tracks.event_ids
    if len(ids) != len(current):
        return []
    key = "__v318_history_cursor_" + sid
    journal_key = "__v319_history_journal_cursor_" + sid
    saved = cache.get(key)
    last = cache.get(journal_key, 0)
    if type(last) is not int:
        last = 0
    indexes = [i for i, ident in enumerate(ids) if ident > last]
    initial_indexes = [i for i in indexes if tracks.initial[i]]
    if initial_indexes:
        # Startup snapshot: resume at the previous exact radio-play anchor
        # only when fresh. Otherwise accept the current song, not 20 old ones.
        boundary = None
        if (isinstance(saved, dict) and isinstance(saved.get("at"), (int, float))
                and 0 <= now - saved["at"] <= MAX_OVERLAP_AGE):
            boundary = next((i for i in initial_indexes
                             if list(tracks.rows[i]) == saved.get("anchor")), None)
        if boundary is None:
            allowed_initial = {initial_indexes[0]}
        else:
            allowed_initial = {i for i in initial_indexes if i < boundary}
        indexes = [i for i in indexes if not tracks.initial[i] or i in allowed_initial]
    cache[journal_key] = max(last, ids[0])
    cache[key] = {"anchor": list(tracks.rows[0]), "at": ids[0] / 1e9}
    return [current[i] for i in indexes]


def monitor(root, *, interval=POLL_SECONDS):
    """One bounded background process; never open audio or call Spotify."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)

    def capture(sid):
        try:
            count = record_observation(sid, journal_path(root, sid), fetch_history(sid))
            if count:
                print(f"📻 {STATIONS[sid][0]}: {count} metadata-observaties lokaal vastgelegd.", flush=True)
        except (OSError, ValueError) as error:
            print(f"⚠️ {STATIONS[sid][0]}: recorderfout ({type(error).__name__}); volgende meting blijft actief.", flush=True)

    # Spread work across at most three requests; failures cannot stop other
    # stations, and the next scan never depends on Spotify or GitHub.
    with ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            started = time.monotonic()
            list(pool.map(capture, STATIONS))
            time.sleep(max(5, interval - (time.monotonic() - started)))


def new_arrivals(sid, tracks, current, cache, *, now=None):
    """Only capture current play on activation; recover later plays by exact anchor."""
    rows = getattr(tracks, "rows", [])
    if not rows or len(rows) != len(current):
        return []
    now = time.time() if now is None else now
    if isinstance(tracks, JournalPlays):
        return _journal_arrivals(sid, tracks, current, cache, now)
    key = "__v318_history_cursor_" + sid
    saved = cache.get(key)
    anchors = [list(row) for row in rows]
    if (isinstance(saved, dict) and isinstance(saved.get("at"), (int, float))
            and 0 <= now - saved["at"] <= MAX_OVERLAP_AGE):
        try:
            boundary = anchors.index(saved.get("anchor"))
            arrivals = current[:boundary]
        except ValueError:
            print(f"⚠️ {STATIONS[sid][0]}: historie-anker verdwenen; alleen huidige play als nieuwe nulmeting.")
            arrivals = current[:1]
    else:
        arrivals = current[:1]
    cache[key] = {"anchor": anchors[0], "at": now}
    return arrivals


def non_music(sid, artist, title):
    if sid not in STATIONS:
        return False
    a = re.sub(r"\s+", " ", str(artist).strip().casefold())
    t = str(title).strip().casefold()
    # Explicit broadcaster pseudo-artists/ads, not genre or song-word filters.
    return (a in {"radio caprice", "radcap", "radcap radio", "advertisement",
                  "advertising", "station id", "commercial break"}
            or a == STATIONS[sid][0].casefold()
            or t in {"station id", "advertisement", "commercial break"})


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        raise SystemExit("usage: v318_caprice_rock_history.py SPOOL_DIRECTORY")
    monitor(sys.argv[1])
