"""Public AzuraCast feed; no Spotify calls or private API access."""
import requests

URL = "https://radio.postrocknation.com/api/nowplaying_static/radio.json"
STATE = "__v275_post_rock_nation_cursor"
NAME = "Post-Rock Nation Radio"


class Plays(list):
    """Existing radio interface, with play IDs and timestamps alongside pairs."""
    def __init__(self, rows=()):
        self.rows = list(rows)
        super().__init__((row[2], row[3]) for row in self.rows)


def parse(payload):
    if not isinstance(payload, dict) or payload.get("is_online") is not True:
        return Plays()
    station = payload.get("station")
    if not isinstance(station, dict) or station.get("shortcode") != "radio":
        return Plays()
    history = payload.get("song_history")
    if not isinstance(history, list):
        return Plays()
    rows = {}
    for entry in [payload.get("now_playing"), *history]:
        if not isinstance(entry, dict):
            continue
        song = entry.get("song")
        if not isinstance(song, dict):
            continue
        try:
            play_id, played_at = int(entry["sh_id"]), int(entry["played_at"])
        except (KeyError, TypeError, ValueError):
            continue
        artist, title = song.get("artist"), song.get("title")
        if (play_id <= 0 or played_at <= 0 or not isinstance(artist, str)
                or not isinstance(title, str)):
            continue
        artist, title = artist.strip(), title.strip()
        if not artist or not title or len(artist) > 150 or len(title) > 300:
            continue
        rows.setdefault(play_id, (played_at, play_id, artist, title))
    return Plays(sorted(rows.values(), reverse=True))


def fetch_tracks():
    print(f"📻 {NAME} wordt gecontroleerd...")
    try:
        response = requests.get(URL, timeout=(5, 12), headers={"Accept": "application/json"})
        response.raise_for_status()
        tracks = parse(response.json())
        if tracks:
            print(f"📻 {NAME}: {len(tracks)} geldige plays; huidig/nieuwste: {tracks[0][0]} — {tracks[0][1]}")
        return tracks
    except (requests.RequestException, ValueError) as error:
        print(f"⚠️ {NAME}: API niet beschikbaar ({type(error).__name__}); cursor behouden.")
        return Plays()


def new_arrivals(tracks, current, cache):
    """Return newest-first; existing v96 collector reverses into chronological FIFO."""
    rows = getattr(tracks, "rows", [])
    if not rows or len(rows) != len(current):
        return []
    newest = rows[0][:2]
    previous = cache.get(STATE)
    if not isinstance(previous, list) or len(previous) != 2:
        # First live observation: current play only, not the five earlier songs.
        arrivals = current[:1]
        print(f"🕒 {NAME}: live-start; alleen nieuwste play, geen historische import.")
    else:
        cursor = tuple(previous)
        if newest <= cursor:
            return []
        arrivals = [item for row, item in zip(rows, current) if row[:2] > cursor]
        if cursor not in [row[:2] for row in rows] and rows[-1][:2] > cursor:
            print(f"⚠️ {NAME}: mogelijke afspeelhiaat; alle nog zichtbare nieuwe plays worden verwerkt.")
    cache[STATE] = list(newest)
    return arrivals


if __name__ == "__main__":
    tracks = fetch_tracks()
    if not tracks:
        raise SystemExit("Geen actuele tracks opgehaald")
    for artist, title in tracks:
        print(f"{artist} - {title}")
