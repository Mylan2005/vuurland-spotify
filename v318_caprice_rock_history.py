"""Radio Caprice's own public HTML playback history; no stream or Spotify access."""
import re
import time
from html.parser import HTMLParser
from urllib.error import URLError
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
}
MAX_BYTES = 128 * 1024
MAX_OVERLAP_AGE = 12 * 3600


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


def fetch_tracks(sid):
    name, path, _ = STATIONS[sid]
    print(f"📻 {name} wordt gecontroleerd...")
    try:
        req = Request(BASE + path, headers={"Accept": "text/html",
            "User-Agent": "VuurlandRadioMetadata/1.0"})
        with build_opener(_NoRedirect()).open(req, timeout=8) as response:
            if response.headers.get_content_type() != "text/html":
                return Plays()
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            return Plays()
        tracks = parse_html(body.decode("utf-8-sig"), sid)
        print(f"📻 {name}: {len(tracks)} geldige metadata-plays.")
        return tracks
    except (URLError, OSError, UnicodeError, ValueError) as error:
        print(f"⚠️ {name}: historie niet beschikbaar ({type(error).__name__}); cursor behouden.")
        return Plays()


def new_arrivals(sid, tracks, current, cache, *, now=None):
    """Only capture current play on activation; recover later plays by exact anchor."""
    rows = getattr(tracks, "rows", [])
    if not rows or len(rows) != len(current):
        return []
    now = time.time() if now is None else now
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
