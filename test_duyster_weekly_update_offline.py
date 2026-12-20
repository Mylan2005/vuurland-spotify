"""Offline checks for weekly Duyster import and interview/session exclusions."""
import csv
import io
import json
import tempfile
from pathlib import Path
from urllib.parse import urlencode

import requests

from duyster_archive_fifo import is_non_music_title, canonical_duyster_title
from duyster_weekly_update import (
    get_archive_episode, get_episode, update_archive, read_archive, DuysterEpisodeSourceError,
)


def page(pid, songs, date="02-11-2026"):
    links = []
    for artist, title in songs:
        uri = "/library/songs.php?" + urlencode({"Artiest": artist, "Titel": title})
        links.append(f'<a href="{uri.replace("&", "&amp;")}">{artist} {title}</a>')
    return (f"<html><h2>{date}</h2><p>playlist nr. {pid}</p>"
            + "<h5>22u00-23u00</h5>"
            + "\n".join(links) + "</html>")


class Response:
    def __init__(self, status_code, html=""):
        self.status_code = status_code
        self.text = html

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


playlist_834 = [
    ("Mogwai", "Remurdered"),
    ("Shearwater", "Rooks"),
    ("Some Guest", "Interview"),
    ("Other Guest", "Sessie"),
    ("Yet Another Guest", "Interview + Sessie"),
    ("New Artist", "Night and Morning"),
    ("Blanco White", "Mano a Mano"),
    ("Recording Artist", "Radio 1 Sessie"),  # pure rubriek, geen muziek
    ("Recording Artist", "Northern Lights (Radio 1 Sessie)"),  # studioversie
    ("Mogwai", "Remurdered (Radio 1 Sessie)"),  # zelfde als gewone Remurdered
    ("Mogwai", "Richie Sacremento (Radio 1 Sessie)"),  # echte titel, gewone versie
]

def mock_get(url, **kwargs):
    assert kwargs["timeout"] == 15
    if url.endswith("pid=834"):
        return Response(200, page(834, playlist_834))
    if url.endswith("pid=835"):
        return Response(404)
    if url == "https://duyster-online.be/playlist.php":
        return Response(200, page(834, playlist_834))
    raise AssertionError(url)


episode = get_episode(834, request_get=mock_get)
assert episode and episode["pid"] == 834
assert len(episode["songs"]) == 6, episode["songs"]
assert episode["skipped_non_music"] == 5
assert ("Recording Artist", "Radio 1 Sessie") not in episode["songs"]
assert ("Recording Artist", "Northern Lights") in episode["songs"]
assert ("Mogwai", "Richie Sacremento") in episode["songs"]
assert sum(1 for artist, title in episode["songs"] if (artist, title) == ("Mogwai", "Remurdered")) == 1
assert get_episode(835, request_get=mock_get) is None
# If the numbered endpoint fails but the live playlist already publishes
# exactly the intended episode, import safely with the same pid validation.
def current_page_rescue(url, **kwargs):
    if url.endswith("pid=834"):
        return Response(404)
    assert url == "https://duyster-online.be/playlist.php"
    return Response(200, page(834, playlist_834))
rescued = get_episode(834, request_get=current_page_rescue)
assert rescued and rescued["pid"] == 834
assert len(rescued["songs"]) == 6

# Never import the latest 834 while seeking 835.
assert get_episode(835, request_get=lambda url, **kwargs:
                   Response(404) if url.endswith("pid=835")
                   else Response(200, page(834, playlist_834))) is None

assert get_episode(834, request_get=lambda *_args, **_kwargs:
                   Response(200, page(833, playlist_834))) is None
# Historical audits use strict source diagnostics; the weekly importer keeps
# the legacy None behavior for not-yet-published episodes.
def strict_error(fetch, expected_code):
    try:
        get_episode(251, request_get=fetch, strict=True)
    except DuysterEpisodeSourceError as exc:
        assert exc.code == expected_code, (exc.code, expected_code)
        assert "251" in str(exc)
    else:
        raise AssertionError(f"Expected strict source error {expected_code}")

strict_error(lambda *_args, **_kwargs: Response(404), "source_http_gone")
strict_error(lambda *_args, **_kwargs: Response(200, page(250, playlist_834)),
             "parser_pid_not_confirmed")
def timeout_source(*_args, **_kwargs):
    raise requests.Timeout("simulated timeout")
strict_error(timeout_source, "source_request_error")
assert get_episode(251, request_get=lambda *_args, **_kwargs: Response(404)) is None

# A connection reset on the numbered URL is retried once and does not
# need the fallback URL if the retry succeeds.
calls, waits = [], []
def transient_reset(url, **_kwargs):
    calls.append(url)
    assert url.endswith("pid=834")
    if len(calls) == 1:
        raise requests.ConnectionError("simulated connection reset")
    return Response(200, page(834, playlist_834))

assert get_archive_episode(834, request_get=transient_reset, sleep=waits.append)["pid"] == 834
assert len(calls) == 2 and calls[0] == calls[1] and waits == [2]

# A genuine missing response is not retried. The exact-pid fallback still works.
calls.clear()
waits.clear()
def record_missing(url, **kwargs):
    calls.append(url)
    return current_page_rescue(url, **kwargs)

assert get_archive_episode(834, request_get=record_missing, sleep=waits.append)["pid"] == 834
assert len(calls) == 2 and calls[0] != calls[1] and waits == []

# A sustained transport outage stays visible, with a bounded request budget.
calls.clear()
def down(url, **_kwargs):
    calls.append(url)
    raise requests.Timeout("simulated outage")

try:
    get_archive_episode(834, request_get=down, sleep=waits.append)
except requests.Timeout:
    pass
else:
    raise AssertionError("an unreachable source is not an unpublished episode")
