"""Weekly, Spotify-free Duyster archive intake from duyster-online.be.

Only the next published episode is checked; a missing/unfinished page never
advances the episode cursor. This file is invoked by its own Wednesday workflow,
NOT by the one-minute Spotify sync.
"""
import csv
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from duyster_archive_fifo import is_non_music_title, canonical_duyster_title

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "duyster_archief_uniek.csv"
STATE = ROOT / "duyster_archief_import_state.json"
BASE = "https://duyster-online.be/playlist.php?pid="
MAX_EPISODES_PER_CHECK = 8
MIN_PLAYLIST_ENTRIES = 5
HEADERS = {"User-Agent": "VuurlandDuysterArchive/1.0 (+weekly music metadata fetch)"}
CSV_FIELDS = ("artist", "title", "first_seen_pid", "seen_in")


def song_key(artist, title):
    def normalize(value):
        value = unicodedata.normalize("NFKD", str(value or "").casefold())
        value = "".join(c for c in value if not unicodedata.combining(c))
        return re.sub(r"[^\w]+", " ", value, flags=re.UNICODE).strip()
    return normalize(artist) + "|||" + normalize(title)


def parse_episode(html, pid):
    """Return metadata for exactly this numbered, published episode or None."""
    soup = BeautifulSoup(html, "html.parser")
    body = soup.get_text(" ", strip=True)
    if not re.search(r"\bplaylist\s+nr\.?\s*" + str(pid) + r"\b", body, re.I):
        return None
    date = re.search(r"\b\d{2}-\d{2}-\d{4}\b", body)
    episode_date = date.group(0) if date else None
    songs, unique = [], set()
    raw_count = 0
    for link in soup.select("a[href]"):
        target = urlsplit(urljoin(BASE, link["href"]))
        if not target.path.lower().endswith("/library/songs.php"):
            continue
        params = {k.casefold(): v for k, v in parse_qs(target.query).items()}
        artist = str((params.get("artiest") or [""])[0]).strip()
        title = str((params.get("titel") or [""])[0]).strip()
        if not artist or not title or len(artist) > 150 or len(title) > 300:
            continue
        raw_count += 1
        title = canonical_duyster_title(title)
        if title is None:
            continue
        key = song_key(artist, title)
        if key in unique:
            continue
        unique.add(key)
        songs.append((artist, title))
    if raw_count < MIN_PLAYLIST_ENTRIES:
        return None
    return {"pid": pid, "date": episode_date, "songs": songs,
            "skipped_non_music": raw_count - len(songs)}