assert len(calls) == 4 and len(set(calls)) == 2 and waits == [2, 2]

# A TLS error is not a transient request to replay.
calls.clear()
waits.clear()
def tls_failure(url, **_kwargs):
    calls.append(url)
    raise requests.exceptions.SSLError("simulated TLS validation failure")

try:
    get_archive_episode(834, request_get=tls_failure, sleep=waits.append)
except requests.exceptions.SSLError:
    pass
else:
    raise AssertionError("TLS validation failure should remain visible")
assert len(calls) == 2 and waits == []

for entry in ("Interview", "Sessie", "Interview + Sessie", "interview & sessie"):
    assert is_non_music_title(entry)
assert is_non_music_title("Radio 1 Sessie")
assert is_non_music_title("(Radio 1 Sessie)")
assert canonical_duyster_title("Mogwai (Radio 1 Sessie)") == "Mogwai"
assert canonical_duyster_title("Richie Sacremento (Radio 1 Sessie)") == "Richie Sacremento"
assert canonical_duyster_title("Richie Sacremento [Radio 1 Sessie]") == "Richie Sacremento"
assert canonical_duyster_title("Radio 1 Sessie") is None
assert canonical_duyster_title("Interview (Radio 1 Sessie)") is None
assert canonical_duyster_title("Northern Lights (Live)") == "Northern Lights (Live)"


with tempfile.TemporaryDirectory() as tmp:
    archive = Path(tmp) / "duyster_archief_uniek.csv"
    state_file = Path(tmp) / "duyster_archief_import_state.json"
    with archive.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\r\n")
        writer.writerow(("artist", "title", "first_seen_pid", "seen_in"))
        writer.writerow(("Mogwai", "Remurdered", 553, 10))
        writer.writerow(("Shearwater", "Rooks", 344, 13))
    state_file.write_text(json.dumps({"next_pid": 834, "last_imported_pid": 833}) + "\n",
                          encoding="utf-8")
    def website(pid):
        return get_episode(pid, request_get=mock_get)

    assert update_archive(archive=archive, state_file=state_file, get_page=website) == 1
    rows, keys = read_archive(archive)
    assert len(rows) == 6, rows
    assert rows[0]["seen_in"] == "11"
    assert rows[1]["seen_in"] == "14"
    assert rows[2]["title"] == "Night and Morning"
    assert all(not is_non_music_title(row["title"]) for row in rows)
    assert rows[2]["first_seen_pid"] == "834"
    assert rows[4]["title"] == "Northern Lights"
    assert rows[5]["title"] == "Richie Sacremento"
    assert "Radio 1 Sessie" not in {x["title"] for x in rows}

    assert state_file.read_text(encoding="utf-8").find('"next_pid": 835') >= 0
    before = archive.read_bytes()
    before_state = state_file.read_bytes()
    assert update_archive(archive=archive, state_file=state_file, get_page=website) == 0
    assert archive.read_bytes() == before
    assert state_file.read_bytes() == before_state

    # Een niet-gepubliceerde pagina/redirect is geen bevestigde nieuwe aflevering.
    def wrong_episode(pid):
        return get_episode(pid, request_get=lambda *_args, **_kwargs:
                           Response(200, page(834, playlist_834)))
    assert update_archive(archive=archive, state_file=state_file, get_page=wrong_episode) == 0
    assert state_file.read_bytes() == before_state

    # Nog een echte aflevering komt volgende woensdag binnen, achter 834.
    playlist_835 = [
        ("Grouper", "Heavy Water/I'd Rather Be Sleeping"),
        ("New Artist", "Night and Morning"),  # reeds in 834, verhoog teller
        ("One More", "Haunting New Track"),
        ("Two More", "Dreams"), ("Three", "Falling"),
        ("Interviewer", "Interview"),
    ]
    def next_week(pid):
        return {"pid": 835, "songs": playlist_835[:5],
                "skipped_non_music": 1, "date": "09-11-2026"} if pid == 835 else None
    assert update_archive(archive=archive, state_file=state_file, get_page=next_week) == 1
    newrows, _ = read_archive(archive)
    assert len(newrows) == 10
    assert next(x for x in newrows if x["title"] == "Night and Morning")["seen_in"] == "2"
    assert json.loads(state_file.read_text(encoding="utf-8"))["next_pid"] == 836

    # A verified contiguous prefix may be published even when the next
    # page is unreachable. The unavailable episode remains the next cursor.
    requested = []
    def newer_then_outage(pid):
        requested.append(pid)
        if pid == 836:
            return {"pid": pid, "songs": [("Test Artist", "Verified Song")],
                    "skipped_non_music": 0}
        raise requests.ConnectionError("simulated outage")

    assert update_archive(archive=archive, state_file=state_file, get_page=newer_then_outage) == 1
    assert requested == [836, 837]
    assert json.loads(state_file.read_text(encoding="utf-8"))["next_pid"] == 837
    saved_csv = archive.read_bytes()
    saved_state = state_file.read_bytes()
    try:
        update_archive(archive=archive, state_file=state_file, get_page=newer_then_outage)
    except requests.ConnectionError:
        pass
    else:
        raise AssertionError("an outage at the first pending episode must stay visible")
    assert requested == [836, 837, 837]
    assert archive.read_bytes() == saved_csv
    assert state_file.read_bytes() == saved_state

print("✅ Duyster woensdag: episode 834/835 herkend, unieke tracks en seen_in bijgewerkt.")
print("✅ Interview, Sessie, Interview + Sessie en Radio 1 Sessie worden uitgesloten.")
print("✅ 'Song (Radio 1 Sessie)' wordt alleen als gewone studiotitel verwerkt.")
print("✅ Ongepubliceerde aflevering wijzigt geen CSV of cursor; geen Spotify API gebruikt.")