class DuysterEpisodeSourceError(RuntimeError):
    """Bronfout met een stabiele code voor de historische audit."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def get_episode(pid, *, request_get=requests.get, strict=False):
    """Controleer de genummerde URL en daarna de actuele playlist.

    De fallback mag uitsluitend dezelfde exacte pid accepteren. In de
    standaardmodus blijft een niet-beschikbare nieuwe aflevering None
    teruggeven voor de wekelijkse importer. strict=True is voor historische
    audits: die krijgen een onderscheid tussen 404/410, parser-mismatch en
    echte requestfouten, zonder ooit een cursor over te slaan.
    """
    attempts = []
    error = None

    def fetch_and_parse(url, label):
        nonlocal error
        try:
            response = request_get(url, headers=HEADERS, timeout=15)
        except requests.RequestException as exc:
            if error is None:
                error = exc
            attempts.append(f"{label}: {type(exc).__name__}: {exc}")
            return None

        status = getattr(response, "status_code", None)
        if status in (404, 410):
            attempts.append(f"{label}: HTTP {status}")
            return None
        try:
            response.raise_for_status()
        except requests.RequestException as exc:
            if error is None:
                error = exc
            attempts.append(f"{label}: {type(exc).__name__}: {exc}")
            return None

        episode = parse_episode(response.text, pid)
        if episode is None:
            attempts.append(f"{label}: HTTP {status}, aflevering {pid} niet bevestigd")
        return episode

    episode = fetch_and_parse(BASE + str(pid), "genummerde URL")
    if episode is not None:
        return episode

    # Alleen de actuele playlist kan sommige genummerde URL's aanvullen.
    episode = fetch_and_parse("https://duyster-online.be/playlist.php", "actuele playlist")
    if episode is not None:
        print(f"📚 Duyster aflevering {pid} gevonden op actuele playlist-URL.")
        return episode

    if strict:
        detail = "; ".join(attempts) or "geen bruikbaar bronantwoord"
        if error is not None:
            raise DuysterEpisodeSourceError(
                "source_request_error",
                f"Duyster aflevering {pid}: bronverzoek mislukt ({detail})",
            ) from error
        if attempts and all(
            attempt.endswith("HTTP 404") or attempt.endswith("HTTP 410")
            for attempt in attempts
        ):
            code = "source_http_gone"
        else:
            code = "parser_pid_not_confirmed"
        raise DuysterEpisodeSourceError(
            code, f"Duyster aflevering {pid}: geen exacte bronbevestiging ({detail})"
        )

    if error is not None:
        raise error
    return None


def get_archive_episode(pid, *, request_get=requests.get, sleep=time.sleep):
    """Retry one transient transport failure per URL for scheduled imports only."""
    def fetch(url, **kwargs):
        try:
            return request_get(url, **kwargs)
        except (requests.ConnectionError, requests.Timeout) as error:
            if isinstance(error, requests.exceptions.SSLError):
                raise
            print(f"⚠️ Duyster aflevering {pid}: tijdelijke verbindingsfout "
                  f"({type(error).__name__}); één nieuwe poging.",
                  file=sys.stderr)
            sleep(2)
            return request_get(url, **kwargs)

    return get_episode(pid, request_get=fetch)


def read_archive(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != CSV_FIELDS:
            raise ValueError("Ongeldige Duyster-archiefkolommen")
        rows = list(reader)
    result = {}
    for index, row in enumerate(rows):
        key = song_key(row["artist"], row["title"])
        if key in result:
            raise ValueError("Duyster-archief bevat een dubbele sleutel: " + key)
        result[key] = index
    return rows, result


def read_state(path):
    with Path(path).open("r", encoding="utf-8") as stream:
        state = json.load(stream)
    next_pid = state.get("next_pid")
    if type(next_pid) is not int or next_pid < 834:
        raise ValueError("Duyster-afleveringcursor ongeldig; archief onveranderd")
    return state


def atomic_write(path, content):
    target = Path(path)
    handle, temporary = tempfile.mkstemp(dir=target.parent, prefix="." + target.name + ".")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
            out.write(content)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def update_archive(*, archive=ARCHIVE, state_file=STATE, get_page=get_archive_episode):
    """Import subsequent episodes only after verifying all their metadata."""
    state = read_state(state_file)
    rows, lookup = read_archive(archive)
    next_pid = state["next_pid"]
    if archive == ARCHIVE and state_file == STATE:
        next_pid = max(838, next_pid)
    episodes = []
    for pid in range(next_pid, next_pid + MAX_EPISODES_PER_CHECK):
        try:
            episode = get_page(pid)
        except requests.RequestException as error:
            if not episodes:
                raise
            # Keep the verified contiguous prefix, but never skip the unavailable pid.
            print(f"⚠️ Duyster aflevering {pid}: broncontrole mislukt "
                  f"({type(error).__name__}); eerdere bevestigde afleveringen "
                  "worden bewaard. Volgende controle probeert dit nummer opnieuw.",
                  file=sys.stderr)
            break
        if episode is None:
            print(f"📻 Duyster aflevering {pid} nog niet gepubliceerd of niet volledig.")
            break
        if episode["pid"] != pid or not episode["songs"]:
            raise ValueError("Duyster antwoord onvolledig of verkeerde aflevering")
        episodes.append(episode)
    if not episodes:
        print("ℹ️ Geen nieuwe Duyster-aflevering; archief en cursor onveranderd.")
        return 0

    added, repeats, blocked = 0, 0, 0
    for episode in episodes:
        for artist, raw_title in episode["songs"]:
            # Ook bij ingelezen/cached data altijd de originele songtitel
            # gebruiken, nooit de Radio 1 Sessie-versie bewaren.
            title = canonical_duyster_title(raw_title)
            if title is None:
                blocked += 1
                continue
            key = song_key(artist, title)
            if key in lookup:
                index = lookup[key]
                rows[index]["seen_in"] = str(int(rows[index]["seen_in"]) + 1)
                repeats += 1
            else:
                lookup[key] = len(rows)
                rows.append({"artist": artist, "title": title,
                             "first_seen_pid": str(episode["pid"]), "seen_in": "1"})
                added += 1
        blocked += episode["skipped_non_music"]
    # Keep the original CRLF CSV style, so the GitHub diff contains only
    # the changed rows plus new titles, never a full archive rewrite.
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)

    # Separate complete episode manifests retain repeated historical songs too.
    if archive == ARCHIVE and state_file == STATE:
        recent = ROOT / "duyster_recent_episodes.json"
        existing = json.loads(recent.read_text(encoding="utf-8")) if recent.exists() else {}
        for episode in episodes:
            if episode["pid"] >= 838:
                existing[str(episode["pid"])] = episode["songs"]
        atomic_write(recent, json.dumps(existing, ensure_ascii=False, indent=2) + "\n")
    state["last_imported_pid"] = episodes[-1]["pid"]
    state["next_pid"] = episodes[-1]["pid"] + 1
    state["last_imported_at_utc"] = datetime.now(timezone.utc).isoformat()
    atomic_write(archive, buffer.getvalue())
    atomic_write(state_file, json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    print(f"✅ Duyster afleveringen {episodes[0]['pid']}–{episodes[-1]['pid']}: "
          f"{added} nieuwe nummers, {repeats} eerder bekende plays, "
          f"{blocked} interview/sessie-vermeldingen genegeerd. "
          f"Archief: {len(rows)} unieke muziekstukken.")
    return len(episodes)


if __name__ == "__main__":
    try:
        update_archive()
    except (OSError, requests.RequestException, ValueError, csv.Error,
            UnicodeError, json.JSONDecodeError) as error:
        print(f"❌ Duyster-update veilig gestopt, geen automatische playlistwijziging: {error}",
              file=sys.stderr)
        sys.exit(1)
